import logging
from app.models.database import db, Course, User, Enrollment, CourseAdmin, QuizAttempt, JournalEntry
from sqlalchemy import func

logger = logging.getLogger(__name__)

class TeacherService:
    """Service for teacher/instructor operations"""
    
    @staticmethod
    def is_teacher(user_id):
        """Check if user is a teacher"""
        user = User.query.get(user_id)
        return user and user.role in ['teacher', 'admin']
    
    @staticmethod
    def is_course_admin(user_id, course_id):
        """Check if user is admin of a course"""
        course = Course.query.filter_by(course_id=course_id).first()
        if not course:
            return False
        
        # Creator is always admin
        if course.creator_id == user_id:
            return True
        
        # Check if added as admin
        admin = CourseAdmin.query.filter_by(
            course_id=course.id,
            user_id=user_id
        ).first()
        
        return admin is not None
    
    @staticmethod
    def get_teacher_courses(user_id):
        """Get all courses where user is creator or admin"""
        # Courses created by user
        created = Course.query.filter_by(creator_id=user_id).all()
        
        # Courses where user is admin
        admin_records = CourseAdmin.query.filter_by(user_id=user_id).all()
        admin_courses = [a.course for a in admin_records]
        
        # Combine and deduplicate
        all_courses = {c.id: c for c in created + admin_courses}
        return list(all_courses.values())
    
    @staticmethod
    def get_course_students(course_id):
        """Get all students enrolled in a course"""
        course = Course.query.filter_by(course_id=course_id).first()
        if not course:
            return []
        
        enrollments = Enrollment.query.filter_by(course_id=course.id).all()
        
        students = []
        for enrollment in enrollments:
            user = enrollment.user
            
            # Get student stats
            quiz_attempts = QuizAttempt.query.filter_by(
                user_id=user.id,
                course_id=course_id
            ).all()
            
            journal_entries = JournalEntry.query.filter_by(
                user_id=user.id,
                course_id=course_id
            ).all()
            
            avg_score = sum(q.percentage for q in quiz_attempts) / len(quiz_attempts) if quiz_attempts else 0
            
            students.append({
                'id': user.id,
                'username': user.username,
                'progress': enrollment.progress,
                'enrolled_at': enrollment.enrolled_at,
                'quiz_count': len(quiz_attempts),
                'journal_count': len(journal_entries),
                'avg_score': round(avg_score, 1),
                'last_activity': max(
                    [q.created_at for q in quiz_attempts] + 
                    [j.created_at for j in journal_entries],
                    default=enrollment.enrolled_at
                )
            })
        
        return students
    
    @staticmethod
    def get_course_stats(course_id):
        """Get statistics for a course"""
        course = Course.query.filter_by(course_id=course_id).first()
        if not course:
            return None
        
        enrollments = Enrollment.query.filter_by(course_id=course.id).all()
        student_count = len(enrollments)
        
        # Get all quiz attempts for this course
        quiz_attempts = QuizAttempt.query.filter_by(course_id=course_id).all()
        
        # Get all journal entries for this course
        journal_entries = JournalEntry.query.filter_by(course_id=course_id).all()
        
        # Calculate averages
        avg_progress = sum(e.progress for e in enrollments) / student_count if student_count > 0 else 0
        avg_quiz_score = sum(q.percentage for q in quiz_attempts) / len(quiz_attempts) if quiz_attempts else 0
        
        # Active students (activity in last 7 days)
        from datetime import datetime, timedelta
        week_ago = datetime.utcnow() - timedelta(days=7)
        
        active_students = set()
        for q in quiz_attempts:
            if q.created_at >= week_ago:
                active_students.add(q.user_id)
        for j in journal_entries:
            if j.created_at >= week_ago:
                active_students.add(j.user_id)
        
        return {
            'student_count': student_count,
            'avg_progress': round(avg_progress, 1),
            'avg_quiz_score': round(avg_quiz_score, 1),
            'total_quizzes': len(quiz_attempts),
            'total_journals': len(journal_entries),
            'active_students': len(active_students),
            'completion_rate': round(sum(1 for e in enrollments if e.progress >= 100) / student_count * 100, 1) if student_count > 0 else 0
        }
    
    @staticmethod
    def add_course_admin(course_id, username, added_by_user_id):
        """Add a teacher as course admin"""
        course = Course.query.filter_by(course_id=course_id).first()
        if not course:
            return False, "Course not found"
        
        # Check if requester is course admin
        if not TeacherService.is_course_admin(added_by_user_id, course_id):
            return False, "You don't have permission to add admins"
        
        # Find user to add
        user = User.query.filter_by(username=username).first()
        if not user:
            return False, "User not found"
        
        if user.role not in ['teacher', 'admin']:
            return False, "User must be a teacher"
        
        # Check if already admin
        if course.creator_id == user.id:
            return False, "User is already the course creator"
        
        existing = CourseAdmin.query.filter_by(
            course_id=course.id,
            user_id=user.id
        ).first()
        
        if existing:
            return False, "User is already an admin"
        
        try:
            admin = CourseAdmin(course_id=course.id, user_id=user.id)
            db.session.add(admin)
            db.session.commit()
            return True, f"{username} added as course admin"
        except Exception as e:
            db.session.rollback()
            logger.error(f"Error adding course admin: {str(e)}")
            return False, "Error adding admin"
    
    @staticmethod
    def remove_course_admin(course_id, user_id, removed_by_user_id):
        """Remove a course admin"""
        course = Course.query.filter_by(course_id=course_id).first()
        if not course:
            return False, "Course not found"
        
        # Check if requester is course admin
        if not TeacherService.is_course_admin(removed_by_user_id, course_id):
            return False, "You don't have permission"
        
        # Can't remove creator
        if course.creator_id == user_id:
            return False, "Cannot remove course creator"
        
        admin = CourseAdmin.query.filter_by(
            course_id=course.id,
            user_id=user_id
        ).first()
        
        if not admin:
            return False, "User is not an admin"
        
        try:
            db.session.delete(admin)
            db.session.commit()
            return True, "Admin removed"
        except Exception as e:
            db.session.rollback()
            logger.error(f"Error removing admin: {str(e)}")
            return False, "Error removing admin"
