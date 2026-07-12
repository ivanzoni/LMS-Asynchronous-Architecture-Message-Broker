from django.contrib.auth.models import User
from celery import shared_task, chain   
import time
import random
from datetime import datetime, timedelta        

@shared_task
def add(x, y):    
    """Task sederhana untuk demonstrasi."""    
    time.sleep(5)  # Simulasi proses berat yang makan waktu 5 detik
    return x + y

@shared_task
def send_enrollment_email(user_email, course_name):    
    """Simulasi pengiriman email konfirmasi enrollment."""    
    time.sleep(3)  # Simulasi delay nunggu server email
    print(f"Email sent to {user_email}: You enrolled in {course_name}")    
    return f"Email sent to {user_email}"

@shared_task
def send_enrollment_notification(user_id, course_id):
    """
    Kirim email notifikasi enrollment.
    """
    # Import di dalam sini biar nggak bentrok (circular import)
    from courses.models import Course 
    
    user = User.objects.get(pk=user_id)
    course = Course.objects.get(pk=course_id)
    
    # Simulasi pengiriman email
    print(f"[{datetime.now()}] Sending email to {user.email}")
    print(f"Subject: Enrollment Confirmation")
    print(f"Body: Halo {user.first_name}, Anda berhasil mendaftar di course '{course.name}'.")
    
    return f"Notification sent to {user.email} for course {course.name}"

@shared_task
def generate_course_report(course_id):
    """Generate laporan statistik untuk sebuah course."""
    
    # Import di dalam task biar nggak circular import
    from courses.models import Course, CourseMember, CourseContent, Comment
    
    course = Course.objects.get(pk=course_id)
    members = CourseMember.objects.filter(course_id=course).count()
    contents = CourseContent.objects.filter(course_id=course).count()
    comments = Comment.objects.filter(
        content_id__course_id=course
    ).count()
    
    report = {
        "course": course.name,
        "total_members": members,
        "total_contents": contents,
        "total_comments": comments,
        "generated_at": str(datetime.now()),
    }
    
    # (Opsional) Karena kita tadi udah punya MongoDB yang canggih,
    # kita bisa manfaatin dapur mongo_service kita yang udah ada:
    try:
        from analytics.mongo_service import get_mongo_db
        db = get_mongo_db()
        db.reports.insert_one(report)

        report.pop('_id', None)

    except Exception as e:
        print(f"Gagal save ke MongoDB: {e}")
        
    return report

@shared_task
def generate_daily_stats():    
    """    
    Generate statistik harian LMS.    
    Dijalankan otomatis setiap hari pukul 00:00 oleh Celery Beat.    
    """    
    # Import model dari courses
    from courses.models import Course, CourseMember    
    from django.contrib.auth.models import User
    
    total_courses = Course.objects.count()    
    total_users = User.objects.count()    
    total_enrollments = CourseMember.objects.count()    
    
    stats = {        
        "date": str(datetime.now().date()),        
        "total_courses": total_courses,        
        "total_users": total_users,        
        "total_enrollments": total_enrollments,    
    }    
    
    # Simpan ke MongoDB atau log    
    print(f"[Daily Stats] {stats}")    
    return stats

@shared_task
def cleanup_old_logs():    
    """    
    Hapus data temporary atau log yang sudah lebih dari 30 hari.    
    Dijalankan otomatis setiap hari pukul 02:00 oleh Celery Beat.    
    """    
    # Menghitung tanggal 30 hari yang lalu
    threshold = datetime.now() - timedelta(days=30)    
    
    # Contoh: hapus log aktivitas lama    
    # ActivityLog.objects.filter(created_at__lt=threshold).delete()    
    
    print(f"[Cleanup] Old logs before {threshold} cleaned up")    
    return {"cleaned_before": str(threshold)}

@shared_task
def fetch_course_data(course_id):
    """Langkah 1: Ambil data course."""
    from courses.models import Course, CourseMember
    
    course = Course.objects.get(pk=course_id)
    members = CourseMember.objects.filter(course_id=course).count()
    return {"course_name": course.name, "members": members}

@shared_task
def format_report(data):
    """Langkah 2: Format data menjadi report."""
    report = f"Course: {data['course_name']} | Members: {data['members']}"
    return report

@shared_task
def save_report(report_text):
    """Langkah 3: Simpan report."""
    print(f"[{datetime.now()}] Report saved:\n{report_text}")
    return "Report saved successfully"  

# ==========================================
# TASK CHAINING (BAN BERJALAN)
# ==========================================

@shared_task
def fetch_course_data(course_id):
    """Langkah 1: Ambil data course."""
    from courses.models import Course, CourseMember
    
    course = Course.objects.get(pk=course_id)
    members = CourseMember.objects.filter(course_id=course).count()
    return {"course_name": course.name, "members": members}

@shared_task
def format_report(data):
    """Langkah 2: Format data menjadi report."""
    report = f"Course: {data['course_name']} | Members: {data['members']}"
    return report

@shared_task
def save_report(report_text):
    """Langkah 3: Simpan report."""
    print(f"[{datetime.now()}] Report saved:\n{report_text}")
    return "Report saved successfully"

# ==========================================
# ERROR HANDLING & RETRY
# ==========================================

# bind=True wajib ada biar kita bisa manggil self.retry()
@shared_task(bind=True, max_retries=3, default_retry_delay=5)
def test_retry_email(self, email):
    """Simulasi kirim email yang sengaja kita bikin sering gagal."""
    
    print(f"\n[Mulai] Mengirim email ke {email} | Percobaan ke-{self.request.retries}")
    
    try:
        # Simulasi nasib: 80% kemungkinan error, 20% kemungkinan sukses
        angka_nasib = random.random()
        if angka_nasib < 0.8:
            raise ConnectionError("Aduh! Kabel server email kesenggol kucing.")
            
        print(f"[Sukses] Email ke {email} BERHASIL terkirim!")
        return "Email Sent!"
        
    except ConnectionError as exc:
        print(f"[Gagal] Terjadi error: {exc}")
        print(f"        -> Bersiap mencoba lagi dalam 5 detik... (Maks {self.max_retries}x)\n")
        
        # Ini tombol 'Coba Lagi'-nya Celery
        raise self.retry(exc=exc)
        
    except Exception as exc:
        # Kalau errornya selain ConnectionError, langsung nyerah tanpa diulang
        print(f"[Fatal] Error parah yang nggak bisa diulang: {exc}")
        raise exc