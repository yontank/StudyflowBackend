import random
from typing import Protocol, TypedDict, Unpack

import pytest
from sqlmodel import Session

from app.models import Course, Exam, Semester
from tests.utils.utils import random_lower_string


class ExamOverrides(TypedDict, total=False):
    name: str
    semester: str
    moed: str
    year: int


class ExamCreatable(Protocol):
    def __call__(
        self, course: Course, **overrides: Unpack[ExamOverrides]
    ) -> Exam:
        """Build an exam under the given course, applying any overrides."""
        ...


@pytest.fixture
def create_exam_fn(
    db: Session,
) -> ExamCreatable:
    def make_exam(course: Course, **overrides: Unpack[ExamOverrides]):
        data = {
            "course_id": course.id,
            "name": random_lower_string(),
            "semester": random.choice(list(Semester)),
            "moed": random.choice(["a1", "a2", "b"]),
            "year": random.randint(2000, 2500),
            **overrides,
        }
        db_data = Exam.model_validate(data)
        db.add(db_data)
        db.commit()
        return db_data

    return make_exam


@pytest.fixture
def random_exam(create_exam_fn: ExamCreatable, random_course: Course):
    return create_exam_fn(random_course)
