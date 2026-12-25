import uuid

from fastapi.testclient import TestClient
from sqlmodel import Session

from app.core.config import settings
from app.models import (
    Course,
    CourseGroupsPublic,
    Users,
)
from tests.utils.course import create_random_course_stub
from tests.utils.user import (
    create_random_user,
    user_authentication_headers,
)
from tests.utils.utils import get_superuser_token_headers


def test_get_all_courses_is_authed_user(client: TestClient, db: Session):
    user = create_random_user(db)
    res = client.get(
        f"{settings.API_V1_STR}/courses/",
        headers=user_authentication_headers(email=user.email, session=db),
    )

    assert res.status_code == 200
    courses = res.json()

    assert courses


def test_get_courses_not_authed(
    client: TestClient,
):
    res = client.get(settings.API_V1_STR + "/courses/")

    assert res.status_code == 401


# Create: a superuser gets 200, a normal user gets 403, and an invalid code gives 422. The code test will fail today, which shows the bug.
def test_create_course_not_authed(client: TestClient):
    res = client.post(
        f"{settings.API_V1_STR}/courses/",
    )

    assert res.status_code == 401


def test_create_course_not_superuser(client: TestClient, db: Session):

    user = create_random_user(db)
    name, professor_name, code = create_random_course_stub()
    data = {"name": name, "professor_name": professor_name, "code": code}

    res = client.post(
        f"{settings.API_V1_STR}/courses/",
        headers=user_authentication_headers(email=user.email, session=db),
        json=data,
    )

    assert res.status_code == 403


def test_create_course_as_superuser_but_invalid_values(
    db: Session, client: TestClient
):
    name, prof_name, _ = create_random_course_stub()
    code = "InvalidCodeValue"

    data = {"name": name, "professor_name": prof_name, "code": code}
    user_headers = get_superuser_token_headers(db)
    res = client.post(
        f"{settings.API_V1_STR}/courses/", headers=user_headers, json=data
    )

    assert res.status_code == 422

    code = "123456"

    data = {"name": name, "professor_name": prof_name, "code": code}
    user_headers = get_superuser_token_headers(db)
    res = client.post(
        f"{settings.API_V1_STR}/courses/", headers=user_headers, json=data
    )

    assert res.status_code == 422, "code length needs to be 5."


def test_create_course_as_superuser(db: Session, client: TestClient):
    name, prof_name, code = create_random_course_stub()

    data = {"name": name, "professor_name": prof_name, "code": code}
    user_headers = get_superuser_token_headers(db)
    res = client.post(
        f"{settings.API_V1_STR}/courses/", headers=user_headers, json=data
    )

    assert res.status_code == 200

    res2 = client.get(f"{settings.API_V1_STR}/courses/", headers=user_headers)

    courses = res2.json()

    assert courses
    assert courses["data"][-1]["code"] == code


def test_as_superuser_delete_course(
    db: Session,
    client: TestClient,
    random_course: Course,
):
    super_user_headers = get_superuser_token_headers(session=db)

    res = client.delete(
        f"{settings.API_V1_STR}/courses/{random_course.id}",
        headers=super_user_headers,
    )

    assert res.status_code == 200

    res = client.get(
        f"{settings.API_V1_STR}/courses", headers=super_user_headers
    )

    assert res.status_code == 200

    courses = res.json()

    assert all(x["id"] != str(random_course.id) for x in courses["data"])


def test_as_normal_user_delete_course(
    db: Session, client: TestClient, random_course: Course
):
    user = create_random_user(session=db)
    normal_user = user_authentication_headers(email=user.email, session=db)

    res = client.delete(
        f"{settings.API_V1_STR}/courses/{random_course.id}",
        headers=normal_user,
    )

    assert res.status_code == 403

    res = client.get(f"{settings.API_V1_STR}/courses", headers=normal_user)

    assert res.status_code == 200

    courses = res.json()

    assert courses
    assert any(x["id"] == str(random_course.id) for x in courses["data"])


def test_as_superuser_delete_unknown_course(
    db: Session, client: TestClient, random_course: Course
):
    super_user_headers = get_superuser_token_headers(session=db)

    res = client.delete(
        f"{settings.API_V1_STR}/courses/{uuid.uuid4()}",
        headers=super_user_headers,
    )

    assert res.status_code == 404

    res = client.get(
        f"{settings.API_V1_STR}/courses", headers=super_user_headers
    )

    assert res.status_code == 200

    courses = res.json()

    assert courses
    assert any(x["id"] == str(random_course.id) for x in courses["data"])


def test_as_superuser_delete_unkowncourse_malformed_uuid(
    db: Session, client: TestClient, random_course: Course
):
    super_user_headers = get_superuser_token_headers(session=db)
    id = "abrakadabra"

    res = client.delete(
        f"{settings.API_V1_STR}/courses/{id}",
        headers=super_user_headers,
    )

    assert res.status_code == 422

    res = client.get(
        f"{settings.API_V1_STR}/courses", headers=super_user_headers
    )

    assert res.status_code == 200

    courses = res.json()

    assert courses
    assert any(x["id"] == str(random_course.id) for x in courses["data"])


# {course_Id}/groups endpoint
# 1) Check that course doesnt exist
# 2) Check that Course Exists, and get all its majors and minors.
#
def test_course_id_groups_course_not_exists(
    db: Session, client: TestClient, random_user: Users
):
    course_id = uuid.uuid4()

    data = client.get(
        f"{settings.API_V1_STR}/courses/{course_id}/groups",
        headers=user_authentication_headers(
            email=random_user.email, session=db
        ),
    )
    assert data.status_code == 404


def test_course_id_groups(
    db: Session, client: TestClient, random_user: Users, course: Course
):
    headers = user_authentication_headers(email=random_user.email, session=db)

    res = client.get(
        f"{settings.API_V1_STR}/courses/{course.id}/groups", headers=headers
    )
    assert res.status_code == 200

    data: CourseGroupsPublic = CourseGroupsPublic.model_validate(res.json())

    assert len(data.data) == 2

    majors = {major.id: major for major in data.data}

    assert all(
        len(majors[major.id].minor) == len(major.minor_groups)
        for major in course.major_groups
    )


# @router.get("/{course_id}/completed")
# /{course_id}/completed endpoint
# 1) An unknown course gives 404.
# 2) Per major: the total questions, how many this user completed (a card due
#    in the future) and the percentage. Other users' cards don't count.
# TODO: Decide what a major with no questions should return. The inner joins
#       drop it today.
def test_course_completed_unknown_course(
    db: Session, client: TestClient, random_user: Users
):
    headers = user_authentication_headers(email=random_user.email, session=db)

    res = client.get(
        f"{settings.API_V1_STR}/courses/{uuid.uuid4()}/completed",
        headers=headers,
    )

    assert res.status_code == 404


# Dashboard:
# An unknown course gives 404.
# For a new user, every question in the course counts as due.
# Cards due in the future and other users' cards don't count.
# The session count matches what the due-questions route returns.

# TODO: Work on this later.
