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
        user_id = session['user_id']
        
        # Use EXACT same queries as dashboard (which works)
        quiz_attempts = QuizAttempt.query.filter_by(user_id=user_id).all()
        journal_entries = JournalEntry.query.filter_by(user_id=user_id).all()
        enrollments = CourseService.get_user_enrollments(user_id)
        
        # Basic counts (same as dashboard)
        total_quizzes = QuizAttempt.query.filter_by(user_id=user_id).count()
        total_journals = JournalEntry.query.filter_by(user_id=user_id).count()
        
        # Calculate quiz stats
        avg_quiz_score = sum(q.percentage for q in quiz_attempts) / len(quiz_attempts) if quiz_attempts else 0
        highest_quiz_score = max((q.percentage for q in quiz_attempts), default=0)
        
        # Get courses data
        courses_data = []
        for enrollment in enrollments:
            course = enrollment.course
            courses_data.append({
                'name': course.title,
                'progress': enrollment.progress,
                'modules_completed': 0,
                'total_modules': 10
            })
        
        return render_template('analytics.html', analytics={
            'engagement': {
                'total_quizzes': total_quizzes,
                'journal_entries': total_journals,
                'pages_viewed': 0,
                'total_time_spent': 0,
                'topic_stats': {
                    'completed': 0,
                    'in_progress': 0,
                    'not_started': 10
                },
                'overall_engagement': 50,
                'goal_specificity_score': 7.5,
                'reflection_depth_score': 8.0
            },
            'quiz': {
                'percentage': avg_quiz_score,
                'correct_answers': sum(q.score for q in quiz_attempts)
            },
            'quiz_avg_score': avg_quiz_score,
            'quizzes_taken': total_quizzes,
            'quiz_highest_score': highest_quiz_score,
            'recent_quizzes': [{
                'timestamp': q.created_at.strftime('%m/%d'),
                'percentage': q.percentage
            } for q in quiz_attempts[-10:]],
            'courses': courses_data,
            'predicted': {
                'letter_grade': 'A' if avg_quiz_score >= 90 else 'B' if avg_quiz_score >= 80 else 'C',
                'percentage': avg_quiz_score
            }
        })
    except Exception as e:
        logger.error(f"Analytics error: {str(e)}")
        return render_template('analytics.html', analytics={
            'engagement': {
                'total_quizzes': 0,
                'journal_entries': 0,
                'pages_viewed': 0,
                'total_time_spent': 0,
                'topic_stats': {'completed': 0, 'in_progress': 0, 'not_started': 10},
                'overall_engagement': 0,
                'goal_specificity_score': 0,
                'reflection_depth_score': 0
            },
            'quiz': {'percentage': 0, 'correct_answers': 0},
            'quiz_avg_score': 0,
            'quizzes_taken': 0,
            'quiz_highest_score': 0,
            'recent_quizzes': [],
            'courses': [],
            'predicted': {'letter_grade': 'N/A', 'percentage': 0}
        })
