from ninja import NinjaAPI, Router, Query, File, UploadedFile, Schema
from django.core.cache import cache
from django_ratelimit.decorators import ratelimit # type: ignore
from django_ratelimit.exceptions import Ratelimited # type: ignore
from celery.result import AsyncResult
from django.http import FileResponse
from django.contrib.auth.models import User

# === IMPORT TASK & HELPER ===
from courses.tasks import generate_course_report, send_enrollment_notification
from utils.redis_client import increment_course_views, update_course_popularity
from core.helpers import get_authenticated_user, check_course_owner, check_owner_or_superadmin, check_enrollment
from core.filters import CourseFilter
from core.schemas import(
    CourseIn, CourseOut, CourseMemberOut, DetailCourseOut, Register, UserOut, CommentIn, CommentUpdate
)

# === IMPORT AUTH ===
from ninja_simple_jwt.auth.views.api import mobile_auth_router
from ninja_simple_jwt.auth.ninja_auth import HttpJwtAuth
from ninja.pagination import paginate, PageNumberPagination
from ninja.errors import HttpError

# === IMPORT MODELS BARU ===
from courses.models import Course, Lesson, Enrollment, Comment, Category, Progress

from typing import List, Optional

apiv1 = NinjaAPI(
    title="Simple LMS API",
    version="1.0.0",
    description="API untuk Simple Learning Management System",
)

apiAuth = HttpJwtAuth() 
apiv1.add_router("/auth/", mobile_auth_router)

# === ERROR RATELIMIT ===
@apiv1.exception_handler(Ratelimited)
def ratelimit_handler(request, exc):
    return apiv1.create_response(
        request,
        {"message": "Sabar bos! Kamu nge-request terlalu cepat. Tunggu sebentar ya."},
        status=429,
    )

# === UTILITY FUNCTION ===
def validate_file(file: UploadedFile, max_size_mb: int, allowed_types: list):    
    errors = []    
    if file.size > max_size_mb * 1024 * 1024:        
        errors.append(f"Ukuran file maksimal {max_size_mb}MB.")    
    if file.content_type not in allowed_types:        
        errors.append(f"Tipe file tidak diizinkan. Allowed: {', '.join(allowed_types)}")    
    return errors

# === Schema Update ===
class CourseUpdate(Schema):    
    name: Optional[str] = None    
    description: Optional[str] = None    
    price: Optional[int] = None

class ContentUpdate(Schema):    
    title: Optional[str] = None    
    description: Optional[str] = None    
    video_url: Optional[str] = None


# ==================== Course Endpoints ====================

@apiv1.get('mycourses/', auth=apiAuth, response=List[CourseMemberOut])
def getMyCourses(request):
    user = User.objects.get(pk=request.user.id)
    mycourses = Enrollment.objects.filter(
        student=user
    ).select_related('course', 'student')
    return mycourses

@apiv1.get('courses/', response=List[CourseOut], auth=apiAuth)
@ratelimit(key='ip', rate='60/m', block=True)
@paginate(PageNumberPagination, page_size=10)
def listAllCourse(request, filters: CourseFilter = Query(...), ordering: str = '-created_at'):
    query_string = request.META.get('QUERY_STRING', '')
    cache_key = f"course_list_{query_string}"

    cached_courses = cache.get(cache_key)
    if cached_courses:
        return cached_courses

    allowed_fields = ['name', 'price', 'created_at', '-name', '-price', '-created_at']
    if ordering not in allowed_fields:
        ordering = '-created_at'

    # Sesuaikan FK dari teacher ke instructor
    courses = Course.objects.select_related('instructor').all()
    courses = filters.filter(courses)
    courses = courses.order_by(ordering)

    course_list = list(courses)
    cache.set(cache_key, course_list, timeout=300)

    return course_list

@apiv1.get('courses/{id}', response=DetailCourseOut)
def detailCourse(request, id: int):
    increment_course_views(id)
    update_course_popularity(id, score_increment=1)
    
    cache_key = f"course_detail_{id}"
    cached_course = cache.get(cache_key)
    if cached_course:
        return cached_course

    try:
        # coursecontent_set ganti jadi lessons
        course = Course.objects.prefetch_related(
            'lessons'
        ).select_related('instructor').get(pk=id)
        
        cache.set(cache_key, course, timeout=3600)
        return course
    except Course.DoesNotExist:
        raise HttpError(404, "Course tidak ditemukan")

@apiv1.post('courses/', auth=apiAuth, response=CourseOut)
def createCourse(request, data: CourseIn):
    user = User.objects.get(pk=request.user.id)
    course = Course.objects.create(
        name=data.name,
        description=data.description,
        price=data.price,
        image=data.image,
        instructor=user  # teacher -> instructor
    )
    cache.clear()
    return course

@apiv1.put('courses/{id}', auth=apiAuth, response=CourseOut)
def updateCourse(request, id: int, data: CourseIn):
    user = User.objects.get(pk=request.user.id)
    course = Course.objects.filter(id=id).first()
    
    if course is None:
        raise HttpError(404, "Course tidak ditemukan")
    
    if course.instructor != user:
        raise HttpError(403, "Hanya pemilik course yang dapat mengedit")

    course.name = data.name
    course.description = data.description
    course.price = data.price
    course.image = data.image
    course.save()
    
    cache.delete(f"course_detail_{id}")
    return course

@apiv1.patch('courses/{id}/', auth=apiAuth)
def patchCourse(request, id: int, data: CourseUpdate):    
    try:
        course = Course.objects.get(pk=id)
    except Course.DoesNotExist:
        return apiv1.create_response(request, {"detail": "Course tidak ditemukan."}, status=404)

    if course.instructor.id != request.user.id:        
        return apiv1.create_response(request, {"detail": "Hanya teacher pemilik course yang boleh mengupdate."}, status=403)    

    for attr, value in data.dict(exclude_unset=True).items():        
        setattr(course, attr, value)    
        
    course.save()    
    return {"message": "Course berhasil diupdate."}

@apiv1.delete('courses/{id}', auth=apiAuth)
def deleteCourse(request, id: int):
    user = User.objects.get(pk=request.user.id)
    course = Course.objects.filter(id=id).first()
    
    if course is None:
        raise HttpError(404, "Course tidak ditemukan")

    if course.instructor != user and not user.is_superuser:
        raise HttpError(403, "Anda tidak memiliki izin untuk menghapus course ini")

    course.delete()
    cache.clear()
    return {"message": "Course berhasil dihapus"}

# ==================== User Endpoints ====================

@apiv1.post('register/', response=UserOut)
def register(request, data: Register):
    if User.objects.filter(username=data.username).exists():
        raise HttpError(400, "Username sudah digunakan")
    if User.objects.filter(email=data.email).exists():
        raise HttpError(400, "Email sudah digunakan")

    newUser = User.objects.create_user(
        username=data.username,
        password=data.password,
        email=data.email,
        first_name=data.first_name,
        last_name=data.last_name
    )
    return newUser

@apiv1.get('profile/', auth=apiAuth, response=UserOut)
def get_profile(request):
    user = User.objects.get(pk=request.user.id)
    return user

# ==================== Enrollment Endpoints ====================

@apiv1.post('courses/{id}/enroll/', auth=apiAuth)
def courseEnrollment(request, id: int):
    user = User.objects.get(pk=request.user.id)
    course = Course.objects.get(pk=id)
    
    if Enrollment.objects.filter(student=user, course=course).exists():
        raise HttpError(400, "Anda sudah terdaftar di course ini")

    enrollment = Enrollment.objects.create(
        student=user,
        course=course
    )
    
    send_enrollment_notification.delay(user.id, course.id)
    return {"message": f"Berhasil daftar! Email konfirmasi sedang dikirim ke {user.email}"}

# ==================== Content/Lesson Endpoints ====================

@apiv1.patch('contents/{id}/', auth=apiAuth)
def updateContent(request, id: int, data: ContentUpdate):    
    try:
        lesson = Lesson.objects.select_related('course').get(pk=id)
    except Lesson.DoesNotExist:
        return apiv1.create_response(request, {"detail": "Lesson tidak ditemukan."}, status=404)

    if lesson.course.instructor.id != request.user.id:        
        return apiv1.create_response(request, {"detail": "Akses ditolak."}, status=403)    

    for attr, value in data.dict(exclude_unset=True).items():        
        setattr(lesson, attr, value)    
        
    lesson.save()    
    return {"message": "Content berhasil diupdate."}

@apiv1.post('contents/{id}/upload-attachment/', auth=apiAuth)
def uploadContentAttachment(request, id: int, file: UploadedFile = File(...)):    
    try:
        lesson = Lesson.objects.select_related('course').get(pk=id)
    except Lesson.DoesNotExist:
        return apiv1.create_response(request, {"detail": "Lesson tidak ditemukan."}, status=404)

    if lesson.course.instructor.id != request.user.id:        
        return apiv1.create_response(request, {"detail": "Akses ditolak."}, status=403)    

    if file.size > 10 * 1024 * 1024:        
        return apiv1.create_response(request, {"detail": "Ukuran file maksimal 10MB."}, status=400)    

    lesson.file_attachment = file    
    lesson.save()
    return {"message": "Attachment berhasil diupload.", "filename": file.name}

@apiv1.get('contents/{id}/download/', auth=apiAuth)
def downloadAttachment(request, id: int):    
    try:
        lesson = Lesson.objects.select_related('course').get(pk=id)
    except Lesson.DoesNotExist:
        return apiv1.create_response(request, {"detail": "Lesson tidak ditemukan."}, status=404)

    is_instructor = lesson.course.instructor.id == request.user.id
    is_member = Enrollment.objects.filter(course=lesson.course, student=request.user.id).exists()

    if not is_member and not is_instructor:        
        return apiv1.create_response(request, {"detail": "Akses ditolak."}, status=403)    

    if not lesson.file_attachment:        
        return apiv1.create_response(request, {"detail": "File tidak ditemukan."}, status=404)    

    return FileResponse(        
        lesson.file_attachment.open(),        
        as_attachment=True,        
        filename=lesson.file_attachment.name.split('/')[-1]    
    )

# ==================== Image Endpoints ====================

@apiv1.post('courses/{id}/upload-image/', auth=apiAuth)
def uploadCourseImage(request, id: int, file: UploadedFile = File(...)):    
    try:
        course = Course.objects.get(pk=id)
    except Course.DoesNotExist:
        return apiv1.create_response(request, {"detail": "Course tidak ditemukan."}, status=404)

    if course.instructor.id != request.user.id:        
        return apiv1.create_response(request, {"detail": "Akses ditolak."}, status=403)    

    errors = validate_file(
        file=file, 
        max_size_mb=2, 
        allowed_types=['image/jpeg', 'image/png', 'image/webp']
    )
    
    if errors:
        return apiv1.create_response(request, {"detail": errors}, status=400)

    course.image = file    
    course.save()    
    return {"message": "Image berhasil diupload.", "filename": file.name}


# ==================== Comments Endpoints ====================

@apiv1.post('comments/', auth=apiAuth)
def postComment(request, data: CommentIn):
    user = User.objects.get(pk=request.user.id)
    # Asumsi data dari frontend masih ngirim 'content_id', kita arahin ke Lesson
    lesson = Lesson.objects.filter(id=data.content_id).first()

    if lesson is None:
        raise HttpError(404, "Lesson tidak ditemukan")
    
    # Cek enroll (kalau helper function butuh diupdate, pastiin dia ngecek `lesson.course`)
    # check_enrollment(user, lesson.course) 

    enrollment = Enrollment.objects.filter(student=user, course=lesson.course)
    if not enrollment.exists():
        raise HttpError(403, "Harus enroll dulu sebelum komentar")

    # Buat komentarnya (di kode lamamu blm ada proses create)
    Comment.objects.create(
        lesson=lesson,
        user=user,
        content=data.comment  # asumsikan isi schema comment textnya ada di data.comment
    )
    return {"message": "Komentar berhasil ditambahkan"}
    
@apiv1.put('comments/{id}', auth=apiAuth)
def updateComment(request, id: int, data: CommentUpdate):
    user = User.objects.get(pk=request.user.id)
    comment = Comment.objects.filter(id=id).first()
    
    if comment is None:
        raise HttpError(404, "Komentar tidak ditemukan")

    if comment.user != user:
        raise HttpError(403, "Anda tidak memiliki izin")

    comment.content = data.comment
    comment.save()
    return {"message": "Komentar berhasil diperbarui"}

@apiv1.delete('comments/{id}', auth=apiAuth)
def deleteComment(request, id: int):
    user = User.objects.get(pk=request.user.id)
    comment = Comment.objects.select_related('lesson__course').filter(id=id).first()
    
    if comment is None:
        raise HttpError(404, "Komentar tidak ditemukan")

    is_comment_owner = (comment.user == user)
    is_course_owner = (comment.lesson.course.instructor == user)
    is_superadmin = user.is_superuser

    if is_comment_owner or is_course_owner or is_superadmin:
        comment.delete()
        return {"message": "Komentar berhasil dihapus"}
    else:
        raise HttpError(403, "Akses ditolak")

# ==================== History & Reports (Celery & Redis) ====================

@apiv1.post('courses/{course_id}/visit/')
def visitCourse(request, course_id: int):
    visited = request.session.get('visited_courses', [])
    if course_id not in visited:
        visited.append(course_id)
        request.session['visited_courses'] = visited 
        
    return {
        "course_id": course_id,
        "total_visited": len(visited),
        "visited_courses": visited
    }

@apiv1.get('my-history/')
def getVisitHistory(request):
    visited = request.session.get('visited_courses', [])
    return {
        "total_visited": len(visited),
        "visited_courses": visited
    }

@apiv1.post('reports/generate/{course_id}/', auth=apiAuth)
def generateReport(request, course_id: int):
    course = Course.objects.get(pk=course_id)
    task = generate_course_report.delay(course_id)
    
    return {
        "task_id": task.id,
        "status": "processing",
        "message": f"Report untuk course '{course.name}' sedang dibuat."
    }

@apiv1.get('reports/status/{task_id}/')
def reportStatus(request, task_id: str):
    result = AsyncResult(task_id)
    response = {
        "task_id": task_id,
        "status": result.status,
    }
    
    if result.ready():
        response["result"] = result.result
    else:
        response["message"] = "Sabar bos, Task masih dalam proses..."
        
    return response