from typing import Protocol, TypedDict, Unpack

import pytest
from sqlmodel import Session

from app.models import Course
from tests.utils.exam import ExamCreatable
from tests.utils.major import MajorCreatable
from tests.utils.minor import MinorCreatable
from tests.utils.question import QuestionCreatable
from tests.utils.utils import random_digit_numbers, random_lower_string


def create_random_course_stub():
    name = random_lower_string()
    prof_name = random_lower_string()
    code = random_digit_numbers(5)

    return (name, prof_name, code)


class CourseOverrides(TypedDict, total=False):
    name: str
    code: str
    professor_name: str


class CourseCreatable(Protocol):
    def __call__(self, **overrides: Unpack[CourseOverrides]) -> Course:
        """Build a random course, applying any overrides."""
        ...


@pytest.fixture
def create_course_fn(
    db: Session,
) -> CourseCreatable:
    def make_course(**overrides: Unpack[CourseOverrides]):
        name, prof, code = create_random_course_stub()
        defaults = {"name": name, "code": code, "professor_name": prof}
        data = {**defaults, **overrides}
        db_data = Course.model_validate(data)
        db.add(db_data)
        db.commit()
        return db_data

    return make_course


@pytest.fixture
def random_course(create_course_fn: CourseCreatable):
    return create_course_fn()


@pytest.fixture
def course(
    random_course: Course,
    create_exam_fn: ExamCreatable,
    create_major_fn: MajorCreatable,
    create_minor_fn: MinorCreatable,
    create_question_fn: QuestionCreatable,
):
    exam_1 = create_exam_fn(random_course)

    major_1 = create_major_fn(random_course)
    major_2 = create_major_fn(random_course)

    minor_1_1 = create_minor_fn(major_1)
    minor_1_2 = create_minor_fn(major_1)
    minor_2 = create_minor_fn(major_2)

    create_question_fn(exam_1, minor_1_1)
    create_question_fn(exam_1, minor_1_2)
    create_question_fn(exam_1, minor_2)

    return random_course
