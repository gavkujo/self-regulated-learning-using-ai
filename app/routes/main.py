from flask import Blueprint, render_template, session, redirect, url_for
from app.routes.auth import login_required
from app.services.course_service import CourseService
from app.models.database import QuizAttempt, JournalEntry, LearningProgress, Enrollment
import logging

logger = logging.getLogger(__name__)

main_bp = Blueprint('main', __name__)

@main_bp.route('/')
def index():
    """Home page"""
    return render_template('index.html')

@main_bp.route('/dashboard')
@login_required
def dashboard():
    """Dashboard page - redirect based on role"""
    user_role = session.get('role', 'student')
    
    # Redirect teachers to teacher dashboard
    if user_role in ['teacher', 'admin']:
        return redirect(url_for('teacher.dashboard'))
    
    # Student dashboard
    user_id = session['user_id']
    username = session['username']
    
    # Get user enrollments
    enrollments = CourseService.get_user_enrollments(user_id)
    
    registered_courses = []
    for enrollment in enrollments:
        course = enrollment.course
        registered_courses.append({
            'id': course.course_id,
            'name': course.title,
            'progress': enrollment.progress,
            'professor': course.instructor
        })
    
    # Get recent activity
    recent_quizzes = QuizAttempt.query.filter_by(user_id=user_id)\
        .order_by(QuizAttempt.created_at.desc()).limit(3).all()
    
    recent_journals = JournalEntry.query.filter_by(user_id=user_id)\
        .order_by(JournalEntry.created_at.desc()).limit(3).all()
    
    recent_activity = []
    
    for quiz in recent_quizzes:
        course = CourseService.get_by_course_id(quiz.course_id)
        recent_activity.append({
            'timestamp': quiz.created_at.strftime("%Y-%m-%d %H:%M"),
            'type': 'Quiz',
            'course': course.title if course else quiz.course_id,
            'details': f"Completed quiz on {quiz.topic or 'General'} with score {quiz.percentage:.1f}%"
        })
    
    for journal in recent_journals:
        course = CourseService.get_by_course_id(journal.course_id)
        recent_activity.append({
            'timestamp': journal.created_at.strftime("%Y-%m-%d %H:%M"),
            'type': f"{journal.journal_type.capitalize()} Journal",
            'course': course.title if course else journal.course_id,
            'details': f"Created entry with rating {journal.rating or 0}/10"
        })
    
    # Sort by timestamp
    recent_activity.sort(key=lambda x: x['timestamp'], reverse=True)
    recent_activity = recent_activity[:5]
    
    # Calculate total activities
    total_quizzes = QuizAttempt.query.filter_by(user_id=user_id).count()
    total_journals = JournalEntry.query.filter_by(user_id=user_id).count()
    total_activities = total_quizzes + total_journals
    
    return render_template('dashboard.html',
                          username=username,
                          courses=registered_courses,
                          recent_activity=recent_activity,
                          total_activities=total_activities)

@main_bp.route('/analytics')
@login_required
def analytics():
    """Analytics page"""
    try:
        return render_template('analytics.html', analytics={
            'engagement': {
                'total_quizzes': 0,
                'journal_entries': 0,
                'topic_stats': {'completed': 0, 'in_progress': 0, 'not_started': 2},
                'overall_engagement': 0,
                'goal_specificity_score': 0,
                'reflection_depth_score': 0
            },
            'quiz': {
                'percentage': 0,
                'correct_answers': 0
            },
            'predicted': {
                'letter_grade': 'N/A',
                'percentage': 0
            }
        })
    except Exception as e:
        return f"Error: {str(e)}", 500
