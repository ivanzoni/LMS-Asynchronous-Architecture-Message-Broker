from django.contrib import admin
from .models import UserProfile, Category, Course, Lesson, Enrollment, Progress, Comment

@admin.register(UserProfile)
class UserProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'role')
    list_filter = ('role',)

@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ('name',)
    search_fields = ('name',)

@admin.register(Course)
class CourseAdmin(admin.ModelAdmin):
    list_display = ('name', 'instructor', 'category', 'price', 'created_at')
    list_filter = ('instructor', 'category', 'created_at')
    search_fields = ('name', 'description')
    ordering = ('-created_at',)

@admin.register(Enrollment)
class EnrollmentAdmin(admin.ModelAdmin):
    list_display = ('course', 'student', 'enrolled_at')
    list_filter = ('course',)
    search_fields = ('student__username', 'course__name')

@admin.register(Lesson)
class LessonAdmin(admin.ModelAdmin):
    # 'name' diganti jadi 'title', 'parent_id' diganti jadi 'order'
    list_display = ('title', 'course', 'order') 
    list_filter = ('course',)
    search_fields = ('title', 'description')
    ordering = ('course', 'order')

@admin.register(Progress)
class ProgressAdmin(admin.ModelAdmin):
    list_display = ('student', 'lesson', 'is_completed', 'completed_at')
    list_filter = ('is_completed',)
    search_fields = ('student__username', 'lesson__title')

@admin.register(Comment)
class CommentAdmin(admin.ModelAdmin):
    # 'content_id' jadi 'lesson', 'member_id' jadi 'user', 'comment' jadi 'content'
    list_display = ('lesson', 'user', 'content')
    list_filter = ('lesson',)