# ELARA Migration Guide

## Overview
This document explains the migration from the monolithic Vision-Learning system to the modular ELARA enterprise architecture.

## What Changed

### 1. Application Name
- **Old**: Vision-Learning
- **New**: ELARA (Enterprise Learning and Academic Resource Application)

### 2. Architecture

#### Old Structure (Monolithic)
```
app.py (3000+ lines)
├── All classes in one file
├── All routes in one file
├── JSON file storage
└── No separation of concerns
```

#### New Structure (Modular)
```
app/
├── __init__.py (Application factory)
├── config/ (Environment-based configuration)
├── models/ (Database models with SQLAlchemy)
├── services/ (Business logic layer)
├── routes/ (Presentation layer with blueprints)
└── utils/ (Helper functions)
```

### 3. Data Storage

#### Old System
- JSON files in `user_data/` directory
- Manual file I/O operations
- No relationships or constraints
- Difficult to query and scale

#### New System
- **Development**: SQLite database (`elara_dev.db`)
- **Production**: PostgreSQL (AWS RDS recommended)
- SQLAlchemy ORM with relationships
- Database migrations with Flask-Migrate
- ACID compliance and data integrity

### 4. Configuration

#### Old System
```python
app.secret_key = os.urandom(24)
# Hardcoded settings
```

#### New System
```python
# Environment-based configuration
config = {
    'development': DevelopmentConfig,
    'production': ProductionConfig,
    'testing': TestingConfig
}
```

### 5. Entry Point

#### Old System
```bash
python app.py
```

#### New System
```bash
# Development
python run.py

# Production (via Procfile)
gunicorn run:app
```

## Migration Steps

### Step 1: Backup Old Data
```bash
# Backup user data
cp -r user_data/ user_data_backup/

# Backup old app
cp app.py app_old.py
```

### Step 2: Install New Dependencies
```bash
pip install -r requirements.txt
```

### Step 3: Initialize Database
```bash
# Create database tables
python -c "from app import create_app; from app.models.database import db; app = create_app('development'); app.app_context().push(); db.create_all()"
```

### Step 4: Load Course Data
```bash
# Import courses from JSON files
python load_courses.py
```

### Step 5: Migrate User Data (Optional)
If you need to migrate existing user data from JSON files:

```python
# Create a migration script
from app import create_app
from app.models.database import db, User
import json
import os

app = create_app('development')
with app.app_context():
    user_data_dir = "user_data"
    for filename in os.listdir(user_data_dir):
        if filename.endswith('.json'):
            username = filename.replace('.json', '')
            with open(os.path.join(user_data_dir, filename)) as f:
                data = json.load(f)
            
            # Create user (password needs to be reset)
            user = User(username=username)
            user.set_password('temporary_password')
            db.session.add(user)
    
    db.session.commit()
```

### Step 6: Test Locally
```bash
export FLASK_ENV=development
python run.py
```

Visit `http://localhost:5000` and test:
- User registration
- Login
- Course enrollment
- Journal entries
- Quiz generation

### Step 7: Deploy to Production
```bash
# Set environment variables in EB console first
./deploy.sh
```

## Key Differences for Developers

### 1. Database Queries

#### Old Way
```python
user_file = os.path.join(self.data_dir, f"{username}.json")
with open(user_file, 'r') as f:
    user_data = json.load(f)
```

#### New Way
```python
user = User.query.filter_by(username=username).first()
```

### 2. Creating Records

#### Old Way
```python
user_data = {"username": username, "courses": {}}
with open(user_file, 'w') as f:
    json.dump(user_data, f)
```

#### New Way
```python
user = User(username=username)
user.set_password(password)
db.session.add(user)
db.session.commit()
```

### 3. Relationships

#### Old Way
```python
# Manual data management
user_data['courses'][course_id] = {...}
```

#### New Way
```python
# Automatic relationship management
enrollment = Enrollment(user_id=user.id, course_id=course.id)
db.session.add(enrollment)
db.session.commit()
```

### 4. Adding New Routes

#### Old Way
```python
@app.route('/new-route')
def new_route():
    # All in app.py
```

#### New Way
```python
# In app/routes/appropriate_blueprint.py
@blueprint_name.route('/new-route')
def new_route():
    # Organized by feature
```

### 5. Adding New Services

#### Old Way
```python
# Add class to app.py
class NewService:
    pass
```

#### New Way
```python
# Create app/services/new_service.py
class NewService:
    @staticmethod
    def method():
        pass
```

## Benefits of New Architecture

### 1. Scalability
- Easy to add new features without touching existing code
- Database can handle millions of records
- Can add caching, load balancing, etc.

### 2. Maintainability
- Clear separation of concerns
- Easy to find and fix bugs
- Each module has a single responsibility

### 3. Testability
- Each component can be tested independently
- Mock services for unit testing
- Integration tests for routes

### 4. Security
- Environment-based secret management
- Database-level constraints
- Better session handling
- SQL injection protection via ORM

### 5. Performance
- Database connection pooling
- Query optimization
- Efficient data retrieval with relationships

### 6. Collaboration
- Multiple developers can work on different modules
- Clear code organization
- Better version control

## Troubleshooting

### Issue: Database not found
```bash
# Solution: Initialize database
python -c "from app import create_app; from app.models.database import db; app = create_app('development'); app.app_context().push(); db.create_all()"
```

### Issue: Import errors
```bash
# Solution: Ensure you're in the project root
cd /Users/garv/Desktop/ureca
python run.py
```

### Issue: AWS Bedrock errors
```bash
# Solution: Check AWS credentials
aws sts get-caller-identity

# Ensure region is correct
export AWS_REGION=us-east-1
```

### Issue: Old app.py conflicts
```bash
# Solution: Rename or remove old app.py
mv app.py app_old.py
```

## Rollback Plan

If you need to rollback to the old system:

```bash
# Restore old app.py
mv app_old.py app.py

# Restore old requirements
git checkout HEAD~1 requirements.txt

# Restore old Procfile
git checkout HEAD~1 Procfile

# Redeploy
./deploy.sh
```

## Next Steps

1. **Test thoroughly** in development
2. **Set up production database** (AWS RDS PostgreSQL)
3. **Configure environment variables** in EB console
4. **Deploy to production**
5. **Monitor logs** for any issues
6. **Gradually migrate users** if needed

## Support

For issues or questions:
- Check README.md for documentation
- Review code comments
- Check application logs
- Test in development environment first

## Conclusion

The new ELARA architecture provides a solid foundation for:
- Future feature development
- Scaling to more users
- Better performance and reliability
- Easier maintenance and debugging
- Professional enterprise-level code quality

The migration preserves all existing functionality while providing a much better foundation for growth.
