from django.db import models
from django.conf import settings

class Room(models.Model):
    name = models.CharField(max_length=100, verbose_name="نام اتاق")
    capacity = models.IntegerField(default=1, verbose_name="ظرفیت")

    def __str__(self):
        return self.name

class Counselor(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        verbose_name="کاربر مرتبط"
    )
    name = models.CharField(max_length=100, verbose_name="نام مشاور")

    def __str__(self):
        return f"{self.name} (کد: {self.id})"

    class Meta:
        verbose_name = "مشاور"
        verbose_name_plural = "مشاوران"

class Student(models.Model):
    name = models.CharField(max_length=100, verbose_name="نام دانش‌آموز")
    counselor = models.ForeignKey(Counselor, on_delete=models.CASCADE, related_name="students", verbose_name="مشاور مربوطه")
    duration = models.IntegerField(default=45, verbose_name="مدت زمان مشاوره (دقیقه)")
    needs_exam = models.BooleanField(default=False, verbose_name="نیاز به آزمون دارد؟")
    exam_duration = models.IntegerField(default=0, verbose_name="مدت زمان آزمون (دقیقه)")

    def __str__(self):
        return self.name

class Appointment(models.Model):
    counselor = models.ForeignKey(
        "Counselor",
        on_delete=models.CASCADE,
        related_name="appointments",
        verbose_name="مشاور",
    )

    student_name = models.CharField(
        max_length=200,
        verbose_name="نام دانش‌آموز",
    )

    room_name = models.CharField(
        max_length=100,
        verbose_name="نام اتاق",
    )

    start_time = models.TimeField(
        verbose_name="زمان شروع جلسه",
    )

    end_time = models.TimeField(
        verbose_name="زمان پایان جلسه",
    )

    exam_start_time = models.TimeField(
        null=True,
        blank=True,
        verbose_name="زمان شروع آزمون",
    )

    exam_end_time = models.TimeField(
        null=True,
        blank=True,
        verbose_name="زمان پایان آزمون",
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name="زمان ایجاد برنامه",
    )

    class Meta:
        ordering = ["start_time"]
        verbose_name = "جلسه"
        verbose_name_plural = "جلسات"

    def __str__(self):
        return (
            f"{self.student_name} | {self.counselor} | "
            f"{self.start_time.strftime('%H:%M')}"
        )
