from contextlib import asynccontextmanager

from fastapi import FastAPI
from app.database import get_db, verify_database_connection
from app.api.auth import router as auth_router
from app.api.admin_staff import router as admin_staff_router
from app.api.courses import router as courses_router
from app.api.classes import router as classes_router, staff_router as class_creation_router
from app.api.rooms import router as rooms_router
from app.api.room_allocations import router as allocations_router
from app.api.teacher_assignments import router as assignments_router
from app.api.student_registrations import router as student_registrations_router
from app.api.registration_reviews import router as registration_reviews_router
from app.api.class_sessions import view_router as class_sessions_router, admin_router as admin_class_sessions_router
from app.api.attendance import router as attendance_router
from app.api.attendance_statistics import router as attendance_statistics_router
from app.api.learning_results import router as learning_results_router
from app.api.learning_result_statistics import router as learning_result_statistics_router
from app.api.learning_progress import router as learning_progress_router
from app.api.scheduling import router as scheduling_router
from app.api.students import router as students_router
from app.api.teachers import router as teachers_router
from app.api.consultants import router as consultants_router
from app.api.teacher_classes import router as teacher_classes_router
from app.api.course_reservations import router as course_reservations_router

@asynccontextmanager
async def lifespan(app: FastAPI):
    if get_db not in app.dependency_overrides:
        verify_database_connection()
    yield


app = FastAPI(
    title="English Center AI API",
    description="Backend hệ thống quản lý và hỗ trợ học tập tiếng Anh",
    version="1.0.0",
    lifespan=lifespan,
)

app.include_router(auth_router)
app.include_router(admin_staff_router)
app.include_router(courses_router)
app.include_router(classes_router)
app.include_router(class_creation_router)
app.include_router(rooms_router)
app.include_router(allocations_router)
app.include_router(assignments_router)
app.include_router(student_registrations_router)
app.include_router(registration_reviews_router)
app.include_router(class_sessions_router)
app.include_router(admin_class_sessions_router)
app.include_router(attendance_router)
app.include_router(attendance_statistics_router)
app.include_router(learning_results_router)
app.include_router(learning_result_statistics_router)
app.include_router(learning_progress_router)
app.include_router(scheduling_router)
app.include_router(students_router)
app.include_router(teachers_router)
app.include_router(consultants_router)
app.include_router(teacher_classes_router)
app.include_router(course_reservations_router)

@app.get("/")
def root():
    return {
        "message": "English Center AI API is running",
        "status": "success"
    }


@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "service": "english-center-api"
    }
