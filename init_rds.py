#!/usr/bin/env python3
"""
Initialize RDS database with courses and a test teacher account
"""
import os
os.environ['DATABASE_URL'] = 'postgresql+pg8000://elara_admin:REDACTED_DB_PASSWORD@REDACTED_RDS_HOST:5432/elara'

from app import create_app
from app.models.database import db, User, Course
import json
import glob

app = create_app('production')

with app.app_context():
    print("🔍 Checking RDS connection...")
    
    # Check if tables exist
    try:
        user_count = User.query.count()
        course_count = Course.query.count()
        print(f"✅ Connected to RDS! Current state:")
        print(f"   - Users: {user_count}")
        print(f"   - Courses: {course_count}")
    except Exception as e:
        print(f"❌ Database error: {e}")
        exit(1)
    
    # Create test teacher if doesn't exist
    teacher = User.query.filter_by(username='teacher_test').first()
    if not teacher:
        print("\n📝 Creating teacher_test account...")
        teacher = User(username='teacher_test', role='teacher')
        teacher.set_password('teacher123')
        db.session.add(teacher)
        db.session.commit()
        print("✅ Teacher account created! (username: teacher_test, password: teacher123)")
    else:
        print("\n✅ teacher_test account already exists")
    
    # Create test student if doesn't exist
    student = User.query.filter_by(username='student_test').first()
    if not student:
        print("\n📝 Creating student_test account...")
        student = User(username='student_test', role='student')
        student.set_password('student123')
        db.session.add(student)
        db.session.commit()
        print("✅ Student account created! (username: student_test, password: student123)")
    else:
        print("\n✅ student_test account already exists")
    
    # Load courses from JSON files
    print("\n📚 Loading courses from JSON files...")
    course_files = glob.glob('courses/*.json')
    
    for course_file in course_files:
        with open(course_file, 'r') as f:
            course_data = json.load(f)
        
        course_id = course_data.get('courseId')
        existing = Course.query.filter_by(course_id=course_id).first()
        
        if not existing:
            course = Course(
                course_id=course_id,
                title=course_data.get('title', 'Untitled Course'),
                description=course_data.get('description', ''),
                instructor=course_data.get('instructor', 'Unknown'),
                creator_id=teacher.id,
                is_published=True
            )
            course.set_content(course_data)
            db.session.add(course)
            print(f"   ✅ Loaded: {course_data.get('title')}")
        else:
            print(f"   ⏭️  Skipped (exists): {course_data.get('title')}")
    
    db.session.commit()
    
    print("\n" + "="*50)
    print("🎉 RDS Initialization Complete!")
    print("="*50)
    print("\nYou can now login at:")
    print("🔗 http://Vision-lms-env.eba-zuggec2g.us-east-1.elasticbeanstalk.com/login")
    print("\nTest Accounts:")
    print("  👨‍🏫 Teacher: teacher_test / teacher123")
    print("  👨‍🎓 Student: student_test / student123")
