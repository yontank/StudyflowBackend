"""Receive and Upload current state of database, for said project."""

## Courses ##

import uuid
from typing import Any

from sqlmodel import Session, SQLModel, select

from app.models import (
    CourseGroupBase,
    CourseGroupMajor,
    CourseGroupMinor,
    ExamQuestion,
)


def upload[T: SQLModel](
    session: Session,
    storage_model: SQLModel,
    database_model: type[T],
    filter_by: dict[str, Any] | None = None,
    values: dict[str, Any] | None = None,
):
    """
    Insert a storage model as a new row, or update the row that matches.

    If a row matches `filter_by`, its fields are updated in place and it
    keeps its id; otherwise a new row is added to the session. Relationships
    are only set on a new row: to change them on an existing row, assign
    them on the returned row. The session is flushed but not committed, so
    foreign keys and defaults can be read straight away.

    Args:
        session: The open database session the changes are made in.
        storage_model: The data parsed from a storage file, such as a
            CourseStorage, that the row's fields are taken from.
        database_model: The table model to validate into and search, such
            as Course.
        filter_by: The column values that find the existing row, such as
            `{"code": course.code}`. Defaults to every field of
            `storage_model`.
        values: Fields the storage file doesn't hold, such as foreign keys.
            They override `storage_model`'s fields of the same name.

    Returns:
        The new or updated `database_model` row.

    Raises:
        ValidationError: If the data isn't valid for `database_model`.
        MultipleResultsFound: If more than one row matches `filter_by`.
    """
    values = values or {}
    filter_by = filter_by or storage_model.model_dump()

    db_model = database_model.model_validate(
        storage_model.model_dump(), update=values
    )
    statement = select(database_model).filter_by(**filter_by)

    if db_row := session.exec(statement).one_or_none():
        db_row.sqlmodel_update(db_model.model_dump(exclude_unset=True))

    else:
        db_row = db_model
        session.add(db_row)

    session.flush()
    return db_row


def upload_minor_group(
    session: Session,
    question_id: uuid.UUID,
    group: str,
    major_group: CourseGroupMajor,
):
    """
    Put a question in a group, and create the group if it doesn't exist yet.

    The group is looked up by name through `upload`, so every question given
    the same group name ends up in the same group. The question's `group_id`
    is then set to that group, and the session is flushed but not committed.

    Args:
        session: The open database session the changes are made in.
        question_id: The id of the ExamQuestion to put in the group.
        group: The group's name, such as a question type.

    Returns:
        The CourseGroupMinor row the question was put in.

    Raises:
        Exception: If no ExamQuestion has `question_id`.
    """
    db_group = upload(
        session,
        CourseGroupBase(name=group),
        CourseGroupMinor,
        filter_by={"name": group},
        values={"major_group_id": major_group.id},
    )
    if db_group.major_group.course_id != major_group.course_id:
        raise ValueError(
            f"minor group {group!r} is already used by another course"
        )
    question = session.get(ExamQuestion, question_id)

    if not question:
        raise Exception("question to upload to group not found")

    question.group_id = db_group.id
    session.flush()
    return db_group
