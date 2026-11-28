"""REST API endpoints for Master Data: Rooms, Lecturers, Classes, Students."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.exceptions import ResourceNotFoundError, ValidationFailedError
from app.models.entities import CourseClass, Lecturer, Room, Student
from app.schemas.schemas import (
    ClassCreate,
    ClassOut,
    ClassUpdate,
    LecturerCreate,
    LecturerOut,
    LecturerUpdate,
    RoomCreate,
    RoomOut,
    RoomUpdate,
    StudentCreate,
    StudentOut,
)

router = APIRouter(prefix="/api", tags=["Master Data"])


# --- ROOMS ---
@router.get("/rooms", response_model=list[RoomOut])
def list_rooms(db: Session = Depends(get_db)) -> list[Room]:
    return list(db.scalars(select(Room).order_by(Room.code)).all())


@router.post("/rooms", response_model=RoomOut, status_code=status.HTTP_201_CREATED)
def create_room(payload: RoomCreate, db: Session = Depends(get_db)) -> Room:
    room = Room(**payload.model_dump())
    db.add(room)
    db.commit()
    db.refresh(room)
    return room


@router.get("/rooms/{room_id}", response_model=RoomOut)
def get_room(room_id: int, db: Session = Depends(get_db)) -> Room:
    room = db.get(Room, room_id)
    if room is None:
        raise ResourceNotFoundError(f"Ruangan dengan ID {room_id} tidak ditemukan.")
    return room


@router.put("/rooms/{room_id}", response_model=RoomOut)
def update_room(
    room_id: int, payload: RoomUpdate, db: Session = Depends(get_db)
) -> Room:
    room = db.get(Room, room_id)
    if room is None:
        raise ResourceNotFoundError(f"Ruangan dengan ID {room_id} tidak ditemukan.")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(room, k, v)
    db.commit()
    db.refresh(room)
    return room


@router.delete("/rooms/{room_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_room(room_id: int, db: Session = Depends(get_db)) -> Response:
    room = db.get(Room, room_id)
    if room is None:
        raise ResourceNotFoundError(f"Ruangan dengan ID {room_id} tidak ditemukan.")
    db.delete(room)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# --- LECTURERS ---
@router.get("/lecturers", response_model=list[LecturerOut])
def list_lecturers(db: Session = Depends(get_db)) -> list[Lecturer]:
    return list(db.scalars(select(Lecturer).order_by(Lecturer.name)).all())


@router.post(
    "/lecturers", response_model=LecturerOut, status_code=status.HTTP_201_CREATED
)
def create_lecturer(
    payload: LecturerCreate, db: Session = Depends(get_db)
) -> Lecturer:
    lecturer = Lecturer(**payload.model_dump())
    db.add(lecturer)
    db.commit()
    db.refresh(lecturer)
    return lecturer


@router.get("/lecturers/{lecturer_id}", response_model=LecturerOut)
def get_lecturer(lecturer_id: int, db: Session = Depends(get_db)) -> Lecturer:
    lecturer = db.get(Lecturer, lecturer_id)
    if lecturer is None:
        raise ResourceNotFoundError(f"Dosen dengan ID {lecturer_id} tidak ditemukan.")
    return lecturer


@router.put("/lecturers/{lecturer_id}", response_model=LecturerOut)
def update_lecturer(
    lecturer_id: int, payload: LecturerUpdate, db: Session = Depends(get_db)
) -> Lecturer:
    lecturer = db.get(Lecturer, lecturer_id)
    if lecturer is None:
        raise ResourceNotFoundError(f"Dosen dengan ID {lecturer_id} tidak ditemukan.")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(lecturer, k, v)
    db.commit()
    db.refresh(lecturer)
    return lecturer


@router.delete("/lecturers/{lecturer_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_lecturer(lecturer_id: int, db: Session = Depends(get_db)) -> Response:
    lecturer = db.get(Lecturer, lecturer_id)
    if lecturer is None:
        raise ResourceNotFoundError(f"Dosen dengan ID {lecturer_id} tidak ditemukan.")
    db.delete(lecturer)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# --- CLASSES ---
def _class_to_out(c: CourseClass) -> ClassOut:
    return ClassOut(
        id=c.id,
        code=c.code,
        course_code=c.course_code,
        course_name=c.course_name,
        class_name=c.class_name,
        sks=c.sks,
        semester=c.semester,
        enrolled_students=c.enrolled_students,
        lecturer_id=c.lecturer_id,
        lecturer_name=c.default_lecturer.name if c.default_lecturer else None,
        created_at=c.created_at,
    )


@router.get("/classes", response_model=list[ClassOut])
def list_classes(db: Session = Depends(get_db)) -> list[ClassOut]:
    rows = db.scalars(
        select(CourseClass)
        .options(joinedload(CourseClass.default_lecturer))
        .order_by(CourseClass.code)
    ).all()
    return [_class_to_out(c) for c in rows]


@router.post("/classes", response_model=ClassOut, status_code=status.HTTP_201_CREATED)
def create_class(payload: ClassCreate, db: Session = Depends(get_db)) -> ClassOut:
    if payload.lecturer_id is not None and db.get(Lecturer, payload.lecturer_id) is None:
        raise ValidationFailedError(
            f"Dosen dengan ID {payload.lecturer_id} tidak ditemukan."
        )
    course_class = CourseClass(**payload.model_dump())
    db.add(course_class)
    db.commit()
    loaded = db.scalars(
        select(CourseClass)
        .options(joinedload(CourseClass.default_lecturer))
        .where(CourseClass.id == course_class.id)
    ).first()
    assert loaded is not None
    return _class_to_out(loaded)


@router.get("/classes/{class_id}", response_model=ClassOut)
def get_class(class_id: int, db: Session = Depends(get_db)) -> ClassOut:
    loaded = db.scalars(
        select(CourseClass)
        .options(joinedload(CourseClass.default_lecturer))
        .where(CourseClass.id == class_id)
    ).first()
    if loaded is None:
        raise ResourceNotFoundError(f"Kelas dengan ID {class_id} tidak ditemukan.")
    return _class_to_out(loaded)


@router.put("/classes/{class_id}", response_model=ClassOut)
def update_class(
    class_id: int, payload: ClassUpdate, db: Session = Depends(get_db)
) -> ClassOut:
    course_class = db.get(CourseClass, class_id)
    if course_class is None:
        raise ResourceNotFoundError(f"Kelas dengan ID {class_id} tidak ditemukan.")
    data = payload.model_dump(exclude_unset=True)
    if data.get("lecturer_id") is not None and db.get(Lecturer, data["lecturer_id"]) is None:
        raise ValidationFailedError(
            f"Dosen dengan ID {data['lecturer_id']} tidak ditemukan."
        )
    for k, v in data.items():
        setattr(course_class, k, v)
    db.commit()
    loaded = db.scalars(
        select(CourseClass)
        .options(joinedload(CourseClass.default_lecturer))
        .where(CourseClass.id == class_id)
    ).first()
    assert loaded is not None
    return _class_to_out(loaded)


@router.delete("/classes/{class_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_class(class_id: int, db: Session = Depends(get_db)) -> Response:
    course_class = db.get(CourseClass, class_id)
    if course_class is None:
        raise ResourceNotFoundError(f"Kelas dengan ID {class_id} tidak ditemukan.")
    db.delete(course_class)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# --- STUDENTS ---
@router.get("/students", response_model=list[StudentOut])
def list_students(db: Session = Depends(get_db)) -> list[Student]:
    return list(db.scalars(select(Student).order_by(Student.nim)).all())


@router.post("/students", response_model=StudentOut, status_code=status.HTTP_201_CREATED)
def create_student(payload: StudentCreate, db: Session = Depends(get_db)) -> Student:
    student = Student(**payload.model_dump())
    db.add(student)
    db.commit()
    db.refresh(student)
    return student
