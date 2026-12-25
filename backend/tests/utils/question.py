import random
import uuid
from typing import Protocol, TypedDict, Unpack

import pytest
from sqlmodel import Session

from app.models import CourseGroupMinor, Exam, ExamQuestion


class QuestionOverrides(TypedDict, total=False):
    question: int
    sub_question: int
    question_key: str
    answer_key: str


class QuestionCreatable(Protocol):
    def __call__(
        self,
        exam: Exam,
        minor: CourseGroupMinor | None = None,
        **overrides: Unpack[QuestionOverrides],
    ) -> ExamQuestion:
        """Build a question in the given exam, optionally tied to a minor group."""
        ...


@pytest.fixture
def create_question_fn(
    db: Session,
) -> QuestionCreatable:
    def make_question(
        exam: Exam,
        minor: CourseGroupMinor | None = None,
        **overrides: Unpack[QuestionOverrides],
    ) -> ExamQuestion:
        data = {
            "group_id": minor.id if minor else None,
            "exam_id": exam.id,
            "question": random.randint(1, 25),
            "sub_question": random.randint(1, 25),
            "question_key": str(uuid.uuid4()),
            "answer_key": str(uuid.uuid4()),
            **overrides,
        }
        db_data = ExamQuestion.model_validate(data)
        db.add(db_data)
        db.commit()
        return db_data

    return make_question


@pytest.fixture
def random_question_with_minor(
    create_question_fn: QuestionCreatable,
    random_minor: CourseGroupMinor,
    random_exam: Exam,
):
    return create_question_fn(random_exam, random_minor)
