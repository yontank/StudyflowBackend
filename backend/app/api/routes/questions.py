"""
Practice endpoints.

Clients only ever see questions. Each user's FSRS state for a question lives in
a Card, which is found from the token and the question id, so card ids never
leave the server.
"""

import uuid
from datetime import UTC, datetime
from typing import Annotated, Any, Final, cast

from fastapi import APIRouter, HTTPException, Query
from fsrs import Card as fsrsCard
from fsrs import Rating
from pydantic import HttpUrl
from sqlalchemy import and_
from sqlalchemy.orm import QueryableAttribute, selectinload
from sqlmodel import col, func, select

from app.api.deps import CurrentUser, S3Dep, SessionDep
from app.models import (
    Card,
    Course,
    CourseGroupMinor,
    Exam,
    ExamHintsPublic,
    ExamQuestion,
    ExamQuestionS3Response,
    ExamQuestionS3Responses,
    Message,
)
from app.models import ReviewLog as dbReviewLog
from app.services.fsrs import rate_card

router = APIRouter(tags=["questions"], prefix="/questions")

# How many questions one press of "Practice" returns.
QUESTIONS_LIMIT: Final[int] = 6
# Places kept for never-practised questions, so a backlog of due cards
# can't stop the user from ever seeing new ones.
NEW_SLOTS: Final[int] = 2


@router.get("/due", response_model=ExamQuestionS3Responses)
def get_due_questions(
    course_id: uuid.UUID,
    current_user: CurrentUser,
    session: SessionDep,
    s3: S3Dep,
    # Query Params,
    group: Annotated[
        list[uuid.UUID] | None, Query(min_length=1, max_length=20)
    ] = None,
) -> ExamQuestionS3Responses:
    """
    Get the next questions to practise in a course.

    Due cards come first, most overdue first. Up to NEW_SLOTS places go to
    questions the user has never practised, in exam order. If there aren't
    enough due cards, more new questions fill the remaining places.
    """
    if not session.get(Course, course_id):
        raise HTTPException(status_code=404, detail="Course not found")

    # The course's questions, each with its exam attached.
    course_questions = (
        select(ExamQuestion, Exam)
        .join(Exam)
        .where(Exam.course_id == course_id)
        .options(
            selectinload(cast(QueryableAttribute[Any], ExamQuestion.hints))
        )
    )

    # Check whether the groups exist or not
    if group:
        found = set(group)

        statement = (
            select(func.count())
            .select_from(CourseGroupMinor)
            .where(
                col(CourseGroupMinor.id).in_(group),
            )
        )
        db_count = session.exec(statement).one()

        if db_count != len(found):
            raise HTTPException(404, "Groups Dont exist")

        course_questions = course_questions.where(
            col(ExamQuestion.group_id).in_(group)
        )

    # Match only this user's card. It's in the ON clause, not the WHERE, so a
    # question with no card from this user stays in as a new question.
    my_card = and_(
        col(Card.question_id) == col(ExamQuestion.id),
        col(Card.user_id) == current_user.id,
    )

    # Get all due questions: they have a card that is due, most overdue first.
    due_statement = (
        course_questions.join(Card, my_card)
        .where(col(Card.due) <= datetime.now(UTC))
        .order_by(col(Card.due).asc())
    )

    # Get all new questions: no card yet (never practised), in exam order.
    new_statement = (
        course_questions.outerjoin(Card, my_card)
        .where(col(Card.id).is_(None))
        .order_by(
            col(Exam.year),
            col(Exam.moed),
            col(Exam.id),
            col(ExamQuestion.question),
            col(ExamQuestion.sub_question),
        )
    )

    # Prioritize due questions, but keep NEW_SLOTS places for new ones.
    new_questions = session.exec(new_statement.limit(NEW_SLOTS)).all()
    due_questions = session.exec(
        due_statement.limit(QUESTIONS_LIMIT - len(new_questions))
    ).all()

    # Not enough due questions: fill the remaining places with new ones.
    if len(new_questions) + len(due_questions) < QUESTIONS_LIMIT:
        new_questions = session.exec(
            new_statement.limit(QUESTIONS_LIMIT - len(due_questions))
        ).all()

    # Generate links for each (question, answer) image.
    data = [
        ExamQuestionS3Response(
            id=question.id,
            question=question.question,
            sub_question=question.sub_question,
            exam_moed=exam.moed,
            exam_semester=exam.semester,
            exam_year=exam.year,
            question_url=HttpUrl(
                s3.generate_presigned_url(question.question_key)
            ),
            answer_url=HttpUrl(s3.generate_presigned_url(question.answer_key)),
            hints=[
                ExamHintsPublic.model_validate(x)
                for x in sorted(question.hints, key=lambda h: h.level)
            ],
        )
        for question, exam in [*due_questions, *new_questions]
    ]
    return ExamQuestionS3Responses(data=data, count=len(data))


@router.post("/{question_id}/review", response_model=Message)
def review_question(
    question_id: uuid.UUID,
    rating: Rating,
    current_user: CurrentUser,
    session: SessionDep,
) -> Message:
    """
    Save the user's rating for a question and schedule its next review.

    The first review of a question creates the user's card for it.
    Returns the card's new state, including when it is due again.
    """
    card = session.exec(
        select(Card).where(
            Card.user_id == current_user.id,
            Card.question_id == question_id,
        )
    ).first()

    if card is None:
        if not session.get(ExamQuestion, question_id):
            raise HTTPException(status_code=404, detail="Question not found")
        fsrs_card = fsrsCard()
        card = Card(
            user_id=current_user.id,
            question_id=question_id,
            state=fsrs_card.state,
        )
    else:
        fsrs_card = fsrsCard(
            card_id=card.id,
            state=card.state,
            step=card.step,
            stability=card.stability,
            difficulty=card.difficulty,
            due=card.due,
            last_review=card.last_reviewed,
        )

    updated_card, review_log = rate_card(fsrs_card, rating)

    card.state = updated_card.state
    card.step = updated_card.step
    card.stability = updated_card.stability
    card.difficulty = updated_card.difficulty
    card.due = updated_card.due
    card.last_reviewed = updated_card.last_review

    session.add(card)
    session.flush()  # a new card gets its id from the database here
    assert card.id is not None  # for the type checker: flush always sets it

    session.add(
        dbReviewLog(
            card_id=card.id,
            rating=review_log.rating,
            review_datetime=review_log.review_datetime,
            review_duration=review_log.review_duration,
        )
    )
    # Commit first: refreshing before the commit would reload the old values
    # from the database and lose this review.
    session.commit()
    session.refresh(card)

    return Message(message="Card has been updated")
