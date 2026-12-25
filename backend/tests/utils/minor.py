from typing import Protocol, TypedDict, Unpack

import pytest
from sqlmodel import Session

from app.models import CourseGroupMajor, CourseGroupMinor
from tests.utils.utils import random_lower_string


class MinorOverrides(TypedDict, total=False):
    name: str


class MinorCreatable(Protocol):
    def __call__(
        self, major: CourseGroupMajor, **overrides: Unpack[MinorOverrides]
    ) -> CourseGroupMinor:
        """Build a minor group under the given major, applying any overrides."""
        ...


@pytest.fixture
def create_minor_fn(
    db: Session,
) -> MinorCreatable:
    def make_minor(
        major: CourseGroupMajor, **overrides: Unpack[MinorOverrides]
    ) -> CourseGroupMinor:
        data = {
            "name": random_lower_string(),
            "major_group_id": major.id,
            **overrides,
        }
        db_data = CourseGroupMinor.model_validate(data)
        db.add(db_data)
        db.commit()
        return db_data

    return make_minor


@pytest.fixture
def random_minor(
    create_minor_fn: MinorCreatable, random_major: CourseGroupMajor
):
    return create_minor_fn(random_major)
