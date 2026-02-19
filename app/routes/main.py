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
    
    # Calculate engagement based on actual activity
    total_quizzes = len(quiz_attempts)
    total_journals = len(journal_entries)
    
    # Get topic/chapter status for pie chart
    topic_stats = {'completed': 0, 'in_progress': 0, 'not_started': 0}
    
    try:
        for enrollment in enrollments:
            course = CourseService.get_by_course_id(enrollment.course.course_id)
            if course:
                course_content = course.get_content()
                topics = course_content.get('topics', [])
                
                for topic in topics:
                    topic_id = topic.get('id')
                    if not topic_id:
                        continue
                    
                    # Check if topic is completed
                    topic_completed = LearningProgress.query.filter_by(
                        enrollment_id=enrollment.id,
                        topic_id=topic_id,
                        completed=True
                    ).filter(LearningProgress.page_id.is_(None)).first()
                    
                    if topic_completed:
                        topic_stats['completed'] += 1
                    else:
                        # Check if any pages in topic have been viewed
                        pages_viewed = LearningProgress.query.filter_by(
                            enrollment_id=enrollment.id,
                            topic_id=topic_id
                        ).filter(LearningProgress.page_id.isnot(None)).first()
                        
                        if pages_viewed:
                            topic_stats['in_progress'] += 1
                        else:
                            topic_stats['not_started'] += 1
    except Exception as e:
        logger.error(f"Error calculating topic stats: {str(e)}")
        topic_stats = {'completed': 0, 'in_progress': 0, 'not_started': 0}
    
    # Get page data for engagement calculation
    total_pages_viewed = 0
    total_time_spent = 0
    
    try:
        for enrollment in enrollments:
            page_progress = LearningProgress.query.filter_by(
                enrollment_id=enrollment.id
            ).filter(LearningProgress.page_id.isnot(None)).all()
            
            total_pages_viewed += len(page_progress)
            total_time_spent += sum(p.time_spent or 0 for p in page_progress)
    except Exception as e:
        logger.error(f"Error calculating page data: {str(e)}")
        total_pages_viewed = 0
        total_time_spent = 0

    # Calculate topic stats for pie chart
    topic_stats = {'completed': 0, 'in_progress': 0, 'not_started': 0}
    
    enrollments = CourseService.get_user_enrollments(user_id)
    
    for enrollment in enrollments:
        course = enrollment.course
        course_content = course.get_content()
        topics = course_content.get('topics', [])
        
        for topic in topics:
            topic_id = topic.get('id')
            if not topic_id:
                continue
                
            # Check if topic completed
            topic_complete = LearningProgress.query.filter_by(
                enrollment_id=enrollment.id,
                topic_id=topic_id,
                completed=True
            ).filter(LearningProgress.page_id.is_(None)).first()
            
            if topic_complete:
                topic_stats['completed'] += 1
            else:
                # Check if any pages viewed
                page_viewed = LearningProgress.query.filter_by(
                    enrollment_id=enrollment.id,
                    topic_id=topic_id
                ).filter(LearningProgress.page_id.isnot(None)).first()
                
                if page_viewed:
                    topic_stats['in_progress'] += 1
                else:
                    topic_stats['not_started'] += 1
    
    # Determine engagement letter grade (only if there's activity)
    letter_grade = "F"
    if overall_engagement > 0:
        if overall_engagement >= 90:
            letter_grade = "A"
        elif overall_engagement >= 80:
            letter_grade = "B"
        elif overall_engagement >= 70:
            letter_grade = "C"
        elif overall_engagement >= 60:
            letter_grade = "D"
    
    # Predicted grade (only if there's actual activity)
    if overall_engagement > 0 or overall_quiz_percentage > 0:
        predicted_percentage = (overall_quiz_percentage * 0.7) + (overall_engagement * 0.3)
    else:
        predicted_percentage = 0
        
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
            'total_quizzes': total_quizzes,
            'journal_entries': total_journals,
            'pages_viewed': 0,
            'total_time_spent': 0,
            'topic_stats': topic_stats,
            'reflection_depth_score': reflection_depth_score,
            'goal_specificity_score': goal_specificity_score,
            'overall_engagement': quiz_engagement + journal_engagement,
            'letter_grade': letter_grade,
            'components': {
                'quiz_engagement': quiz_engagement,
                'journal_engagement': journal_engagement,
                'page_engagement': 0,
                'time_engagement': 0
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
