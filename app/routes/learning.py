from flask import Blueprint, render_template, session, flash, redirect, url_for, request
from app.routes.auth import login_required
from app.services.course_service import CourseService
from app.services.bedrock_service import BedrockService
from app.models.database import db, JournalEntry, QuizAttempt, ChatHistory
from datetime import datetime, timedelta
import os

learning_bp = Blueprint('learning', __name__)

# Initialize Bedrock service
bedrock = BedrockService(
    region_name=os.environ.get('AWS_REGION', 'us-east-1'),
    model_id=os.environ.get('BEDROCK_MODEL_ID', 'anthropic.claude-3-sonnet-20240229-v1:0')
)

@learning_bp.route('/course/<course_id>/learn')
@learning_bp.route('/course/<course_id>/learn/<topic_id>')
@login_required
def learn(course_id, topic_id=None):
    """Learning page"""
    course = CourseService.get_by_course_id(course_id)
    
    if not course:
        flash('Course not found', 'danger')
        return redirect(url_for('courses.courses'))
    
    course_content = course.get_content()
    course_content['id'] = course_id
    
    # If topic_id not provided, use first topic
    if not topic_id and course_content.get('topics'):
        topic_id = course_content['topics'][0]['id']
    
    # Get current topic
    current_topic = None
    if topic_id:
        for topic in course_content.get('topics', []):
            if topic['id'] == topic_id:
                current_topic = topic
                break
    
    return render_template('learn.html',
                          course=course_content,
                          current_topic=current_topic,
                          topic_id=topic_id,
                          course_id=course_id,
                          progress={})

@learning_bp.route('/course/<course_id>/journal')
@login_required
def journal(course_id):
    """Journal page"""
    user_id = session['user_id']
    course = CourseService.get_by_course_id(course_id)
    
    if not course:
        flash('Course not found', 'danger')
        return redirect(url_for('courses.courses'))
    
    # Get journal entries (sorted by latest first)
    forethought_entries = JournalEntry.query.filter_by(
        user_id=user_id,
        course_id=course_id,
        journal_type='forethought'
    ).order_by(JournalEntry.created_at.desc()).all()
    
    performance_entries = JournalEntry.query.filter_by(
        user_id=user_id,
        course_id=course_id,
        journal_type='performance'
    ).order_by(JournalEntry.created_at.desc()).all()
    
    reflection_entries = JournalEntry.query.filter_by(
        user_id=user_id,
        course_id=course_id,
        journal_type='reflection'
    ).order_by(JournalEntry.created_at.desc()).all()
    
    course_data = {
        'name': course.title,
        'syllabus': course.description,
        'professor': course.instructor
    }
    
    return render_template('journal.html',
                          course=course_data,
                          course_id=course_id,
                          forethought_entries=[e.to_dict() for e in forethought_entries],
                          performance_entries=[e.to_dict() for e in performance_entries],
                          reflection_entries=[e.to_dict() for e in reflection_entries])

@learning_bp.route('/course/<course_id>/quiz')
@login_required
def quiz(course_id):
    """Quiz page"""
    user_id = session['user_id']
    course = CourseService.get_by_course_id(course_id)
    
    if not course:
        flash('Course not found', 'danger')
        return redirect(url_for('courses.courses'))
    
    course_content = course.get_content()
    topics = [topic.get('title', '') for topic in course_content.get('topics', [])]
    
    # Check if quiz_id provided
    quiz_id = request.args.get('quiz_id')
    quiz_started = False
    quiz_data = None
    
    if quiz_id:
        quiz_attempt = None

        # Preferred lookup: stable primary key identifier
        try:
            quiz_attempt = QuizAttempt.query.filter_by(
                id=int(quiz_id),
                user_id=user_id,
                course_id=course_id
            ).first()
        except (TypeError, ValueError):
            quiz_attempt = None

        # Backward-compatible lookup for older timestamp-style identifiers
        if not quiz_attempt:
            try:
                quiz_time = datetime.strptime(quiz_id, "%Y-%m-%d %H:%M")
                quiz_attempt = QuizAttempt.query.filter_by(
                    user_id=user_id,
                    course_id=course_id
                ).filter(
                    QuizAttempt.created_at >= quiz_time,
                    QuizAttempt.created_at < quiz_time + timedelta(minutes=1)
                ).first()
            except ValueError:
                quiz_attempt = None
        
        if quiz_attempt:
            quiz_started = True
            questions = quiz_attempt.get_questions()
            
            quiz_data = {
                'id': quiz_attempt.id,
                'time_limit': 15,
                'points': 100,
                'questions': [
                    {
                        'text': q.get('question', ''),
                        'options': q.get('options', []),
                        'type': 'multiple_choice'
                    } for q in questions
                ]
            }
    
    course_data = {
        'name': course.title,
        'syllabus': course.description,
        'professor': course.instructor,
        'quizzes': []  # AI-generated quizzes, not pre-defined
    }
    
    return render_template('quiz.html',
                          course=course_data,
                          course_id=course_id,
                          topics=topics,
                          quiz_started=quiz_started,
                          quiz=quiz_data)

@learning_bp.route('/chat/<chat_type>/<course_id>')
@login_required
def chat(chat_type, course_id):
    """Chat page"""
    user_id = session['user_id']
    course = CourseService.get_by_course_id(course_id)
    
    if not course:
        flash('Course not found', 'danger')
        return redirect(url_for('courses.courses'))
    
    if chat_type not in ['academic', 'srl']:
        flash('Invalid chat type', 'danger')
        return redirect(url_for('courses.course_detail', course_id=course_id))
    
    # Get chat history
    chat_history = ChatHistory.query.filter_by(
        user_id=user_id,
        course_id=course_id,
        chat_type=chat_type
    ).order_by(ChatHistory.created_at.asc()).limit(20).all()
    
    history = [h.to_dict() for h in chat_history]
    
    course_data = {
        'id': course_id,
        'name': course.title,
        'syllabus': course.description,
        'professor': course.instructor
    }
    
    return render_template('chat.html',
                          course=course_data,
                          chat_type=chat_type,
                          history=history)

@learning_bp.route('/swot/<course_id>')
@login_required
def swot(course_id):
    """SWOT analysis page"""
    user_id = session['user_id']
    course = CourseService.get_by_course_id(course_id)
    
    if not course:
        flash('Course not found', 'danger')
        return redirect(url_for('courses.courses'))
    
    # Get user data for SWOT analysis
    quiz_attempts = QuizAttempt.query.filter_by(user_id=user_id, course_id=course_id).all()
    journal_entries = JournalEntry.query.filter_by(user_id=user_id, course_id=course_id).all()
    
    # Calculate metrics
    avg_score = sum(q.percentage for q in quiz_attempts) / len(quiz_attempts) if quiz_attempts else 0
    recent_scores = quiz_attempts[-3:] if len(quiz_attempts) >= 3 else quiz_attempts
    recent_avg = sum(q.percentage for q in recent_scores) / len(recent_scores) if recent_scores else 0
    trend = "improving" if recent_avg > avg_score else "declining" if recent_avg < avg_score else "stable"
    
    forethought_entries = [j for j in journal_entries if j.journal_type == 'forethought']
    reflection_entries = [j for j in journal_entries if j.journal_type == 'reflection']
    
    # Generate SWOT using AI
    prompt = f"""Generate a concise SWOT (Strengths, Weaknesses, Opportunities, Threats) analysis for a student in the course "{course.title}".

Context:
- Course: {course.title} ({course.description})
- Average Quiz Score: {avg_score:.1f}%
- Score Trend: {trend}
- Journal Entries: {len(forethought_entries)} planning, {len(reflection_entries)} reflection entries

Format your response with clear sections for Strengths, Weaknesses, Opportunities, and Threats.
Keep it concise and actionable, focusing on learning strategies."""
    
    swot_analysis = bedrock.invoke_model(prompt)
    
    # Parse SWOT analysis
    formatted_swot = {}
    sections = ["Strengths", "Weaknesses", "Opportunities", "Threats"]
    
    for section in sections:
        formatted_swot[section.lower()] = []
    
    current_section = None
    for line in swot_analysis.split('\n'):
        line = line.strip()
        if not line:
            continue
        
        # Check if section header
        for section in sections:
            if section in line or section.upper() in line:
                current_section = section.lower()
                break
        else:
            # Add content to current section
            if current_section and (line.startswith('- ') or line.startswith('• ') or line[0].isdigit()):
                item_text = line.lstrip('- •0123456789. ')
                if item_text:
                    formatted_swot[current_section].append({
                        "title": item_text,
                        "description": ""
                    })
    
    course_data = {
        'id': course_id,
        'name': course.title,
        'syllabus': course.description,
        'professor': course.instructor
    }
    
    return render_template('swot.html',
                          course=course_data,
                          swot=formatted_swot)
