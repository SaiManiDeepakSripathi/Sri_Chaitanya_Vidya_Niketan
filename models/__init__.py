from models.academic import (Attendance, Examination, Result, SchoolClass, Section, Subject,
                             TeachingAssignment, Timetable)
from models.people import Parent, Student, Teacher, User
from models.website import Admission, Announcement, ContactMessage, GalleryImage, SiteSetting

__all__ = ["Admission", "Announcement", "Attendance", "ContactMessage", "Examination", "GalleryImage",
           "Parent", "Result", "SchoolClass", "Section", "SiteSetting", "Student", "Subject",
           "Teacher", "TeachingAssignment", "Timetable", "User"]
