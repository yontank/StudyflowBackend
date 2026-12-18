import json
import re
import sys
import uuid
from logging import Logger
from pathlib import Path

from sqlalchemy import exists
from sqlmodel import col, delete, select

from app.core.db import Session, engine
from app.models import (
    Course,
    CourseBase,
    Exam,
    ExamGroups,
    ExamHints,
    ExamQuestion,
    Semester,
)
from app.services.s3 import S3Service, get_s3_service

"""
Load Basic Courses, exams, and question images from a folder
into the database and s3.

Take a folder path with this expected layout:

| seedData
| \
|  FOLDER[<course_name>]
|   \
|       course.json
|       hints.json   (optional) {"<question stem>": ["hint 1", "hint 2", "hint 3"]}
|       groups.json  (optional) [{"name", "description", "questions": ["<stem>", ...]}]
|       FOLDER[<year><semester>-<moed(a1| a2 | b)>]
|       \
         <course_name>-<courseyear><course_semester>-<course_moed>-q<question-number><subquestion-letter>.png

Automation Steps:

1. enter a course folder, and read course.json to get the moed, name and year
2. for exams, the name is the folder name, <year><semester>-<moed> and moedyear can be gotten from there as well.
3. for questions, we need
    a) get the question number and sub question number (can be gotten from images)
    b) save the file name as a key for s3 in the database (question + solution)
    c) upload the image to s3
    """


log = Logger(__name__)
s3_service = get_s3_service()


def upload(s3: S3Service, path: Path, key: str) -> str:
    """Given a file, upload that file to the S3 bucket."""
    with path.open("rb") as file:
        return s3.upload_file(file, "image/png", key)


def read_questions(
    question_folder: Path, session: Session, exam_id: uuid.UUID, s3: S3Service
):
    """
    Read question images, with their solutions, and add them to the database.

    Check first if the question has a solution (ends with -sol.png), if it doesnt, exit.
    Get the file name, and extract the relevant values (as written in the module docstring)
    Upload question/solution to S3,
    """
    regex = r"-q(\d+)([a-z])$"

    for question in sorted(question_folder.glob("*.png")):
        # Get Answer Image and check it exists
        if question.stem.endswith("-sol"):
            continue

        solution = question.with_stem(question.stem + "-sol")
        if not solution.exists():
            raise FileNotFoundError(f"No solution image for {solution}")

        metadata = question.stem
        match = re.search(regex, metadata)

        if not match:
            raise Exception("Question cannot be parsed correctly")

        q, sq = (
            int(match.group(1)),
            ord(match.group(2)) - ord("a") + 1,
        )

        question_key = upload(s3, question, question.stem)
        sol_key = upload(s3, solution, solution.stem)

        # Find the question first, so running the script again updates it
        # instead of adding a duplicate.
        statement = select(ExamQuestion).where(
            ExamQuestion.exam_id == exam_id,
            ExamQuestion.question == q,
            ExamQuestion.sub_question == sq,
        )
        exam_question = session.exec(statement).one_or_none()
        if exam_question is None:
            exam_question = ExamQuestion(
                answer_key=sol_key,
                question_key=question_key,
                question=q,
                sub_question=sq,
                exam_id=exam_id,
            )
        else:
            exam_question.question_key = question_key
            exam_question.answer_key = sol_key
        session.add(exam_question)
        # Upload both answer and questions to the s3 bucket


def read_exams(exam_folder: Path, session: Session, course_id: uuid.UUID):
    """Go into Exam Folder, read json file, and go into questions images."""
    # Read Folder name to get metadata
    metadata = exam_folder.name
    regex = r"^([0-9]{4})([abc])\-([a][12]|[b])$"
    match = re.search(regex, metadata)

    if not match:
        log.fatal("Couldn't read metadata of %s", metadata)
        raise Exception("Couldn't read metadata of exam file")

    year, semester, moed = match.groups()
    # Create Exam Table if doesnt exist
    statement = select(Exam).where(
        Exam.course_id == course_id,
        Exam.year == int(year),
        Exam.semester == Semester(semester),
        Exam.moed == str(moed),
    )

    exam = session.exec(statement).one_or_none()
    if exam is None:
        exam = Exam(
            semester=Semester(semester),
            year=int(year),
            course_id=course_id,
            moed=moed,
            name=metadata,
        )
        session.add(exam)
        session.flush()  # write the row now; the commit happens in main()

    # go over each exam and add
    read_questions(exam_folder, session, exam.id, s3=s3_service)


def read_courses(course_path: Path, session: Session):
    """Read Course metadata json file create course db rows."""
    metadata = course_path / Path("course.json")
    if not metadata.exists():
        log.fatal("%s doesnt have course.json metadata", course_path)
        raise FileNotFoundError("course.json not found")

    # Write Json data to table
    with open(metadata) as json_data:
        d = json.load(json_data)
        d["code"] = str(d["code"])
        course_base = CourseBase.model_validate(d)
        # If the course Exists
        statement = select(Course).where(Course.code == course_base.code)

        course = session.exec(statement=statement).one_or_none()
        if course is None:
            course = Course(
                name=course_base.name,
                professor_name=course_base.professor_name,
                code=course_base.code,
            )
            session.add(course)
            session.flush()  # write the row now; the commit happens in main()

        for subfolder in [f for f in course_path.iterdir() if f.is_dir()]:
            read_exams(subfolder, session, course.id)

        read_hints(course_path, session)
        read_groups(course_path, session, course.id)


def question_by_key(session: Session, stem: str) -> ExamQuestion:
    """Get a question row by its Question s3 key."""
    # The file stem is the question's S3 key; .one() fails on a stem that isn't loaded.
    statement = select(ExamQuestion).where(ExamQuestion.question_key == stem)
    return session.exec(statement).one()


def read_hints(course_path: Path, session: Session) -> None:
    """Load hints.json: 3 hints per question, saved with level 1-3 in order."""
    path = course_path / "hints.json"
    if not path.exists():
        return

    for stem, hints in json.loads(path.read_text(encoding="utf-8")).items():
        question = question_by_key(session, stem)
        # Replace the question's hints, so running the script again doesn't add duplicates.
        session.exec(
            delete(ExamHints).where(col(ExamHints.question_id) == question.id)
        )
        session.add_all(
            ExamHints(hint=hint, level=level, question_id=question.id)
            for level, hint in enumerate(hints, start=1)
        )


def read_groups(
    course_path: Path, session: Session, course_id: uuid.UUID
) -> None:
    """Load groups.json: each question gets the group it's listed in."""
    path = course_path / "groups.json"
    if not path.exists():
        return

    # A group has no course of its own: the course's groups are the ones its questions point to.
    course_groups = session.exec(
        select(ExamGroups)
        .join(ExamQuestion, col(ExamQuestion.group_id) == col(ExamGroups.id))
        .join(Exam, col(Exam.id) == col(ExamQuestion.exam_id))
        .where(Exam.course_id == course_id)
        .distinct()
    ).all()
    groups = {group.group_name: group for group in course_groups}

    for entry in json.loads(path.read_text(encoding="utf-8")):
        group = groups.get(entry["name"])
        if group is None:
            group = ExamGroups(group_name=entry["name"])
            session.add(group)
            session.flush()  # the questions need the new group's id
        for stem in entry["questions"]:
            question_by_key(session, stem).group_id = group.id

    # Groups no question points to anymore were renamed or removed from groups.json.
    session.flush()
    session.exec(
        delete(ExamGroups).where(
            ~exists().where(col(ExamQuestion.group_id) == col(ExamGroups.id))
        )
    )


def main():
    """
    Create DB Objects from folder path.

    Given Folder path, as written above, connected to DB Instance, and adds everything to the database, be it Exams, Courses, Hints, Groups, etc.
    """
    if len(sys.argv) != 2:
        sys.exit("Usage: ./populate_s3.py [seed_data path]")

    path = Path(sys.argv[1])

    if not path.exists():
        sys.exit("Folder path sent doesnt exist")

    with Session(engine) as session:
        for subfolder in [f for f in path.iterdir() if f.is_dir()]:
            read_courses(subfolder, session)

        session.commit()


if __name__ == "__main__":
    main()
