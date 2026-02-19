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
        
        quiz_attempts = QuizAttempt.query.filter_by(user_id=user_id).all()
        journal_entries = JournalEntry.query.filter_by(user_id=user_id).all()
        enrollments = CourseService.get_user_enrollments(user_id)
        
        # Basic counts
        total_quizzes = len(quiz_attempts)
        performance_journals = len([j for j in journal_entries if j.journal_type == 'performance'])
        reflection_journals = len([j for j in journal_entries if j.journal_type == 'reflection'])
        
        # Calculate LIFETIME pages viewed and total time for engagement score
        lifetime_pages_viewed = 0
        lifetime_total_time_seconds = 0
        
        # Get all page progress records for this user across ALL courses
        for enrollment in enrollments:
            all_page_progress = LearningProgress.query.filter_by(
                enrollment_id=enrollment.id
            ).filter(LearningProgress.page_id.isnot(None)).all()
            
            lifetime_pages_viewed += len(all_page_progress)
            lifetime_total_time_seconds += sum(p.time_spent or 0 for p in all_page_progress)
        
        # Calculate page-based analytics for PIE CHART (incomplete courses only)
        total_pages_incomplete = 0
        pages_viewed_incomplete = 0
        pages_completed = 0
        completed_topics_count = 0
        
        for enrollment in enrollments:
            if enrollment.progress >= 100:  # Skip completed courses for pie chart
                continue
                
            course = enrollment.course
            course_content = course.get_content()
            
            # Validate course content
            if not course_content or 'topics' not in course_content:
                continue
                
            # Count total pages in this incomplete course
            for topic in course_content.get('topics', []):
                if not topic or 'pages' not in topic:
                    continue
                    
                topic_pages = len(topic.get('pages', []))
                total_pages_incomplete += topic_pages
                
                # Check if topic is completed
                topic_completed = LearningProgress.query.filter_by(
                    enrollment_id=enrollment.id,
                    topic_id=topic['id'],
                    page_id=None,
                    completed=True
                ).first()
                
                if topic_completed:
                    completed_topics_count += 1
                    pages_completed += topic_pages
                else:
                    # Count individual page progress for incomplete topics only
                    for i in range(topic_pages):
                        page_id = f"{topic['id']}-page{i}"
                        page_progress = LearningProgress.query.filter_by(
                            enrollment_id=enrollment.id,
                            topic_id=topic['id'],
                            page_id=page_id
                        ).first()
                        
                        if page_progress:
                            pages_viewed_incomplete += 1
        
        # Fix negative values for pie chart
        pages_in_progress = max(0, pages_viewed_incomplete)
        pages_not_started = max(0, total_pages_incomplete - pages_viewed_incomplete - pages_completed)
        
        # Calculate normalized engagement score using LIFETIME data
        engagement_score = 0
        if lifetime_total_time_seconds > 0 and lifetime_pages_viewed > 0:
            # Normalize: pages per minute * 50
            engagement_score += min((lifetime_pages_viewed / (lifetime_total_time_seconds / 60)) * 50, 50)
        if performance_journals > 0:
            engagement_score += min((total_quizzes / performance_journals) * 25, 25)
        if reflection_journals > 0:
            engagement_score += min((completed_topics_count / reflection_journals) * 25, 25)
        
        # Quiz stats
        avg_quiz_score = sum(q.percentage for q in quiz_attempts) / len(quiz_attempts) if quiz_attempts else 0
        highest_quiz_score = max((q.percentage for q in quiz_attempts), default=0)
        
        # Predicted grade - only if 2+ quiz attempts
        predicted_grade = {'letter_grade': 'No Data', 'percentage': 0}
        if len(quiz_attempts) >= 2:
            predicted_grade = {
                'letter_grade': 'A' if avg_quiz_score >= 90 else 'B' if avg_quiz_score >= 80 else 'C' if avg_quiz_score >= 70 else 'D' if avg_quiz_score >= 60 else 'F',
                'percentage': avg_quiz_score
            }
        
        # Journal ratings
        goal_scores = [j.rating for j in journal_entries if j.journal_type == 'forethought' and j.rating is not None]
        performance_scores = [j.rating for j in journal_entries if j.journal_type == 'performance' and j.rating is not None]
        reflection_scores = [j.rating for j in journal_entries if j.journal_type == 'reflection' and j.rating is not None]
        
        return render_template('analytics.html', analytics={
            'engagement': {
                'total_quizzes': total_quizzes,
                'journal_entries': len(journal_entries),
                'pages_viewed': lifetime_pages_viewed,
                'total_time_spent': lifetime_total_time_seconds // 3600,
                'topic_stats': {
                    'completed': pages_completed,
                    'in_progress': pages_in_progress,
                    'not_started': pages_not_started
                },
                'overall_engagement': min(engagement_score, 100),
                'goal_specificity_score': sum(goal_scores) / len(goal_scores) if goal_scores else 0,
                'performance_score': sum(performance_scores) / len(performance_scores) if performance_scores else 0,
                'reflection_depth_score': sum(reflection_scores) / len(reflection_scores) if reflection_scores else 0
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
            } for q in sorted(quiz_attempts, key=lambda x: x.created_at, reverse=True)[:10]],
            'courses': [{
                'name': e.course.title,
                'progress': e.progress,
                'modules_completed': completed_topics_count,
                'total_modules': sum(len(e.course.get_content().get('topics', [])) for e in enrollments)
            } for e in enrollments],
            'predicted': predicted_grade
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
                'performance_score': 0,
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