from django.contrib import admin

# Register your models here.
# scheduler/admin.py
from django.contrib import admin
from .models import Room, Counselor, Student, Appointment

@admin.register(Room)
class RoomAdmin(admin.ModelAdmin):
    list_display = ('id', 'name', 'capacity')
    search_fields = ('name',)

@admin.register(Counselor)
class CounselorAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "user")
    search_fields = ("name", "user__username")

@admin.register(Student)
class StudentAdmin(admin.ModelAdmin):
    list_display = ('id', 'name', 'counselor', 'duration', 'needs_exam', 'exam_duration')
    list_filter = ('needs_exam', 'counselor')
    search_fields = ('name',)

from django.contrib import admin
from .models import Appointment


@admin.register(Appointment)
class AppointmentAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "student_name",
        "counselor",
        "room_name",
        "start_time",
        "end_time",
        "exam_start_time",
        "exam_end_time",
        "created_at",
    )

    list_filter = ("counselor", "room_name")
    search_fields = ("student_name", "counselor__name")
    ordering = ("start_time",)
