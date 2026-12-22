import uuid
from datetime import timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import DateTime
from sqlmodel import col, func, select

from app.api.deps import CourseDep, CurrentUser, SessionDep
from app.api.routes.questions import QUESTIONS_LIMIT
from app.models import (
    Card,
    Course,
    CourseCreate,
    CourseDashboard,
    CourseGroupMajor,
    CourseGroupMinor,
    CourseGroupMinorBase,
    CourseGroupPublic,
    CourseGroupsPublic,
    CoursePublic,
    CoursesPublic,
    Exam,
    ExamQuestion,
    GroupChartbarInformation,
    MajorGroupProgress,
    MajorGroupsProgress,
    ReviewLog,
    get_datetime_utc,
)

router = APIRouter(tags=["courses"], prefix="/courses")


def _get_most_seen_problems(
    session: SessionDep, course_id: uuid.UUID
) -> list[GroupChartbarInformation]:

    # Get All Questions and Exam Groups, Group by Exam Groups, and count each exam group, return the 10 that have the most questions in the last 3 years.
    questions_amount = func.count(col(ExamQuestion.id)).label("question_amount")
    popular_groups = (
        select(CourseGroupMinor.name, questions_amount)
        .join(ExamQuestion)
        .join(Exam)
        .where(
            Exam.course_id == course_id,
            Exam.year >= (get_datetime_utc().year - 3),
        )
        .group_by(CourseGroupMinor.name)
        .order_by(questions_amount.desc())
        .limit(6)
    )
    res = session.exec(popular_groups)

    best_groups = [
        GroupChartbarInformation(name=name, value=amount)
        for name, amount in res
    ]
    return best_groups


def _get_review_log(
    session: SessionDep, user: CurrentUser, course_id: uuid.UUID
) -> list[GroupChartbarInformation]:

    cutoff = get_datetime_utc() - timedelta(days=7)
    day = func.date_trunc(
        "day", col(ReviewLog.created_at), type_=DateTime(timezone=True)
    ).label("day")

    get_practiced = (
        select(
            day,
            func.count(col(ReviewLog.id)).label("count"),
        )
        .join(Card)
        .join(ExamQuestion)
        .join(Exam)
        .where(
            Card.user_id == user.id,
            Exam.course_id == course_id,
            col(ReviewLog.created_at) >= cutoff,
        )
        .group_by(day)
        .order_by(day)
    )
    res = session.exec(get_practiced)

    practiced = [
        GroupChartbarInformation(name=str(a.date()), value=int(b))
        for a, b in res
    ]
    return practiced


# get courses
@router.get("/", response_model=CoursesPublic)
def get_courses(
    session: SessionDep,
    _: CurrentUser,
    skip: int = 0,
    limit: int = 100,
) -> CoursesPublic:
    """Get a list of courses."""
    count_statement = select(func.count()).select_from(Course)
    count = session.exec(count_statement).one()

    statement = (
        select(Course, func.count(col(Exam.course_id)))
        .outerjoin(Exam)
        .group_by(col(Course.id))
        .order_by(col(Course.created_at).desc())
        .offset(skip)
        .limit(limit)
    )
    result = session.exec(statement).all()

    validated_courses = [
        CoursePublic.model_validate(course, update={"exams_amount": exam_count})
        for course, exam_count in result
    ]

    return CoursesPublic(data=validated_courses, count=count)


# delete course
@router.delete("/{course_id}", response_model=CoursePublic)
def delete_course(
    course_id: uuid.UUID,
    session: SessionDep,
    current_user: CurrentUser,
) -> CoursePublic:
    """Delete a course by ID."""
    if not current_user.is_superuser:
        raise HTTPException(
            status_code=403, detail="Only superusers can delete courses."
        )

    course = session.get(Course, course_id)
    if not course:
        raise HTTPException(status_code=404, detail="Course not found")

    session.delete(course)
    session.commit()

    return CoursePublic.model_validate(course)


# Create course
@router.post("/", response_model=CoursePublic)
def create_course(
    course: CourseCreate,
    session: SessionDep,
    current_user: CurrentUser,
) -> CoursePublic:
    """Create a new course."""
    if not current_user.is_superuser:
        raise HTTPException(
            status_code=403, detail="Only superusers can create courses."
        )

    new_course = Course.model_validate(course)
    session.add(new_course)
    session.commit()
    session.refresh(new_course)

    return CoursePublic.model_validate(new_course)


@router.get("/{course_id}", response_model=CourseDashboard)
def get_course(
    course_id: uuid.UUID,
    session: SessionDep,
    user: CurrentUser,
    practiced: Annotated[
        list[GroupChartbarInformation], Depends(_get_review_log)
    ],
    best_groups: Annotated[
        list[GroupChartbarInformation], Depends(_get_most_seen_problems)
    ],
) -> CourseDashboard:
    """Get a course information for a dashboard by ID."""
    # Cards Amount that are due in this course
    # Query for exam date, to know how much the user needs to practice
    # Charts of review log Later, to know how much the user practiced
    #
    # SQL for Count
    # -  Get All Questions that have Cards that are due
    #  - Get All Questions that dont have Cards
    #
    course = session.get(Course, course_id)
    if not course:
        raise HTTPException(404, "Course doesn't exist")

    get_all_due_cards = (
        select(func.count())
        .join_from(
            ExamQuestion,
            Exam,
            col(Exam.id) == col(ExamQuestion.exam_id),
        )
        .outerjoin(
            Card,
            (col(ExamQuestion.id) == col(Card.question_id))
            & (col(Card.user_id) == user.id),
        )
        .where(
            col(Exam.course_id) == course_id,
            (col(Card.id) == None) | (col(Card.due) <= func.now()),  # noqa: E711
        )
    )
    due_cards = session.exec(get_all_due_cards).one()

    return CourseDashboard(
        total_cards_due=due_cards,
        session_cards_due=min(due_cards, QUESTIONS_LIMIT),
        best_groups=best_groups,
        practice_log=practiced,
    )


@router.get("/{course_id}/groups", response_model=CourseGroupsPublic)
def get_course_exam_question_groups(
    course_id: uuid.UUID, session: SessionDep, _: CurrentUser
) -> CourseGroupsPublic:
    """
    Return All Question Groups existed for a specific course.

    For example, Infi 2 might have 6 types of Question Groups.
    """
    if not session.get(Course, course_id):
        raise HTTPException(404, "invalid course")

    statement = select(CourseGroupMajor).where(
        CourseGroupMajor.course_id == course_id
    )

    majors = session.exec(statement).all()

    res = [
        CourseGroupPublic(
            name=major.name,
            id=major.id,
            minor=[
                CourseGroupMinorBase(name=minor.name, id=minor.id)
                for minor in major.minor_groups
            ],
        )
        for major in majors
    ]

    return CourseGroupsPublic(data=res)


@router.get("/{course_id}/completed", response_model=MajorGroupsProgress)
def get_percentage_completed(
    user: CurrentUser,
    session: SessionDep,
    course: CourseDep,
) -> MajorGroupsProgress:
    """Return a query with the amount of problems u solved, and how many are left, between each Major group in a current course."""
    solved = (col(Card.id).is_not(None)) & (col(Card.due) > func.now())

    statement = (
        # Get one Major Group
        select(
            CourseGroupMajor,
            func.count(),
            func.count().filter(solved),
        )
        # Get all its minor groups
        .join(CourseGroupMinor)
        # Get all questions from that minor groups
        .join(ExamQuestion)
        .outerjoin(
            Card,
            (col(Card.user_id) == user.id)
            & (col(Card.question_id) == ExamQuestion.id),
        )
        # Check if either a question is due (Not completed) or finished for now (Completed)
        .where(
            CourseGroupMajor.course_id == course.id,
        )
        # Averageify it and return the value
        .group_by(col(CourseGroupMajor.id))
    )

    res = session.exec(statement)
    data = [
        MajorGroupProgress(
            id=major.id,
            major_group=major.name,
            total=total,
            completed=completed,
            percentage=int(float(completed) / float(total) * 100),
        )
        for major, total, completed in res
    ]
    return MajorGroupsProgress(data=data, count=len(data))
