from flask import Blueprint, render_template, session, redirect, url_for
from app.routes.auth import login_required
from app.services.course_service import CourseService
from app.models.database import QuizAttempt, JournalEntry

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
    """Analytics page - redirect based on role"""
    user_role = session.get('role', 'student')
    
    # Redirect teachers to teacher dashboard (teachers don't have separate analytics)
    if user_role in ['teacher', 'admin']:
        return redirect(url_for('teacher.dashboard'))
    
    # Student analytics
    user_id = session['user_id']
    
    # Get all quiz attempts
    quiz_attempts = QuizAttempt.query.filter_by(user_id=user_id)\
        .order_by(QuizAttempt.created_at.desc()).all()
    
    # Calculate overall quiz performance
    total_points = sum(q.score for q in quiz_attempts)
    total_possible = sum(q.total for q in quiz_attempts)
    overall_quiz_percentage = (total_points / total_possible * 100) if total_possible > 0 else 0
    
    # Determine quiz letter grade
    quiz_letter_grade = "F"
    if overall_quiz_percentage >= 90:
        quiz_letter_grade = "A"
    elif overall_quiz_percentage >= 80:
        quiz_letter_grade = "B"
    elif overall_quiz_percentage >= 70:
        quiz_letter_grade = "C"
    elif overall_quiz_percentage >= 60:
        quiz_letter_grade = "D"
    
    # Get journal metrics
    journal_entries = JournalEntry.query.filter_by(user_id=user_id).all()
    
    reflection_entries = [j for j in journal_entries if j.journal_type == 'reflection']
    forethought_entries = [j for j in journal_entries if j.journal_type == 'forethought']
    
    reflection_depth_score = sum(j.rating or 0 for j in reflection_entries) / len(reflection_entries) if reflection_entries else 0
    goal_specificity_score = sum(j.rating or 0 for j in forethought_entries) / len(forethought_entries) if forethought_entries else 0
    
    # Calculate engagement
    quiz_engagement = min(len(quiz_attempts) * 5, 25)
    journal_engagement = min(len(journal_entries) * 2.5, 25)
    time_engagement = 15  # Placeholder
    content_coverage = 15  # Placeholder
    
    overall_engagement = quiz_engagement + journal_engagement + time_engagement + content_coverage
    
    # Determine engagement letter grade
    letter_grade = "F"
    if overall_engagement >= 90:
        letter_grade = "A"
    elif overall_engagement >= 80:
        letter_grade = "B"
    elif overall_engagement >= 70:
        letter_grade = "C"
    elif overall_engagement >= 60:
        letter_grade = "D"
    
    # Predicted grade
    predicted_percentage = (overall_quiz_percentage * 0.7) + (overall_engagement * 0.3)
    predicted_letter_grade = "F"
    if predicted_percentage >= 90:
        predicted_letter_grade = "A"
    elif predicted_percentage >= 80:
        predicted_letter_grade = "B"
    elif predicted_percentage >= 70:
        predicted_letter_grade = "C"
    elif predicted_percentage >= 60:
        predicted_letter_grade = "D"
    
    analytics_data = {
        'engagement': {
            'total_quizzes': len(quiz_attempts),
            'journal_entries': len(journal_entries),
            'reflection_depth_score': reflection_depth_score,
            'goal_specificity_score': goal_specificity_score,
            'overall_engagement': overall_engagement,
            'letter_grade': letter_grade,
            'components': {
                'quiz_engagement': quiz_engagement,
                'journal_engagement': journal_engagement,
                'time_engagement': time_engagement,
                'content_coverage': content_coverage
            }
        },
        'quiz': {
            'total_questions': total_possible,
            'correct_answers': total_points,
            'percentage': overall_quiz_percentage,
            'letter_grade': quiz_letter_grade
        },
        'predicted': {
            'percentage': predicted_percentage,
            'letter_grade': predicted_letter_grade
        },
        'recent_quizzes': [q.to_dict() for q in quiz_attempts[:10]]
    }
    
    return render_template('analytics.html', analytics=analytics_data)
