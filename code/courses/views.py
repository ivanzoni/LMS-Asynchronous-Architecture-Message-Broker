from django.db.models import Avg, Count, Max, Min, Prefetch
from django.http import JsonResponse
from datetime import datetime # <-- Tambahan buat waktu MongoDB

from .models import Comment, Course, CourseContent, CourseMember
from django.contrib.auth.models import User

# <-- 1. Panggil kabel MongoDB di baris atas ini
from .mongo import collection 


# ==========================================
# KODINGAN LAMA KAMU (TIDAK ADA YANG DIUBAH)
# ==========================================

#Course
def course_list_baseline(request):
    courses = Course.objects.all()
    data = []
    for c in courses:
        data.append({
        'course': c.name,
        'teacher': c.teacher.username,
        })
    return JsonResponse({'data': data})

def course_list_optimized(request):
    courses = Course.objects.select_related('teacher').all()
    data = []
    for c in courses:
        data.append({
        'course': c.name,
        'teacher': c.teacher.username,
        })
    return JsonResponse({'data': data})

#Members
def course_members_baseline(request):
    courses = Course.objects.all()
    data = []
    for c in courses:
        data.append({
            'course': c.name,
            'member_count': c.coursemember_set.count(), 
        })
    return JsonResponse({'data': data})

def course_members_optimized(request):
    courses = Course.objects.prefetch_related('coursemember_set').all()
    data = []
    for c in courses:
        count = c.coursemember_set.count()
        data.append({
            'course': c.name,
            'member_count': count, 
        })
    return JsonResponse({'message': data})

#Dashboard
def course_dashboard_baseline(request):
    courses = Course.objects.all()
    payload = []
    
    for c in courses:
        member_count = c.coursemember_set.count()
        payload.append({
            'course': c.name,
            'total_members': member_count,
        })
        
    return JsonResponse({
        'data': payload,
        'summary': {
            'total_courses': courses.count(),
            'avg_price': 0, 
        }
    })

def course_dashboard_optimized(request):
    courses = Course.objects.annotate(member_count=Count('coursemember')).all()
    
    stats = Course.objects.aggregate(
        total_courses=Count('id'),
        avg_price=Avg('price'),
        max_price=Max('price')
    )
    
    payload = []
    for c in courses:
        payload.append({
            'course': c.name,
            'total_members': c.member_count, 
        })
        
    return JsonResponse({
        'data': payload,
        'summary': stats
    })

def seed_data(request):
    user, _ = User.objects.get_or_create(username='dosen_praktikum')

    new_courses = []
    for i in range(100):
        new_courses.append(
            Course(
                name=f"Matkul Ke-{i}",
                description=f"Deskripsi matkul nomor {i}",
                teacher=user,
                price=10000 + (i * 1000)
            )
        )

    Course.objects.bulk_create(new_courses)

    return JsonResponse({'message': f'Berhasil nambah 100 data pake bulk_create!'})


# ==========================================
# 2. FITUR BARU: MONGODB TRACKER!
# ==========================================

def detail_course(request, course_id):
    # Cek dulu ke Postgres, beneran ada nggak matkulnya?
    try:
        course = Course.objects.get(id=course_id)
        course_name = course.name
    except Course.DoesNotExist:
        return JsonResponse({'error': 'Waduh bos, Course tidak ditemukan!'}, status=404)
    
    # (Simulasi) Anggap aja ini ID murid yang lagi login
    user_id = 1 

    # Siapkan data buku catatan buat dikirim ke MongoDB
    log_data = {
        "user_id": user_id,
        "action": "view_course",
        "course_id": course_id,
        "course_name": course_name,
        "timestamp": datetime.now(),
        "metadata": {
            # Ngintip info browser bawaan dari Django
            "browser": request.META.get('HTTP_USER_AGENT', 'Unknown Browser'),
        }
    }

    # KIRIM KE MONGODB!
    collection.insert_one(log_data)

    # Tampilkan output JSON biar senada sama fungsi-fungsi di atas
    return JsonResponse({
        'message': f'Selamat datang di {course_name}!',
        'tracker_info': '(Psst... Aktivitasmu barusan diem-diem udah dicatat di MongoDB lho!)',
        'inserted_data_status': 'Sukses masuk ke log MongoDB'
    })