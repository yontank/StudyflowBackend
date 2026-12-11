import json
import re
import sys
import uuid
from logging import Logger
from pathlib import Path

from sqlmodel import select

from app.core.db import Session, engine
from app.models import (
    Course,
    CourseBase,
    Exam,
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


def exists_or_add():
    pass


def upload(s3: S3Service, path: Path, key: str) -> str:
    with path.open("rb") as file:
        return s3.upload_file(file, "image/png", key)


def read_questions(
    question_folder: Path, session: Session, exam_id: uuid.UUID, s3: S3Service
):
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


def main():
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
