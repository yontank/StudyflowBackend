"""Create Models for Endpoints Return Types."""

import enum
import uuid
from datetime import UTC, datetime

from fsrs import Rating, State
from pydantic import EmailStr, HttpUrl, PositiveInt
from sqlalchemy import DateTime
from sqlmodel import (
    Column,
    Enum,
    Field,
    Relationship,
    SQLModel,
    UniqueConstraint,
)


def get_datetime_utc() -> datetime:
    """Return the current datetime, timezoned UTC."""
    return datetime.now(UTC)


class BaseTableMixin(SQLModel):
    """Base information that will show on every SQL Table."""

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    created_at: datetime | None = Field(
        default_factory=get_datetime_utc,
        sa_type=DateTime(timezone=True),  # type: ignore
    )
    updated_at: datetime | None = Field(
        default_factory=get_datetime_utc,
        sa_type=DateTime(timezone=True),  # type: ignore
        sa_column_kwargs={"onupdate": get_datetime_utc},
    )


# Shared properties
class UserBase(SQLModel):
    """Main Properties of User Model."""

    email: EmailStr = Field(unique=True, index=True, max_length=255)
    is_active: bool = True
    is_superuser: bool = False
    full_name: str = Field(max_length=255)
    picture: str | None = Field(default=None, max_length=255)


# Properties to receive via API on creation
class UserCreate(UserBase):
    """
    Model For User Creation.

    Used internally only, after a user was verified.
    """

    google_sub: str = Field(unique=True, max_length=255)


class Users(UserBase, table=True):
    """User Table in the DB."""

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    created_at: datetime | None = Field(
        default_factory=get_datetime_utc,
        sa_type=DateTime(timezone=True),  # type: ignore
    )
    google_sub: str = Field(unique=True, max_length=255)

    cards: list[Card] = Relationship(
        back_populates="user", cascade_delete=True, passive_deletes=True
    )


# Properties to return via API, id is always required
class UserPublic(UserBase):
    """Return model for a single user via Restful API."""

    id: uuid.UUID
    created_at: datetime | None = None


class UsersPublic(SQLModel):
    """Return A List of users via restful API."""

    data: list[UserPublic]
    count: int


# Generic message
class Message(SQLModel):
    """Return message for empty restful APIs."""

    message: str


# JSON payload containing access token
class Token(SQLModel):
    """JSON Payload containing access token."""

    access_token: str
    token_type: str = "bearer"


# Contents of JWT token
class TokenPayload(SQLModel):
    """Simple Contents of JWT token."""

    sub: str | None = None


# Courses #
class CourseBase(SQLModel):
    """Base information from Course model."""

    name: str = Field()
    code: str = Field(schema_extra={"pattern": r"^\d{5}$"})
    professor_name: str = Field()


class Course(CourseBase, BaseTableMixin, table=True):
    """Course Table."""

    exams: list[Exam] = Relationship(
        back_populates="course", cascade_delete=True, passive_deletes=True
    )
    major_groups: list[CourseGroupMajor] = Relationship(
        back_populates="course", cascade_delete=True, passive_deletes=True
    )


class CourseCreate(CourseBase):
    """Course Creation Model."""

    pass


class CoursePublic(CourseBase):
    """Return model for a single course via Restful API."""

    id: uuid.UUID
    created_at: datetime | None = None
    exams_amount: int = Field(default=0, ge=0)


class CoursesPublic(SQLModel):
    """Return A List of courses via restful API."""

    data: list[CoursePublic]
    count: int


# Exams #
class Semester(enum.StrEnum):
    """Semester an exam was held in: A, B or C."""

    A = "a"
    B = "b"
    C = "c"


class ExamBase(SQLModel):
    """Base Exam Information for API or Table."""

    name: str = Field(max_length=255)
    semester: Semester = Field(sa_column=Column(Enum(Semester)))
    moed: str = Field(max_length=10)
    year: PositiveInt = Field(gt=1900)


class Exam(ExamBase, BaseTableMixin, table=True):
    """Exam Table."""

    # Course Relationship
    course_id: uuid.UUID = Field(
        foreign_key="course.id", ondelete="CASCADE", index=True
    )
    course: Course = Relationship(back_populates="exams")

    # ExamQuestion Relationship
    questions: list[ExamQuestion] = Relationship(
        back_populates="exam", cascade_delete=True, passive_deletes=True
    )


# Exam Groups
class CourseGroupBase(SQLModel):
    """Base Question Group information for API or Table."""

    name: str = Field(min_length=1)


class CourseGroupMinorBase(SQLModel):
    """Table attributes for Minor Course groups."""

    name: str = Field(min_length=1)
    id: uuid.UUID


class CourseGroupPublic(CourseGroupBase):
    """Return A Major Course group, with a list of its minor group names."""

    id: uuid.UUID

    minor: list[CourseGroupMinorBase]


class CourseGroupsPublic(SQLModel):
    """Return A list of all majors groups that a course has."""

    data: list[CourseGroupPublic]


class CourseGroupMinor(BaseTableMixin, CourseGroupBase, table=True):
    """
    Question Group Table.

    Groups a course's questions by type, so users can practise one type.
    """

    # Unique constraint to ensure a major group has one minor group per name.
    __table_args__ = (
        UniqueConstraint(
            "major_group_id", "name", name="uq_minor_group_major_name"
        ),
    )

    questions: list[ExamQuestion] = Relationship(back_populates="group")
    major_group_id: uuid.UUID = Field(
        foreign_key="coursegroupmajor.id", ondelete="CASCADE", index=True
    )
    major_group: CourseGroupMajor = Relationship(back_populates="minor_groups")


class CourseGroupMajor(BaseTableMixin, CourseGroupBase, table=True):
    """Contains Group of Minor Groups, for easier navigation while solving problem."""

    # Unique constraint to ensure a course has one major group per name.
    __table_args__ = (
        UniqueConstraint(
            "course_id", "name", name="uq_major_group_course_name"
        ),
    )

    minor_groups: list[CourseGroupMinor] = Relationship(
        back_populates="major_group", cascade_delete=True, passive_deletes=True
    )

    course_id: uuid.UUID = Field(
        foreign_key="course.id", ondelete="CASCADE", index=True
    )
    course: Course = Relationship(back_populates="major_groups")


class ExamQuestionBase(SQLModel):
    """
    Base Exam Question information for API or Table.

    Its number in the exam, and the S3 keys of its question and answer.
    """

    question: PositiveInt = Field()
    sub_question: PositiveInt = Field(default=1)

    question_key: str = Field()
    answer_key: str = Field()


class ExamQuestionS3Response(SQLModel):
    """
    Return model for a single question to practise via Restful API.

    Has presigned S3 URLs for the question and answer, its hints, and
    exam details for badges.
    """

    # The ExamQuestion's id: the client sends it back to rate the question.
    id: uuid.UUID
    question: PositiveInt = Field()
    sub_question: PositiveInt = Field(default=1)

    question_url: HttpUrl = Field()
    answer_url: HttpUrl = Field()

    hints: list[ExamHintsPublic] = Field(max_length=3)

    # Exam metadata for badges

    exam_year: PositiveInt
    exam_semester: Semester
    exam_moed: str = Field(max_length=10)


class ExamQuestionS3Responses(SQLModel):
    """Return A List of questions to practise via restful API."""

    data: list[ExamQuestionS3Response]
    count: int


class ExamQuestion(ExamQuestionBase, BaseTableMixin, table=True):
    """Exam Question Table."""

    exam_id: uuid.UUID = Field(
        foreign_key="exam.id", ondelete="CASCADE", index=True
    )
    exam: Exam = Relationship(back_populates="questions")

    # One question can have many cards, but a card can only have one question
    # Unique contained by user id and question_id considering the same user can only have 1 card per question.
    cards: list[Card] = Relationship(
        back_populates="question", cascade_delete=True, passive_deletes=True
    )

    # Hints
    hints: list[ExamHints] = Relationship(
        back_populates="question", cascade_delete=True, passive_deletes=True
    )
    # Groups
    group_id: uuid.UUID | None = Field(
        default=None,
        foreign_key="coursegroupminor.id",
        ondelete="SET NULL",
        index=True,
    )
    group: CourseGroupMinor | None = Relationship(back_populates="questions")


# Cards #
class CardBase(SQLModel):
    """Base FSRS scheduling state of a card, for API or Table."""

    state: State = Field()
    step: int | None = Field(default=None, ge=0)
    stability: float | None = Field(default=None)
    difficulty: float | None = Field(default=None)
    due: datetime | None = Field(default=None, sa_type=DateTime(timezone=True))  # type: ignore
    last_reviewed: datetime | None = Field(
        default=None,
        sa_type=DateTime(timezone=True),  # type: ignore
    )


class Card(CardBase, table=True):
    """Card Table."""

    # Unique constraint to ensure that a user can only have one card per question.
    __table_args__ = (
        UniqueConstraint(
            "user_id", "question_id", name="uq_card_user_question"
        ),
    )

    # None until the card is first saved; the database assigns it.
    id: int | None = Field(default=None, primary_key=True)

    # User One to many relationship
    # No separate index: user_id leads uq_card_user_question, which covers it.
    user_id: uuid.UUID = Field(foreign_key="users.id", ondelete="CASCADE")
    user: Users = Relationship(back_populates="cards")
    reviews: list[ReviewLog] = Relationship(
        back_populates="card", cascade_delete=True, passive_deletes=True
    )

    question_id: uuid.UUID = Field(
        foreign_key="examquestion.id", ondelete="CASCADE", index=True
    )
    question: ExamQuestion = Relationship(back_populates="cards")


class CardPublic(SQLModel):
    """
    Return model for a single card via Restful API.

    Has no id: clients refer to a card by its question's id.
    """


class CardsPublic(SQLModel):
    """Return A List of cards via restful API."""

    data: list[CardPublic]
    count: int


# Review Logs #
class ReviewLogBase(SQLModel):
    """Base Review Information for API or Table."""

    rating: Rating = Field()
    review_datetime: datetime = Field()
    review_duration: int | None = Field()


class ReviewLog(ReviewLogBase, BaseTableMixin, table=True):
    """Log review information table."""

    card_id: int = Field(foreign_key="card.id", ondelete="CASCADE", index=True)
    card: Card = Relationship(back_populates="reviews")


# Exam Hints
class ExamHintsBase(SQLModel):
    """Base Hint information: its text and level (lowest shown first)."""

    hint: str = Field(min_length=1)
    level: PositiveInt


class ExamHintsPublic(ExamHintsBase):
    """Return model for a single hint via Restful API."""

    pass


class ExamHints(ExamHintsBase, BaseTableMixin, table=True):
    """Exam Hint Table: hints for one exam question."""

    question_id: uuid.UUID = Field(
        foreign_key="examquestion.id", ondelete="CASCADE", index=True
    )
    question: ExamQuestion = Relationship(back_populates="hints")


############## API MODELS ##############


class GroupChartbarInformation(SQLModel):
    """
    Return information to a chartbar.

    Usually data will be returned by a Query combined with GROUP BY to get Count, max, avg.
    """

    name: str
    value: PositiveInt


class CourseDashboard(SQLModel):
    """Dashboard information at /courses/{cid}."""

    total_cards_due: int = Field(ge=0)
    session_cards_due: int = Field(ge=0)
    best_groups: list[GroupChartbarInformation]
    practice_log: list[GroupChartbarInformation]


class PracticeDashboard(SQLModel):
    """Practice page information: an exam and its questions."""

    exam: ExamBase
    questions: ExamQuestionS3Responses


class MajorGroupProgress(SQLModel):
    """Show a Course Major group, showing the total amount of questions in a specific group, with the amount the user has completed."""

    id: uuid.UUID
    name: str = Field(alias="major_group")
    total: int = Field(ge=0, default=0)
    completed: int = Field(ge=0, default=0)
    percentage: int = Field(ge=0, default=0)


class MajorGroupsProgress(SQLModel):
    """A list of all Major groups of a user, with questions count and completed count."""

    data: list[MajorGroupProgress]
    count: int = Field(ge=0)
