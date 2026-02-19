# ELARA Quick Start Guide

## What is ELARA?

ELARA (Enterprise Learning and Academic Resource Application) is your refactored, enterprise-level learning management system with:

✅ **Modular Architecture** - Clean separation of concerns  
✅ **Database-Driven** - PostgreSQL/SQLite with SQLAlchemy ORM  
✅ **AI-Powered** - AWS Bedrock integration for intelligent features  
✅ **Production-Ready** - Gunicorn, proper logging, error handling  
✅ **Scalable** - Easy to extend and maintain  

## Quick Start (Development)

### 1. Install Dependencies
```bash
pip install -r requirements.txt
```

### 2. Initialize Database
```bash
python -c "from app import create_app; from app.models.database import db; app = create_app('development'); app.app_context().push(); db.create_all()"
```

### 3. Load Courses
```bash
python load_courses.py
```

### 4. Run Application
```bash
python run.py
```

Visit: `http://localhost:5000`

## Quick Start (Production Deployment)

### 1. Set Environment Variables in AWS EB Console
```
FLASK_ENV=production
SECRET_KEY=<generate-secure-key>
DATABASE_URL=<postgresql-connection-string>
AWS_REGION=us-east-1
```

### 2. Deploy
```bash
./deploy.sh
```

### 3. Access Application
Visit: `Vision-lms-env.eba-zuggec2g.us-east-1.elasticbeanstalk.com`

## Project Structure

```
ureca/
├── app/                    # Main application package
│   ├── __init__.py        # App factory
│   ├── config/            # Configuration
│   ├── models/            # Database models
│   ├── services/          # Business logic
│   ├── routes/            # URL routes (blueprints)
│   └── utils/             # Helper functions
├── templates/             # HTML templates
├── static/                # CSS, JS, images
├── courses/               # Course JSON files
├── run.py                 # Application entry point
├── load_courses.py        # Course data loader
├── deploy.sh              # Deployment script
├── requirements.txt       # Python dependencies
├── Procfile               # EB process configuration
├── README.md              # Full documentation
└── MIGRATION_GUIDE.md     # Migration details
```

## Key Changes from Old System

| Aspect | Old (Vision-Learning) | New (ELARA) |
|--------|----------------------|-------------|
| **Name** | Vision-Learning | ELARA |
| **Architecture** | Monolithic (1 file) | Modular (organized packages) |
| **Data Storage** | JSON files | Database (PostgreSQL/SQLite) |
| **Configuration** | Hardcoded | Environment-based |
| **Server** | Flask dev server | Gunicorn (production) |
| **Code Lines** | 3000+ in one file | ~200-300 per module |
| **Scalability** | Limited | High |
| **Maintainability** | Difficult | Easy |

## Common Tasks

### Add a New Route
```python
# In app/routes/appropriate_blueprint.py
@blueprint.route('/new-route')
@login_required
def new_route():
    return render_template('new_template.html')
```

### Add a New Service
```python
# Create app/services/new_service.py
class NewService:
    @staticmethod
    def do_something():
        # Business logic here
        pass
```

### Add a New Model
```python
# In app/models/database.py
class NewModel(db.Model):
    __tablename__ = 'new_table'
    id = db.Column(db.Integer, primary_key=True)
    # Add fields...
```

### Query Database
```python
from app.models.database import User, Course

# Get user
user = User.query.filter_by(username='john').first()

# Get all courses
courses = Course.query.all()

# Get with relationship
enrollments = user.enrollments
```

## Environment Variables

Create `.env` file (copy from `.env.template`):

```bash
FLASK_ENV=development
SECRET_KEY=your-secret-key
AWS_REGION=us-east-1
BEDROCK_MODEL_ID=anthropic.claude-3-sonnet-20240229-v1:0
```

## Testing

### Test Locally
```bash
# Start server
python run.py

# In browser, test:
# - Registration: http://localhost:5000/register
# - Login: http://localhost:5000/login
# - Dashboard: http://localhost:5000/dashboard
```

### Test API Endpoints
```bash
# Using curl
curl -X POST http://localhost:5000/api/register_course \
  -H "Content-Type: application/json" \
  -d '{"course_id": "CS101"}'
```

## Deployment Checklist

- [ ] Set `FLASK_ENV=production`
- [ ] Set secure `SECRET_KEY`
- [ ] Configure `DATABASE_URL` (PostgreSQL)
- [ ] Set `AWS_REGION`
- [ ] Test locally first
- [ ] Commit changes to git
- [ ] Run `./deploy.sh`
- [ ] Monitor EB logs
- [ ] Test production URL

## Troubleshooting

### Can't import app
```bash
# Make sure you're in project root
cd /Users/garv/Desktop/ureca
```

### Database errors
```bash
# Reinitialize database
rm elara_dev.db
python -c "from app import create_app; from app.models.database import db; app = create_app('development'); app.app_context().push(); db.create_all()"
python load_courses.py
```

### AWS Bedrock errors
```bash
# Check credentials
aws sts get-caller-identity

# Check region
echo $AWS_REGION
```

## Resources

- **Full Documentation**: See `README.md`
- **Migration Guide**: See `MIGRATION_GUIDE.md`
- **Flask Docs**: https://flask.palletsprojects.com/
- **SQLAlchemy Docs**: https://docs.sqlalchemy.org/

## Support

For issues:
1. Check logs: `tail -f /var/log/eb-engine.log` (on EB)
2. Review error messages
3. Test in development first
4. Check environment variables

## Next Steps

1. ✅ Review the new architecture
2. ✅ Test locally
3. ✅ Set up production database (RDS)
4. ✅ Deploy to production
5. ✅ Monitor and iterate

---

**Welcome to ELARA - Your enterprise-level learning platform!** 🚀
