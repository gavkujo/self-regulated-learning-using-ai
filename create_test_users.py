#!/usr/bin/env python3
"""
Script to create test users
"""
from app import create_app
from app.models.database import db, User

def create_test_users():
    """Create test users"""
    app = create_app('development')
    
    with app.app_context():
        # Create test teacher
        teacher = User.query.filter_by(username='test-teach').first()
        if not teacher:
            teacher = User(username='test-teach', role='teacher')
            teacher.set_password('123')
            db.session.add(teacher)
            print("✓ Created test-teach (password: 123)")
        else:
            print("✓ test-teach already exists")
        
        # Create test student
        student = User.query.filter_by(username='test-stud').first()
        if not student:
            student = User(username='test-stud', role='student')
            student.set_password('123')
            db.session.add(student)
            print("✓ Created test-stud (password: 123)")
        else:
            print("✓ test-stud already exists")
        
        db.session.commit()
        print("\n✅ Test users ready!")
        print("Teacher: test-teach / 123")
        print("Student: test-stud / 123")

if __name__ == '__main__':
    create_test_users()
