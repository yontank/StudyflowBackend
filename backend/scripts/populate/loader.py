"""Load course folders from disk into the database, and their images into S3."""

import uuid
from logging import Logger
from pathlib import Path

from sqlmodel import Session

from app.models import (
    Course,
    CourseGroupBase,
    CourseGroupMajor,
    Exam,
    ExamHints,
    ExamHintsBase,
    ExamQuestion,
)
from app.services.s3 import get_s3_service

from .database import upload, upload_minor_group
from .storage import CourseStorage, ExamStorage, QuestionsStorage

log = Logger(__name__)


def _upload_s3(path: Path, key: str, content_type: str = "image/png"):
    s3 = get_s3_service()

    if not path.exists():
        raise FileNotFoundError(
            "Question key that was supposed to be uploaded doesnt exist"
        )
    with path.open("rb") as file:
        s3.upload_file(file, content_type, key)


def load_course(
    session: Session, course_path: Path, metadata: str = "course.json"
):
    """
    Load a course folder's metadata and add or update its Course row.

    Returns the Course row and the parsed CourseStorage.
    """
    if not course_path.exists():
        raise FileNotFoundError("Expected course path, found nothing.")

    metadata_path = course_path / Path(metadata)

    if not metadata_path.exists():
        raise FileNotFoundError("Metadata file not found")

    course = CourseStorage.model_validate_json(metadata_path.read_text())
    return (
        upload(session, course, Course, filter_by={"code": course.code}),
        course,
    )


def load_exam(
    session: Session,
    course_id: uuid.UUID,
    exam_path: Path,
    metadata: str = "exam.json",
):
    """
    Load an exam folder's metadata and add or update its Exam row.

    Returns the Exam row and the parsed ExamStorage.
    """
    if not exam_path.exists():
        raise FileNotFoundError("Expected exam path, found nothing.")

    metadata_path = exam_path / Path(metadata)

    if not metadata_path.exists():
        raise FileNotFoundError("Exam Metadata file not found")

    exam = ExamStorage.model_validate_json(metadata_path.read_text())
    return (
        upload(
            session,
            exam,
            Exam,
            {"course_id": course_id, **exam.model_dump(exclude={"questions"})},
            {"course_id": course_id},
        ),
        exam,
    )


def load_question(
    session: Session,
    question: QuestionsStorage,
    exam_id: uuid.UUID,
    exam_path: Path,
    question_key: str,
):
    """
    Add or update a question's row and upload its image and solution to S3.

    Returns the ExamQuestion row and the given QuestionsStorage.
    """
    values = {
        "exam_id": exam_id,
        "question_key": question_key,
        "answer_key": question_key + "_sol",
    }
    filter_by = {
        "exam_id": exam_id,
        "question": question.question,
        "sub_question": question.sub_question,
    }
    db_question = upload(
        session, question, ExamQuestion, filter_by=filter_by, values=values
    )
    # Upload Question and Solution
    question_path = exam_path / question.question_key
    solution_path = question_path.with_stem(question_path.stem + "_sol")
    _upload_s3(question_path, question_key)
    _upload_s3(solution_path, question_key + "_sol")

    return (db_question, question)


def load_hint(
    session: Session, question_id: uuid.UUID, new_hint: str, level: int
):
    """
    Add or update a question's hint at the given level.

    Returns the ExamHints row.
    """
    hint = ExamHintsBase(hint=new_hint, level=level)
    filter_by = {"question_id": question_id, "level": level}
    values = {"question_id": question_id}
    db_hint = upload(
        session, hint, ExamHints, filter_by=filter_by, values=values
    )
    return db_hint


def load_group(
    session: Session,
    question_id: uuid.UUID,
    major: str,
    minor: str,
    course_id: uuid.UUID,
):
    """Add the group if it is new and assign the question to it."""
    # Check if Major group exists, if it does, return its id, otherwise upload.
    filter_by = {"course_id": course_id, "name": major}
    major_group = upload(
        session,
        CourseGroupBase(name=major),
        CourseGroupMajor,
        filter_by=filter_by,
        values={"course_id": course_id},
    )

    ## Add Minor Group to the table, if it already exists, update its foreign key to whatever to foreign key of the major_group is
    upload_minor_group(session, question_id, minor, major_group)

    return major
