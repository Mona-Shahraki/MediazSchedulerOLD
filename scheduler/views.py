# scheduler/views.py
import io
import zipfile
import pandas as pd
from django.shortcuts import render, redirect
from django.http import HttpResponse, HttpResponseForbidden
from django.contrib.auth.decorators import login_required
from .forms import UploadExcelForm
from .logic import DataLoader, Scheduler
from .models import Appointment as DBAppointment, Counselor as DBCounselor

def is_secretary(user):
    return user.is_superuser or user.groups.filter(name="Secretary").exists()

def is_counselor(user):
    return user.is_superuser or user.groups.filter(name="Counselor").exists()

@login_required
def upload_files(request):
    if not is_secretary(request.user):
        return HttpResponseForbidden("شما اجازه دسترسی به این بخش را ندارید.")

    if request.method == 'POST':
        form = UploadExcelForm(request.POST, request.FILES)
        if form.is_valid():
            loader = DataLoader()
            
            rooms, counselors, students = loader.load_all(
                request.FILES['rooms_file'],
                request.FILES['counselors_file'],
                request.FILES['students_file']
            )

            if loader.errors:
                return render(request, 'scheduler/upload.html', {
                    'form': form,
                    'errors': loader.errors
                })

            scheduler = Scheduler(rooms, counselors, students)
            appointments = scheduler.create_schedule()

            DBAppointment.objects.all().delete() 

            db_instances = []
            for app in appointments:
                db_counselor = DBCounselor.objects.get(id=int(float(app.counselor_id)))
                
                db_instances.append(DBAppointment(
                    counselor=db_counselor,
                    student_name=app.student_name,
                    room_name=rooms[app.room_id].name,
                    start_time=app.start_time,
                    end_time=app.end_time,
                    exam_start_time=app.exam_start_time,
                    exam_end_time=app.exam_end_time
                ))
            
            DBAppointment.objects.bulk_create(db_instances)

            zip_buffer = io.BytesIO()
            with zipfile.ZipFile(zip_buffer, 'w') as zf:
                df_all = pd.DataFrame([vars(a) for a in appointments])
                main_excel = io.BytesIO()
                df_all.to_excel(main_excel, index=False)
                zf.writestr('final_schedule.xlsx', main_excel.getvalue())
                
                for c_id, counselor in counselors.items():
                    c_apps = [a for a in appointments if a.counselor_id == c_id]
                    if c_apps:
                        df_c = pd.DataFrame([vars(a) for a in c_apps])
                        c_excel = io.BytesIO()
                        df_c.to_excel(c_excel, index=False)
                        zf.writestr(f'counselor_{counselor.name}.xlsx', c_excel.getvalue())

            zip_buffer.seek(0)
            response = HttpResponse(zip_buffer, content_type='application/zip')
            response['Content-Disposition'] = 'attachment; filename="scheduling_results.zip"'
            return response

    else:
        form = UploadExcelForm()
    
    return render(request, 'scheduler/upload.html', {'form': form})

@login_required
def my_schedule(request):
    try:
        counselor = DBCounselor.objects.get(user=request.user)
    except DBCounselor.DoesNotExist:
        return render(request, "scheduler/error.html", {
            "message": "برای حساب کاربری شما پروفایل مشاوری یافت نشد. لطفاً با مدیر سیستم تماس بگیرید."
        })

    appointments = DBAppointment.objects.filter(counselor=counselor).order_by("start_time")

    return render(request, "scheduler/my_schedule.html", {
        "counselor": counselor,
        "appointments": appointments,
    })

@login_required
def dashboard_redirect(request):
    user = request.user
    if user.is_superuser or user.groups.filter(name="Secretary").exists():
        return redirect("upload_files")
    
    elif user.groups.filter(name="Counselor").exists():
        return redirect("my_schedule")
    
    return redirect("login")