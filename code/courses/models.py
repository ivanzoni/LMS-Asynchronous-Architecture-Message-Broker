from django.db import models
from django.contrib.auth.models import User

# 1. USER PROFILE (Untuk ngatur Role: Admin, Instructor, Student)
ROLE_CHOICES = [
    ('admin', 'Admin'),
    ('instructor', 'Instructor'),
    ('student', 'Student'),
]

class UserProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile')
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default='student')

    def __str__(self):
        return f"{self.user.username} - {self.role}"

# 2. CATEGORY (Wajib dari tugas)
class Category(models.Model):
    name = models.CharField("Nama Kategori", max_length=100)
    description = models.TextField("Deskripsi", blank=True, null=True)

    def __str__(self):
        return self.name
    
    class Meta:
        verbose_name_plural = "Categories"

# 3. COURSE (Revisi penamaan FK & tambah relasi ke Category)
class Course(models.Model):
    category = models.ForeignKey(Category, on_delete=models.SET_NULL, null=True, related_name='courses')
    name = models.CharField("Nama Matkul", max_length=100)
    description = models.TextField("Deskripsi", default='-')
    price = models.IntegerField("Harga", default=10000)
    image = models.ImageField("Gambar", null=True, blank=True)
    instructor = models.ForeignKey(User, verbose_name="Pengajar", on_delete=models.CASCADE, related_name='courses_taught')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.name

    class Meta:
        indexes = [
            models.Index(fields=['price'], name='idx_course_price'),
            models.Index(fields=['instructor', 'price'], name='idx_course_inst_price'),
        ]

# 4. LESSON (Ganti nama dari CourseContent biar sesuai soal)
class Lesson(models.Model):
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name='lessons')
    title = models.CharField("Judul Lesson", max_length=200)
    description = models.TextField("Deskripsi", default='-')
    video_url = models.CharField('URL Video', max_length=200, null=True, blank=True)
    file_attachment = models.FileField("File", null=True, blank=True)
    order = models.IntegerField("Urutan Materi", default=1) # Ganti parent_id pake urutan biar UI-nya gampang

    def __str__(self):
        return f"{self.course.name} - {self.title}"

# 5. ENROLLMENT (Ganti nama dari CourseMember)
class Enrollment(models.Model):
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name='enrollments')
    student = models.ForeignKey(User, on_delete=models.CASCADE, related_name='enrollments')
    enrolled_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ['course', 'student'] # Cegah 1 student enroll 2x di course yang sama

# 6. PROGRESS (Wajib dari tugas)
class Progress(models.Model):
    student = models.ForeignKey(User, on_delete=models.CASCADE, related_name='progresses')
    lesson = models.ForeignKey(Lesson, on_delete=models.CASCADE, related_name='progresses')
    is_completed = models.BooleanField(default=False)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        unique_together = ['student', 'lesson']

# 7. COMMENT (Untuk fitur tambahan Diskusi, 15 poin)
class Comment(models.Model):
    lesson = models.ForeignKey(Lesson, on_delete=models.CASCADE, related_name='comments')
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='comments')
    content = models.TextField('Komentar')
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Komentar {self.user.username} di {self.lesson.title}"