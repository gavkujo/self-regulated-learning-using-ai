# Local Testing Guide

## Quick Start (3 Steps)

### 1. Run Setup Script
```bash
./setup_local.sh
```

This will:
- Install all dependencies
- Create SQLite database
- Add test users (test-teach/123, test-stud/123)
- Load sample courses

### 2. Start Server
```bash
python3 run.py
```

### 3. Open Browser
Visit: **http://localhost:5000**

---

## Test Accounts

**Teacher Account:**
- Username: `test-teach`
- Password: `123`
- Access: Teacher dashboard, create courses, monitor students

**Student Account:**
- Username: `test-stud`
- Password: `123`
- Access: Student dashboard, enroll in courses, learning features

---

## What to Test

### As Teacher (test-teach / 123)

1. **Login** → Redirects to teacher dashboard
2. **Create Course**:
   - Click "Create New Course"
   - Fill: Course ID (e.g., TEST101), Title, Description
   - Click "Create Course"
3. **Edit Course Content**:
   - Click "Edit Content" on your course
   - Add Topics → Add Pages → Add Sections
   - Sections can be: Text (Markdown), Image (URL), Video (URL)
   - Click "Save Changes"
4. **Publish Course**:
   - Click "Publish" button
   - Now students can see it
5. **View Students** (after student enrolls):
   - Click "View Students"
   - See student activity, scores, progress
   - Click student name → View detailed profile
6. **Add Comments**:
   - In student profile, view journal entries
   - Add feedback in comment box
   - Student will see it in their journal

### As Student (test-stud / 123)

1. **Login** → Redirects to student dashboard
2. **Browse Courses**:
   - Click "Courses" in nav
   - See available courses (published by teachers)
3. **Enroll**:
   - Click "Enroll" on a course
4. **Learn**:
   - Click "Continue Learning"
   - Navigate through topics and pages
5. **Journal**:
   - Click "Journal" in course menu
   - Write Forethought/Performance/Reflection entries
   - Get AI ratings and suggestions
   - See teacher comments (if teacher added any)
6. **Quiz**:
   - Click "Quiz"
   - Select topic, generate AI quiz
   - Take quiz, submit answers
   - Get instant feedback
7. **Chat**:
   - Academic Chat: Ask course questions
   - SRL Coach: Get learning strategy advice
8. **Analytics**:
   - View your progress, scores, engagement
   - See predicted grade
9. **SWOT**:
   - Get AI-generated SWOT analysis

---

## Manual Setup (if script fails)

```bash
# 1. Install dependencies
pip3 install -r requirements.txt

# 2. Initialize database
python3 -c "from app import create_app; from app.models.database import db; app = create_app('development'); app.app_context().push(); db.create_all()"

# 3. Create test users
python3 create_test_users.py

# 4. Load courses
python3 load_courses.py

# 5. Start server
python3 run.py
```

---

## Troubleshooting

### "Module not found" error
```bash
pip3 install -r requirements.txt
```

### Database errors
```bash
# Delete old database and recreate
rm elara_dev.db
python3 -c "from app import create_app; from app.models.database import db; app = create_app('development'); app.app_context().push(); db.create_all()"
python3 create_test_users.py
python3 load_courses.py
```

### Port already in use
```bash
# Change port in run.py or kill process on port 5000
lsof -ti:5000 | xargs kill -9
```

### AWS Bedrock errors (AI features)
- Make sure AWS CLI is configured: `aws configure`
- Check region is set to us-east-1
- AI features: Journal ratings, Quiz generation, Chat, SWOT

---

## Testing Checklist

### Teacher Features
- [ ] Login as teacher
- [ ] Create course
- [ ] Edit course content (add topics/pages/sections)
- [ ] Publish course
- [ ] View students list
- [ ] Click student name → view profile
- [ ] Add comment to student journal
- [ ] Manage course admins

### Student Features
- [ ] Login as student
- [ ] Browse courses
- [ ] Enroll in course
- [ ] View learning content
- [ ] Write journal entry (get AI rating)
- [ ] Generate and take quiz
- [ ] Chat with Academic tutor
- [ ] Chat with SRL coach
- [ ] View analytics
- [ ] View SWOT analysis
- [ ] See teacher comment in journal

### Integration
- [ ] Teacher creates course → Student can enroll
- [ ] Student writes journal → Teacher sees it
- [ ] Teacher adds comment → Student sees it
- [ ] Student takes quiz → Teacher sees score
- [ ] All animations work smoothly

---

## File Structure

```
elara_dev.db          # SQLite database (created on setup)
user_data/            # Old system (not used)
courses/              # Course JSON files
templates/            # HTML templates
static/               # CSS, JS, images
app/                  # Application code
  ├── models/         # Database models
  ├── services/       # Business logic
  ├── routes/         # URL routes
  └── config/         # Configuration
```

---

## Next Steps After Testing

1. Test all features locally
2. Fix any bugs
3. Commit changes: `git add -A && git commit -m "Description"`
4. Deploy to AWS: `./deploy.sh`

---

## Quick Commands

```bash
# Start server
python3 run.py

# Reset database
rm elara_dev.db && python3 -c "from app import create_app; from app.models.database import db; app = create_app('development'); app.app_context().push(); db.create_all()" && python3 create_test_users.py && python3 load_courses.py

# View logs
# Check terminal where run.py is running

# Stop server
# Press Ctrl+C in terminal
```
