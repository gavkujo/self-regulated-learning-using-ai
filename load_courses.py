#!/usr/bin/env python3
"""
Script to load course data from JSON files into the database
"""
import os
import json
from app import create_app
from app.models.database import db, Course

def load_courses():
    """Load courses from JSON files"""
    app = create_app('development')
    
    with app.app_context():
        courses_dir = "courses"
        
        if not os.path.exists(courses_dir):
            print(f"Courses directory not found: {courses_dir}")
            return
        
        course_files = [f for f in os.listdir(courses_dir) if f.endswith('.json')]
        
        for file_name in course_files:
            course_id = file_name.split('.')[0]
            file_path = os.path.join(courses_dir, file_name)
            
            try:
                with open(file_path, 'r') as f:
                    course_data = json.load(f)
                
                # Check if course already exists
                existing = Course.query.filter_by(course_id=course_id).first()
                
                if existing:
                    print(f"Course {course_id} already exists, skipping...")
                    continue
                
                # Create new course
                course = Course(
                    course_id=course_id,
                    title=course_data.get('title', ''),
                    description=course_data.get('description', ''),
                    instructor=course_data.get('instructor', '')
                )
                course.set_content(course_data)
                
                db.session.add(course)
                db.session.commit()
                
                print(f"Loaded course: {course.title} ({course_id})")
                
            except Exception as e:
                print(f"Error loading course {course_id}: {str(e)}")
                db.session.rollback()

if __name__ == '__main__':
    load_courses()
