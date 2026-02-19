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
        
        # Get user data - same queries as dashboard that work
        quiz_attempts = QuizAttempt.query.filter_by(user_id=user_id).all()
        journal_entries = JournalEntry.query.filter_by(user_id=user_id).all()
        enrollments = CourseService.get_user_enrollments(user_id)
        
        # Get learning progress properly
        all_progress = []
        for enrollment in enrollments:
            progress_records = LearningProgress.query.filter_by(enrollment_id=enrollment.id).all()
            all_progress.extend(progress_records)
        
        # Basic counts
        total_quizzes = len(quiz_attempts)
        total_journals = len(journal_entries)
        total_pages = len(all_progress)
        
        # Calculate quiz stats
        avg_quiz_score = sum(q.percentage for q in quiz_attempts) / len(quiz_attempts) if quiz_attempts else 0
        highest_quiz_score = max((q.percentage for q in quiz_attempts), default=0)
        total_correct_answers = sum(q.score for q in quiz_attempts)
        
        # Get topic completion stats
        completed_topics = sum(1 for lp in all_progress if lp.completed)
        total_topics_tracked = len(all_progress)
        in_progress_topics = total_topics_tracked - completed_topics
        
        # Calculate engagement
        overall_engagement = (completed_topics / total_topics_tracked * 100) if total_topics_tracked > 0 else 0
        
        # Get recent quiz data for charts
        recent_quizzes = sorted(quiz_attempts, key=lambda x: x.created_at, reverse=True)[:10]
        
        # Get journal ratings with proper filtering
        goal_scores = [j.rating for j in journal_entries if j.journal_type == 'forethought' and j.rating is not None]
        reflection_scores = [j.rating for j in journal_entries if j.journal_type == 'reflection' and j.rating is not None]
        
        avg_goal_score = sum(goal_scores) / len(goal_scores) if goal_scores else 0
        avg_reflection_score = sum(reflection_scores) / len(reflection_scores) if reflection_scores else 0
        
        # Calculate total time spent
        total_time_spent = sum(lp.time_spent or 0 for lp in all_progress)
        
        # Get courses data
        courses_data = []
        for enrollment in enrollments:
            course = enrollment.course
            courses_data.append({
                'name': course.title,
                'progress': enrollment.progress,
                'modules_completed': completed_topics,
                'total_modules': total_topics_tracked
            })
        
        return render_template('analytics.html', analytics={
            'engagement': {
                'total_quizzes': total_quizzes,
                'journal_entries': total_journals,
                'pages_viewed': total_pages,
                'total_time_spent': total_time_spent,
                'topic_stats': {
                    'completed': completed_topics,
                    'in_progress': in_progress_topics,
                    'not_started': max(0, 20 - total_topics_tracked)
                },
                'overall_engagement': overall_engagement,
                'goal_specificity_score': avg_goal_score,
                'reflection_depth_score': avg_reflection_score
            },
            'quiz': {
                'percentage': avg_quiz_score,
                'correct_answers': total_correct_answers
            },
            'quiz_avg_score': avg_quiz_score,
            'quizzes_taken': total_quizzes,
            'quiz_highest_score': highest_quiz_score,
            'recent_quizzes': [{
                'timestamp': q.created_at.strftime('%m/%d'),
                'percentage': q.percentage
            } for q in recent_quizzes],
            'courses': courses_data,
            'predicted': {
                'letter_grade': 'A' if avg_quiz_score >= 90 else 'B' if avg_quiz_score >= 80 else 'C' if avg_quiz_score >= 70 else 'D' if avg_quiz_score >= 60 else 'F',
                'percentage': avg_quiz_score
            }
        })
    except Exception as e:
        logger.error(f"Analytics error: {str(e)}")
        import traceback
        logger.error(traceback.format_exc())
        return render_template('analytics.html', analytics={
            'engagement': {
                'total_quizzes': 0,
                'journal_entries': 0,
                'pages_viewed': 0,
                'total_time_spent': 0,
                'topic_stats': {'completed': 0, 'in_progress': 0, 'not_started': 20},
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
