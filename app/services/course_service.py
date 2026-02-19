import json
import logging
from app.models.database import db, Course, Enrollment, User

logger = logging.getLogger(__name__)

class CourseService:
    """Service for course management"""
    
    @staticmethod
    def get_all_courses():
        """Get all courses"""
        return Course.query.all()
    
    @staticmethod
    def get_by_course_id(course_id):
        """Get course by course_id"""
        return Course.query.filter_by(course_id=course_id).first()
    
    @staticmethod
    def create_course(course_id, title, description, instructor, content):
        """
        Create a new course
        
        Args:
            course_id: Unique course identifier
            title: Course title
            description: Course description
            instructor: Instructor name
            content: Course content dictionary
            
        Returns:
            tuple: (success: bool, message: str, course: Course or None)
        """
        if Course.query.filter_by(course_id=course_id).first():
            return False, "Course ID already exists.", None
        
        try:
            course = Course(
                course_id=course_id,
                title=title,
                description=description,
                instructor=instructor
            )
            course.set_content(content)
            
            db.session.add(course)
            db.session.commit()
            
            logger.info(f"Course created: {course_id}")
            return True, "Course created successfully.", course
            
        except Exception as e:
            db.session.rollback()
            logger.error(f"Error creating course: {str(e)}")
            return False, "Error creating course.", None
    
    @staticmethod
    def enroll_user(user_id, course_id):
        """
        Enroll user in course
        
        Args:
            user_id: User ID
            course_id: Course ID (course_id field, not primary key)
            
        Returns:
            tuple: (success: bool, message: str)
        """
        course = Course.query.filter_by(course_id=course_id).first()
        if not course:
            return False, "Course not found."
        
        # Check if already enrolled
        existing = Enrollment.query.filter_by(
            user_id=user_id,
            course_id=course.id
        ).first()
        
        if existing:
            return False, "Already enrolled in this course."
        
        try:
            enrollment = Enrollment(user_id=user_id, course_id=course.id)
            db.session.add(enrollment)
            db.session.commit()
            
            logger.info(f"User {user_id} enrolled in course {course_id}")
            return True, "Successfully enrolled in course."
            
        except Exception as e:
            db.session.rollback()
            logger.error(f"Error enrolling user: {str(e)}")
            return False, "Error enrolling in course."
    
    @staticmethod
    def unenroll_user(user_id, course_id):
        """Unenroll user from course"""
        course = Course.query.filter_by(course_id=course_id).first()
        if not course:
            return False, "Course not found."
        
        enrollment = Enrollment.query.filter_by(
            user_id=user_id,
            course_id=course.id
        ).first()
        
        if not enrollment:
            return False, "Not enrolled in this course."
        
        try:
            db.session.delete(enrollment)
            db.session.commit()
            
            logger.info(f"User {user_id} unenrolled from course {course_id}")
            return True, "Successfully unenrolled from course."
            
        except Exception as e:
            db.session.rollback()
            logger.error(f"Error unenrolling user: {str(e)}")
            return False, "Error unenrolling from course."
    
    @staticmethod
    def get_user_enrollments(user_id):
        """Get all enrollments for a user"""
        return Enrollment.query.filter_by(user_id=user_id).all()
    
    @staticmethod
    def get_enrollment(user_id, course_id):
        """Get specific enrollment"""
        course = Course.query.filter_by(course_id=course_id).first()
        if not course:
            return None
        
        return Enrollment.query.filter_by(
            user_id=user_id,
            course_id=course.id
        ).first()
