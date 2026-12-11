import uuid

from fastapi import APIRouter, HTTPException, Request
from sqlmodel import col, func, select

from app.api.deps import CurrentUser, SessionDep
from app.api.routes.questions import QUESTIONS_LIMIT
from app.models import (
    Card,
    Course,
    CourseCreate,
    CourseDashboard,
    CoursePublic,
    CoursesPublic,
    Exam,
    ExamQuestion,
)
from app.services.ratelimiter import DEFAULT_TIME, limiter

router = APIRouter(tags=["courses"], prefix="/courses")


# get courses
@router.get("/", response_model=CoursesPublic)
@limiter.limit(limit_value=DEFAULT_TIME)
def get_courses(
    request: Request,
    session: SessionDep,
    user: CurrentUser,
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
@limiter.limit(limit_value=DEFAULT_TIME)
def delete_course(
    request: Request,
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
@limiter.limit(limit_value=DEFAULT_TIME)
def create_course(
    request: Request,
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
@limiter.limit(limit_value=DEFAULT_TIME)
def get_course(
    request: Request,
    course_id: uuid.UUID,
    session: SessionDep,
    user: CurrentUser,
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
    )
