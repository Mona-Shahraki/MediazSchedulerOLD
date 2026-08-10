# scheduler/forms.py
from django import forms

class UploadExcelForm(forms.Form):
    rooms_file = forms.FileField(label="فایل اتاق‌ها (Excel/CSV)")
    counselors_file = forms.FileField(label="فایل مشاوران (Excel/CSV)")
    students_file = forms.FileField(label="فایل دانش‌آموزان (Excel/CSV)")
