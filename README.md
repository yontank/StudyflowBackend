<h2 align="center">Studyflow Backend</h2>
<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset=".github/readme/studyflow-backend-dark.png">
    <img alt="StudyFlow Backend" src=".github/readme/studyflow-backend.png" width="700">
  </picture>
</p>

<p align="center">
  <a href="https://github.com/yontank/StudyflowBackend/actions/workflows/test-backend.yml"><img src="https://github.com/yontank/StudyflowBackend/actions/workflows/test-backend.yml/badge.svg" alt="Tests"></a>
  <a href="https://github.com/yontank/StudyflowBackend/actions/workflows/deploy.yml"><img src="https://github.com/yontank/StudyflowBackend/actions/workflows/deploy.yml/badge.svg" alt="Deploy"></a>
  <img src="https://img.shields.io/badge/python-3.14-blue" alt="Python 3.14">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-green" alt="License"></a>
</p>

Studyflow is a backend server that takes past exams, splits their questions into topic groups, and lets users practice them with spaced repetition.

## Features

- Each course holds exams, and each exam's questions are sorted into topic groups
- Questions are stored as images, so you see each question as it appeared in the original exam
- Progress tracking for every course and question shows how well you're doing
- Each question's status shows which questions you struggle with most

## Setup

```bash
git clone https://github.com/yontank/StudyflowBackend.git
cd StudyflowBackend
cp .env.example .env        # then set GOOGLE_CLIENT_ID (see Configuration)
docker compose up -d
```

Once the stack is up in development:

| Service                    | URL                        |
|----------------------------|----------------------------|
| API                        | http://localhost:8000      |
| API docs                   | http://localhost:8000/docs |
| RustFS console (local S3)  | http://localhost:9001      |
| Traefik dashboard          | http://localhost:8090      |

To work on the backend outside Docker, see [backend/README.md](backend/README.md).

## Configuration

Every variable is described in [`.env.example`](.env.example). Its values work locally as they are, except one:

- `GOOGLE_CLIENT_ID`: the client ID of your Google Sign-In client, from Google Cloud Console. Login fails without a real one.

The bucket named in `S3_BUCKET` is created the first time you [load data](#loading-data).

For the server's values, see [Deployment](#deployment).

## Loading data

A fresh install has no courses. Load a folder of them with:

```bash
scripts/populate.sh path/to/data
```

The script rebuilds the backend image, starts the database and S3 if they aren't running, applies the migrations, creates the bucket, and loads every course in the folder. Running it again updates the courses, exams and questions already there instead of adding duplicates. If any part fails, nothing is saved to the database.

The folder holds one folder per course, and each course folder holds one folder per exam. The folder names don't matter: only the JSON files and the image names they list.

```
data/
└── calculus/
    ├── course.json
    └── 2024-a-moed-a/
        ├── exam.json
        ├── q1a.png          # question 1a
        └── q1a_sol.png      # its solution: the same name with _sol
```

`course.json`:

```json
{
  "name": "Calculus",
  "code": "12345",
  "professor_name": "Jane Doe"
}
```

`exam.json`:

```json
{
  "name": "Final exam",
  "year": 2024,
  "semester": "a",
  "moed": "a",
  "questions": [
    {
      "question": 1,
      "sub_question": 1,
      "question_key": "q1a.png",
      "answer_key": "",
      "group": "Integrals",
      "minor_group": "Integration by parts",
      "hints": ["Look for a product of two functions", "Pick u = x"]
    }
  ]
}
```

| Field                   | Notes                                                                                     |
|-------------------------|-------------------------------------------------------------------------------------------|
| `code`                  | The 5-digit course code. Loading again finds the course by it.                             |
| `semester`              | `a`, `b` or `c`                                                                           |
| `moed`                  | The exam sitting, up to 10 characters                                                     |
| `sub_question`          | 1 for (a), 2 for (b), and so on. Defaults to 1.                                            |
| `question_key`          | The question image's file name in the exam folder. Its solution must be next to it, with `_sol` added before the extension. |
| `answer_key`            | Required, but its value is ignored: the solution's file name comes from `question_key`.   |
| `group`, `minor_group`  | The topic and subtopic the question belongs to                                            |
| `hints`                 | Up to 3, shown in order                                                                   |

Images are uploaded as PNG.

## Testing

```bash
bash scripts/test.sh
```

## Deployment

Every push to `main` runs [`deploy.yml`](.github/workflows/deploy.yml).
