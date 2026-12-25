# Due


import uuid

from fastapi.testclient import TestClient
from fsrs import Rating
from sqlmodel import Session, func, select

from app.core.config import settings
from app.models import Card, Course, ExamQuestion, ReviewLog, Users
from tests.utils.user import user_authentication_headers


# Review a Question that doesnt have a card
# Review a Question that has a card (meaning, reviewing it twice)
# We need to get 3 review logs out of it.
def test_question_review(
    db: Session, client: TestClient, course: Course, random_user: Users
):
    statement = (
        select(func.count())
        .select_from(ReviewLog)
        .join(Card)
        .join(ExamQuestion)
        .where(
            Card.user_id == random_user.id,
            Card.question_id == ExamQuestion.id,
            ReviewLog.card_id == Card.id,
        )
    )

    headers = user_authentication_headers(session=db, email=random_user.email)
    questions_arr = [
        q.questions for q in course.exams
    ]  # List of questions of an exam

    ids = []

    for questions in questions_arr:
        for question in questions:
            ids.append(question.id)

    # Test both questions once
    for i in range(2):
        for id in ids:
            body = {"rating": Rating.Easy.value}
            res = client.post(
                f"{settings.API_V1_STR}/questions/{id}/review",
                headers=headers,
                params=body,
            )

            assert res.status_code == 200

        assert db.exec(statement).one() == len(ids) * (i + 1)


def test_question_review_unknown_question(
    db: Session, client: TestClient, random_user: Users
):
    headers = user_authentication_headers(session=db, email=random_user.email)
    question_id = uuid.uuid4()
    body = {"rating": Rating.Easy.value}

    res = client.post(
        f"{settings.API_V1_STR}/questions/{question_id}/review",
        headers=headers,
        params=body,
    )
    assert res.status_code == 404
