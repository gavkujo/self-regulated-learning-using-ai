# ELARA - Enterprise Learning and Academic Resource Application

## Overview
ELARA is a modular, enterprise-level learning management system built with Flask, featuring AI-powered coaching, self-regulated learning tools, and comprehensive analytics.

## Architecture

### Modular Structure
```
app/
├── __init__.py           # Application factory
├── config/
│   └── settings.py       # Environment-based configuration
├── models/
│   └── database.py       # SQLAlchemy ORM models
├── services/
│   ├── bedrock_service.py    # AWS Bedrock AI service
│   ├── user_service.py       # User management
│   └── course_service.py     # Course management
├── routes/
│   ├── auth.py          # Authentication routes
│   ├── main.py          # Dashboard and main pages
│   ├── courses.py       # Course-related routes
│   └── api.py           # REST API endpoints
└── utils/               # Utility functions

templates/               # Jinja2 templates
static/                  # CSS, JS, images
courses/                 # Course JSON files
```

## Key Features

### Enterprise-Level Backend
- **Modular Design**: Separation of concerns with blueprints, services, and models
- **Database**: SQLAlchemy ORM with support for PostgreSQL (production) and SQLite (development)
- **Configuration Management**: Environment-based settings (dev, prod, test)
- **Logging**: Structured logging for debugging and monitoring
- **Error Handling**: Comprehensive error handling across all layers
- **Production-Ready**: Gunicorn WSGI server for production deployment

### Technology Stack
- **Framework**: Flask 3.0
- **ORM**: SQLAlchemy with Flask-SQLAlchemy
- **Database**: PostgreSQL (production), SQLite (development)
- **AI**: AWS Bedrock (Claude 3 Sonnet)
- **Migration**: Flask-Migrate (Alembic)
- **Server**: Gunicorn

## Setup

### Development Environment

1. **Install dependencies**:
```bash
pip install -r requirements.txt
```

2. **Set environment variables**:
```bash
export FLASK_ENV=development
export SECRET_KEY=your-secret-key
export AWS_REGION=us-east-1
```

3. **Initialize database**:
```bash
python -c "from app import create_app; from app.models.database import db; app = create_app('development'); app.app_context().push(); db.create_all()"
```

4. **Load course data**:
```bash
python load_courses.py
```

5. **Run development server**:
```bash
python run.py
```

### Production Deployment (AWS Elastic Beanstalk)

1. **Set environment variables** in EB console:
```
FLASK_ENV=production
SECRET_KEY=<secure-random-key>
DATABASE_URL=postgresql://user:pass@host:5432/dbname
AWS_REGION=us-east-1
```

2. **Deploy**:
```bash
./deploy.sh
```

## Database Models

### User
- Authentication and profile management
- Relationships: enrollments, journal_entries, quiz_attempts

### Course
- Course content and metadata
- JSON-based content storage for flexibility

### Enrollment
- Links users to courses
- Tracks progress

### JournalEntry
- Self-regulated learning journal entries
- Types: forethought, performance, reflection

### QuizAttempt
- Quiz attempts and scores
- AI-generated questions

### LearningProgress
- Tracks page/topic completion
- Time spent tracking

### ChatHistory
- Stores AI chat conversations
- Types: academic, srl (self-regulated learning)

## API Endpoints

### Authentication
- `POST /login` - User login
- `POST /register` - User registration
- `GET /logout` - User logout

### Courses
- `GET /courses` - List all courses
- `GET /course/<course_id>` - Course details
- `POST /api/register_course` - Enroll in course
- `POST /api/unregister_course` - Unenroll from course

### Learning
- `POST /api/journal/create` - Create journal entry
- `POST /api/quiz/generate` - Generate AI quiz
- `POST /api/quiz/submit` - Submit quiz answers

### Analytics
- `GET /analytics` - View analytics dashboard

## Configuration

### Environment Variables
- `FLASK_ENV`: Environment (development/production/testing)
- `SECRET_KEY`: Flask secret key for sessions
- `DATABASE_URL`: Database connection string
- `AWS_REGION`: AWS region for Bedrock
- `BEDROCK_MODEL_ID`: AI model identifier

## Migration from Old System

The old monolithic `app.py` has been refactored into:
- **Models**: Data layer with SQLAlchemy ORM
- **Services**: Business logic layer
- **Routes**: Presentation layer with Flask blueprints
- **Config**: Environment-based configuration

### Benefits
1. **Scalability**: Easy to add new features and services
2. **Maintainability**: Clear separation of concerns
3. **Testability**: Each component can be tested independently
4. **Security**: Better secret management and session handling
5. **Performance**: Database connection pooling, query optimization
6. **Deployment**: Production-ready with Gunicorn

## Deployment URL

The application is deployed at the default Elastic Beanstalk URL:
`Vision-lms-env.eba-zuggec2g.us-east-1.elasticbeanstalk.com`

Custom domain (garvsachdev.com/visionlearning) has been removed as requested.

## Development Workflow

1. Make changes to code
2. Test locally: `python run.py`
3. Commit changes: `git add . && git commit -m "Description"`
4. Deploy: `./deploy.sh`

## Future Enhancements

- [ ] Add Redis for caching and session storage
- [ ] Implement Celery for background tasks
- [ ] Add comprehensive unit and integration tests
- [ ] Implement API rate limiting
- [ ] Add WebSocket support for real-time features
- [ ] Implement OAuth2 authentication
- [ ] Add Docker containerization
- [ ] Set up CI/CD pipeline

## License
Created as part of the URECA Programme
