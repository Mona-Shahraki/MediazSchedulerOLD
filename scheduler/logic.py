import csv
import heapq
import logging
import re
import pandas as pd
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Tuple

from openpyxl import load_workbook
from .scheduling_models import Appointment, Counselor, Room, Student
from .models import Counselor as DBCounselor


logger = logging.getLogger(__name__)


class DataLoader:
    def __init__(self):
        self.errors: List[str] = []

    def _parse_time(self, time_str: str):
        if isinstance(time_str, datetime):
            return time_str.time()
        return datetime.strptime(str(time_str).strip(), "%H:%M").time()

    def _parse_bool(self, value) -> bool:

        if isinstance(value, bool):
            return value

        normalized = str(value).strip().lower()

        if normalized in {"true", "1", "yes", "y", "بله"}:
            return True

        if normalized in {"false", "0", "no", "n", "خیر", ""}:
            return False

        raise ValueError(
            f"مقدار «{value}» برای ستون is_available معتبر نیست. "
            "فقط True/False یا 1/0 وارد کنید."
        )

    def _read_excel_to_dicts(self, file_source) -> List[dict]:
        df = pd.read_excel(file_source)
        df = df.fillna("")
        return df.to_dict(orient="records")

    def load_rooms(self, file_source) -> Dict[str, Room]:
        rooms = {}
        rows = self._read_excel_to_dicts(file_source)

        for index, row in enumerate(rows, start=2):
            try:
                r_id = str(row["id_room"]).strip()
                r_name = str(row["room_name"]).strip()

                is_available = self._parse_bool(row["is_available"])

                if not r_id:
                    self.errors.append(
                        f"خطا در سطر {index} فایل اتاق‌ها: id_room خالی است."
                    )
                    continue

                if not r_name:
                    self.errors.append(
                        f"خطا در سطر {index} فایل اتاق‌ها: room_name خالی است."
                    )
                    continue

                if not is_available:
                    logger.info(
                        "Room '%s' (%s) is unavailable and excluded from scheduling.",
                        r_name,
                        r_id,
                    )
                    continue

                if r_id in rooms:
                    self.errors.append(
                        f"خطا در سطر {index} فایل اتاق‌ها: "
                        f"کد اتاق {r_id} تکراری است."
                    )
                    continue

                rooms[r_id] = Room(
                    id=r_id,
                    name=r_name,
                )

            except KeyError as exc:
                self.errors.append(
                    f"خطا در سطر {index} فایل اتاق‌ها: "
                    f"ستون ضروری {exc} وجود ندارد. "
                    "ستون‌ها باید id_room، room_name و is_available باشند."
                )

            except ValueError as exc:
                self.errors.append(
                    f"خطا در سطر {index} فایل اتاق‌ها: {exc}"
                )

        return rooms

    def load_counselors(self, file_source) -> Dict[str, Counselor]:
        counselors = {}
        rows = self._read_excel_to_dicts(file_source)

        for row in rows:
            c_id_raw = str(row["id_counselor"]).strip()
            c_name_excel = str(row["name"]).strip()
            
            try:
                db_counselor = DBCounselor.objects.get(id=int(float(c_id_raw)))
                
                if db_counselor.name.strip() != c_name_excel:
                    self.errors.append(f"عدم تطابق نام برای کد {c_id_raw}: در سیستم '{db_counselor.name}' ولی در فایل '{c_name_excel}'")
                    continue
                
                pref_time = self._parse_time(row["preferred_start_time"])
                
                counselors[c_id_raw] = Counselor(
                    id=c_id_raw,
                    name=db_counselor.name,
                    preferred_start_time=pref_time,
                )
            except (DBCounselor.DoesNotExist, ValueError):
                self.errors.append(f"مشاور با کد {c_id_raw} در دیتابیس یافت نشد.")
        
        return counselors

    def load_students(self, file_source) -> List[Student]:
        students = []
        rows = self._read_excel_to_dicts(file_source)

        for index, row in enumerate(rows, start=2):
            try:
                c_id = str(row["id_counselor"]).strip()
                s_name = str(row["student_name"]).strip()
                
                raw_duration = str(row.get("exam_duration", "0")).strip()
                exam_duration = int(float(raw_duration)) if raw_duration and raw_duration != "0" else 0

                students.append(
                    Student(
                        counselor_id=c_id,
                        name=s_name,
                        exam_duration=exam_duration,
                    )
                )
            except Exception as exc:
                self.errors.append(f"خطا در سطر {index} فایل دانش‌آموزان: {exc}")
        
        return students

    def load_all(self, rooms_file, counselors_file, students_file):
        self.errors = []
        rooms = self.load_rooms(rooms_file)
        counselors = self.load_counselors(counselors_file)
        students = self.load_students(students_file)
        
        active_ids = set(counselors.keys())
        for s in students:
            if s.counselor_id not in active_ids:
                self.errors.append(f"دانش‌آموز {s.name} مشاوری دارد (کد {s.counselor_id}) که امروز حضور ندارد.")

        return rooms, counselors, students

class Scheduler:
    SESSION_DURATION = timedelta(minutes=45)

    def __init__(
        self,
        rooms: Dict[str, Room],
        counselors: Dict[str, Counselor],
        students: List[Student],
    ):
        self.rooms = rooms
        self.counselors = counselors
        self.students = students
        self.appointments: List[Appointment] = []

    def _id_sort_key(self, raw_id: str) -> Tuple[int, str]:
        raw_id = str(raw_id).strip()
        match = re.search(r"\d+", raw_id)
        if match:
            return int(match.group()), raw_id
        return 10**18, raw_id

    def _order_students(
        self,
        students: List[Student],
        start_dt: datetime,
    ) -> List[Student]:
        return list(students)


    def _schedule_counselor(
        self,
        counselor_id: str,
        room_id: str,
        start_dt: datetime,
        students: List[Student],
    ) -> datetime:
        ordered_students = self._order_students(students, start_dt)
        current_dt = start_dt

        for student in ordered_students:
            end_dt = current_dt + self.SESSION_DURATION

            exam_start = None
            exam_end = None
            if student.exam_duration > 0:
                exam_start = (current_dt - timedelta(minutes=student.exam_duration)).time()
                exam_end = current_dt.time()

            self.appointments.append(
                Appointment(
                    counselor_id=counselor_id,
                    student_name=student.name,
                    room_id=room_id,
                    start_time=current_dt.time(),
                    end_time=end_dt.time(),
                    exam_start_time=exam_start,
                    exam_end_time=exam_end,
                )
            )
            current_dt = end_dt

        return current_dt

    def create_schedule(self) -> List[Appointment]:
        self.appointments = []

        if not self.rooms:
            raise ValueError("No rooms are available for scheduling.")

        counselor_students: Dict[str, List[Student]] = {
            counselor_id: [] for counselor_id in self.counselors
        }

        for student in self.students:
            if student.counselor_id not in self.counselors:
                logger.warning(
                    "Counselor '%s' not found for student '%s'.",
                    student.counselor_id,
                    student.name,
                )
                continue
            counselor_students[student.counselor_id].append(student)

        today = datetime.today().date()
        pending_counselors = []

        for counselor_id, assigned_students in counselor_students.items():
            if not assigned_students:
                continue

            counselor = self.counselors[counselor_id]
            preferred_start_dt = datetime.combine(
                today,
                counselor.preferred_start_time,
            )

            pending_counselors.append(
                (
                    preferred_start_dt,
                    self._id_sort_key(counselor_id),
                    counselor_id,
                    assigned_students,
                )
            )

        pending_counselors.sort(key=lambda item: (item[0], item[1]))

        if not pending_counselors:
            return self.appointments

        room_heap = []
        earliest_preferred_start = pending_counselors[0][0]

        for room_id in self.rooms:
            heapq.heappush(
                room_heap,
                (earliest_preferred_start, self._id_sort_key(room_id), room_id),
            )

        for (
            preferred_start_dt,
            _,
            counselor_id,
            assigned_students,
        ) in pending_counselors:
            room_available_dt, _, room_id = heapq.heappop(room_heap)

            actual_start_dt = max(preferred_start_dt, room_available_dt)

            room_release_dt = self._schedule_counselor(
                counselor_id=counselor_id,
                room_id=room_id,
                start_dt=actual_start_dt,
                students=assigned_students,
            )

            heapq.heappush(
                room_heap,
                (room_release_dt, self._id_sort_key(room_id), room_id),
            )

        logger.info("Schedule created with %d appointments.", len(self.appointments))
        return self.appointments

class Validator:
    def validate_schedule(self, appointments: List[Appointment]) -> bool:
        has_conflict = False
        counselor_times = {}
        room_times = {}

        for app in appointments:
            counselor_times.setdefault(app.counselor_id, [])
            for start, end in counselor_times[app.counselor_id]:
                if not (app.end_time <= start or app.start_time >= end):
                    print(f"❌ Counselor conflict: {app.counselor_id} at {app.start_time}-{app.end_time}")
                    has_conflict = True
            counselor_times[app.counselor_id].append((app.start_time, app.end_time))

            room_times.setdefault(app.room_id, [])
            for start, end in room_times[app.room_id]:
                if not (app.end_time <= start or app.start_time >= end):
                    print(f"❌ Room conflict: {app.room_id} at {app.start_time}-{app.end_time}")
                    has_conflict = True
            room_times[app.room_id].append((app.start_time, app.end_time))

        if not has_conflict:
            print("💚 No overlap.")
        return not has_conflict
