from typing import Protocol, TypedDict, Unpack

import pytest
from sqlmodel import Session

from app.models import Course, CourseGroupMajor
from tests.utils.utils import random_lower_string


class MajorOverrides(TypedDict, total=False):
    name: str


class MajorCreatable(Protocol):
    def __call__(
        self, course: Course, **overrides: Unpack[MajorOverrides]
    ) -> CourseGroupMajor:
        """Build a major group under the given course, applying any overrides."""
        ...


@pytest.fixture
def create_major_fn(
    db: Session,
) -> MajorCreatable:
    def make_major(
        course: Course, **overrides: Unpack[MajorOverrides]
    ) -> CourseGroupMajor:
        data = {
            "course_id": course.id,
            "name": random_lower_string(),
            **overrides,
        }
        db_data = CourseGroupMajor.model_validate(data)
        db.add(db_data)
        db.commit()
        return db_data

    return make_major


@pytest.fixture
def random_major(create_major_fn: MajorCreatable, random_course: Course):
    return create_major_fn(random_course)
