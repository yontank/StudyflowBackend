"""
Read Storage data given from files, and convert them into and validate them.

Given a Specified Schema written for storage files
we validate the storage schema before updating /writing said changes into the database.


"""

from typing import Annotated

from pydantic import Field, StringConstraints

from app.models import (
    CourseBase,
    ExamBase,
    ExamQuestionBase,
)

# Main Classes for schema

type NonEmptyStr = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1)
]


class CourseStorage(CourseBase):
    """Data Expected to be inside course.json file."""


class ExamStorage(ExamBase):
    """Data Expected to be inside Exam.json file."""

    questions: list[QuestionsStorage]


class QuestionsStorage(ExamQuestionBase):
    """
    Question data that is relevant to each question that is inside an exam.

    data will be inside exam.json file.
    """

    def question_filename(
        self,
        course: CourseStorage,
        exam: ExamStorage,
    ):
        """
        Build the S3 key this question's image is uploaded under.

        The key names the course, the exam's year, semester and moed, and the
        question number with its sub-question as a letter (1 is a, 2 is b).
        The solution's key is the same with `_sol` added.

        Args:
            course: The course the question's exam belongs to.
            exam: The exam the question is in.

        Returns:
            The key, such as `Calculus-2024a-b-q3b` for question 3b.
        """
        sub = chr(ord("a") + self.sub_question - 1)
        return f"{course.name}-{exam.year}{exam.semester}-{exam.moed}-q{self.question}{sub}"

    major_group: NonEmptyStr = Field(alias="group")  # Major Group
    minor_group: NonEmptyStr
    hints: list[NonEmptyStr] = Field(max_length=3)
