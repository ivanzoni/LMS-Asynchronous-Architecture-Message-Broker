from ninja import ModelSchema
from courses.models import Course

class CourseModelOut(ModelSchema):
    class Meta:
        model = Course
        fields = ['id', 'name', 'description', 'price', 'created_at', 'updated_at']