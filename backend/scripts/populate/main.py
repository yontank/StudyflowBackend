import logging
import sys
from pathlib import Path

from sqlmodel import Session

from app.core.db import engine
from scripts.populate.loader import (
    load_course,
    load_exam,
    load_group,
    load_hint,
    load_question,
)
from scripts.populate.storage import (
    CourseStorage,
    ExamStorage,
    QuestionsStorage,
)

log = logging.Logger(__name__)


def _create_question_key(
    question: QuestionsStorage, exam: ExamStorage, course: CourseStorage
):
    return question.question_filename(course, exam)


def main():
    """
    Load every course in the data folder given on the command line.

    Each course folder holds exam folders, and each exam's questions are
    loaded with their hints, group, and images. Everything is committed
    once at the end, and nothing is kept if any part fails.

    Run from backend/ as `python -m scripts.populate.main <data_folder>`.
    """
    if len(sys.argv) != 2:
        sys.exit(f"usage: ./{__name__} [data_folder]")
        return

    folder = Path(sys.argv[1])
    if not folder.exists():
        log.warning("Data folder doesnt exist")
        return

    with Session(engine) as session:
        try:
            # For loop for all the coursses
            for course_path in [f for f in folder.iterdir() if f.is_dir()]:
                course_db, course_storage = load_course(session, course_path)

                # Go into Every Exam Folder now
                for exam_path in [
                    f for f in course_path.iterdir() if f.is_dir()
                ]:
                    exam_db, exam_storage = load_exam(
                        session, course_db.id, exam_path
                    )

                    # Go over each question written now
                    # only get questions without _sol since those are the solutions.
                    for question in exam_storage.questions:
                        question_db, question_storage = load_question(
                            session,
                            question,
                            exam_db.id,
                            exam_path,
                            _create_question_key(
                                question, exam_storage, course_storage
                            ),
                        )
                        for i, hint in enumerate(question_storage.hints):
                            load_hint(session, question_db.id, hint, i + 1)

                        load_group(
                            session,
                            question_db.id,
                            question_storage.major_group,
                            question_storage.minor_group,
                            course_db.id,
                        )

            session.commit()
        except Exception:
            session.rollback()
            raise


if __name__ == "__main__":
    main()
