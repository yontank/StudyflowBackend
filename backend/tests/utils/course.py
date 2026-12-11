import pytest
from sqlmodel import Session

from app.models import Course, CourseBase
from tests.utils.utils import random_digit_numbers, random_lower_string


def create_random_course_stub():
    name = random_lower_string()
    prof_name = random_lower_string()
    code = random_digit_numbers(6)

    return (name, prof_name, code)


@pytest.fixture()
def random_course(db: Session):
    name, prof_name, code = create_random_course_stub()

    a = Course(code=code, name=name, professor_name=prof_name)

    db.add(a)
    db.commit()
    db.refresh(a)

    return a
