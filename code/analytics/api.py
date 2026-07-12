from ninja import Schema
from typing import Optional
from .mongo_service import (
    log_activity,
    get_popular_courses,
    get_user_activity_summary,
    get_daily_activity_summary
)

# [PENTING] Ini bagian yang aku tambahin biar nggak error "apiv1 not defined"
# Kalau di projectmu nama instancenya beda, nanti kita sesuaikan.
# Misalnya ditarik dari file utama lms/api.py:
# from lms.api import apiv1, apiAuth 
# (Untuk sekarang, biarkan dulu kalau ada garis bawah, nanti kita perbaiki pas routing)


# --- Schemas (Tukang Validasi Input/Output) ---
class ActivityLogIn(Schema):
    action: str
    course_name: Optional[str] = None
    metadata: Optional[dict] = None

class ActivityLogOut(Schema):
    status: str
    log_id: str

# --- Endpoints (Rute API / Menu Restoran) ---

# Endpoint 1: Catat aktivitas (Butuh Login / auth=apiAuth)
# Hapus tanda komentar di bawah jika apiv1 sudah di-import dengan benar
# @apiv1.post('analytics/log/', auth=apiAuth, response=ActivityLogOut)
def logActivity(request, data: ActivityLogIn):
    """Mencatat aktivitas user ke MongoDB."""
    log_id = log_activity(
        user_id=request.user.id,
        action=data.action,
        course_name=data.course_name,
        metadata=data.metadata
    )
    return {"status": "logged", "log_id": log_id}

# Endpoint 2: Lihat Course Terpopuler
# @apiv1.get('analytics/popular-courses/')
def popularCourses(request, limit: int = 5):
    """Mengambil daftar course terpopuler berdasarkan views."""
    return get_popular_courses(limit=limit)

# Endpoint 3: Lihat Aktivitas Sendiri (Butuh Login)
# @apiv1.get('analytics/my-activity/', auth=apiAuth)
def myActivity(request):
    """Mengambil ringkasan aktivitas user yang sedang login."""
    return get_user_activity_summary(user_id=request.user.id)

# Endpoint 4: Laporan Harian
# @apiv1.get('analytics/daily-summary/')
def dailySummary(request, days: int = 7):
    """Mengambil ringkasan aktivitas harian."""
    return get_daily_activity_summary(days=days)