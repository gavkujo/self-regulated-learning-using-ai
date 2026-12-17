# ELARA

ELARA is an AI-supported learning platform built with Flask and SQLAlchemy, deployed on AWS, and backed by a hosted PostgreSQL database.

_Development began in October 2025; the codebase moved to git in February 2026._

## System Overview

ELARA supports two core personas:

- Students use guided learning workflows, quizzes, journaling, analytics, and AI coaching.
- Teachers create and manage courses, monitor students, and provide feedback.

The current codebase is production-focused:

- Application runtime uses Flask + Gunicorn.
- Data persistence uses hosted PostgreSQL through `DATABASE_URL`.
- AI capabilities use AWS Bedrock.
- Course creation/editing is teacher-driven at runtime and persisted in the database (no local `courses/` content dependency).

## Product Features

### Student Features

- Account registration and login.
- Course browsing and enrollment.
- Learning view with topic/page progression tracking.
- SRL journals with AI scoring and improvement suggestions:
	- Forethought
	- Performance
	- Reflection
- AI-generated quizzes by topic and quiz submission scoring.
- AI feedback for incorrect quiz answers.
- Dual chat modes per course:
	- Academic tutor
	- SRL coach
- Personal analytics dashboard with engagement and performance summaries.
- AI-generated SWOT analysis from learner activity.

### Teacher Features

- Teacher role-based dashboard.
- Create new courses and structure content into topics/pages/sections.
- Edit course content through teacher authoring UI.
- Publish and unpublish courses.
- Manage course admins (co-teachers).
- View course-level student list and performance metrics.
- Open individual student profile for journals, quizzes, and progress.
- Add teacher comments to student journal entries.

### Shared Platform Features

- Role-aware routing and access control.
- Session-based authentication.
- Persistent activity records:
	- Journals
	- Quizzes
	- Learning progress
	- Chat history
- AI integration with retry-safe error handling and logging.

## Technical Details

### Stack

- Python 3
- Flask 3
- SQLAlchemy (Flask-SQLAlchemy)
- Flask-Migrate
- Gunicorn
- AWS Bedrock (`boto3`)
- PostgreSQL driver (`pg8000`)

### Architecture

The application follows a modular Flask structure:

- `app/routes`: HTTP endpoints and page/API handlers.
- `app/services`: domain logic and Bedrock integration.
- `app/models`: SQLAlchemy models and relationships.
- `app/config`: environment-based runtime configuration.
- `templates`: server-rendered Jinja templates.
- `static`: CSS, JavaScript, and image assets.

### Core Data Model

- `User`: authentication and role (`student`, `teacher`, `admin`).
- `Course`: metadata, creator, publication state, JSON content.
- `Enrollment`: user-course membership and progress.
- `LearningProgress`: topic/page activity and completion.
- `JournalEntry`: SRL journaling with ratings and teacher comments.
- `QuizAttempt`: generated questions, score, and percentage.
- `ChatHistory`: AI conversation records by course and chat type.
- `CourseAdmin`: co-teacher/admin mapping per course.

### Runtime and Configuration

Entrypoint:

- `Procfile` runs `gunicorn run:app`.
- `run.py` creates the Flask app via `create_app`.

Required environment variables:

- `DATABASE_URL` (required)
- `SECRET_KEY` (required)
- `FLASK_ENV` (`production` recommended in deployed environments)
- `AWS_REGION`
- `BEDROCK_MODEL_ID`

Optional environment variables:

- `DEV_DATABASE_URL` (development override)
- `TEST_DATABASE_URL` (test override)

Important: local SQLite fallback has been removed from runtime config. If database environment variables are missing, the app now fails fast.

## API Surface (High-Level)

Student APIs:

- `POST /api/register_course`
- `POST /api/unregister_course`
- `POST /api/journal/create`
- `POST /api/quiz/generate`
- `POST /api/quiz/submit`
- `POST /api/chat/send`
- `POST /api/chat/clear`
- `POST /api/learning/mark_page`
- `POST /api/learning/mark_topic`
- `GET /api/learning/get_progress`

Teacher APIs:

- `PUT /api/teacher/course/<course_id>/content`
- `POST /api/teacher/course/<course_id>/publish`
- `POST /api/teacher/course/<course_id>/admin`
- `DELETE /api/teacher/course/<course_id>/admin/<user_id>`
- `POST /api/teacher/journal/<entry_id>/comment`
- `DELETE /api/teacher/course/<course_id>/delete`

## Deployment Notes

- The repository is prepared for AWS deployment.
- Deployment config files have been sanitized to avoid committing credentials.
- Set secrets and database connection details through AWS environment configuration, not source control.
