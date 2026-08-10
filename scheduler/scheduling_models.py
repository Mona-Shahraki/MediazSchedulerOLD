from dataclasses import dataclass
from datetime import time


@dataclass
class Room:
    id: str
    name: str


@dataclass
class Counselor:
    id: str
    name: str
    preferred_start_time: time


@dataclass
class Student:
    counselor_id: str
    name: str
    exam_duration: int = 0


@dataclass
class Appointment:
    counselor_id: str
    student_name: str
    room_id: str
    start_time: time
    end_time: time
    exam_start_time: time | None = None
    exam_end_time: time | None = None
