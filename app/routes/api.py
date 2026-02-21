from flask import Blueprint, request, jsonify, session
from app.routes.auth import login_required
from app.services.course_service import CourseService
from app.services.bedrock_service import BedrockService
from app.models.database import db, JournalEntry, QuizAttempt, ChatHistory
from datetime import datetime, timedelta
import os
import logging
import re
import json

api_bp = Blueprint('api', __name__)
logger = logging.getLogger(__name__)

# Initialize Bedrock service
bedrock = BedrockService(
    region_name=os.environ.get('AWS_REGION', 'us-east-1'),
    model_id=os.environ.get('BEDROCK_MODEL_ID', 'anthropic.claude-3-sonnet-20240229-v1:0')
)

@api_bp.route('/register_course', methods=['POST'])
@login_required
def register_course():
    """Register for a course"""
    user_id = session['user_id']
    course_id = request.json.get('course_id')
    
    if not course_id:
        return jsonify({'success': False, 'message': 'Course ID is required'})
    
    success, message = CourseService.enroll_user(user_id, course_id)
    return jsonify({'success': success, 'message': message})

@api_bp.route('/unregister_course', methods=['POST'])
@login_required
def unregister_course():
    """Unregister from a course"""
    user_id = session['user_id']
    course_id = request.json.get('course_id')
    
    if not course_id:
        return jsonify({'success': False, 'message': 'Course ID is required'})
    
    success, message = CourseService.unenroll_user(user_id, course_id)
    return jsonify({'success': success, 'message': message})

@api_bp.route('/journal/create', methods=['POST'])
@login_required
def create_journal():
    """Create a journal entry"""
    user_id = session['user_id']
    course_id = request.json.get('course_id')
    journal_type = request.json.get('journal_type')
    entry_text = request.json.get('entry_text')
    
    if not all([course_id, journal_type, entry_text]):
        return jsonify({'success': False, 'message': 'Missing required fields'})
    
    if journal_type not in ['forethought', 'performance', 'reflection']:
        return jsonify({'success': False, 'message': 'Invalid journal type'})
    
    try:
        # Rate entry using AI
        rating_criteria = {
            "forethought": "Goal Specificity (GSS) on scale 1-10",
            "performance": "Action-Oriented Clarity on scale 1-10",
            "reflection": "Reflection Depth (RDS) on scale 1-10"
        }
        
        prompt = f"""Rate this {journal_type} journal entry for a student:
Rating Criteria: {rating_criteria[journal_type]}
Provide ONLY the numeric rating followed by one improvement suggestion.

Format: "Rating: X\\nSuggestion: ..."

Entry: "{entry_text}"
"""
        
        response = bedrock.invoke_model(prompt)
        
        # Parse rating and suggestion
        import re
        match = re.search(r"Rating:\s*(\d+)", response)
        rating = int(match.group(1)) if match else 5
        suggestion = response.split("Suggestion:")[-1].strip() if "Suggestion:" in response else ""
        
        # Create journal entry
        entry = JournalEntry(
            user_id=user_id,
            course_id=course_id,
            journal_type=journal_type,
            text=entry_text,
            rating=rating,
            suggestion=suggestion
        )
        
        db.session.add(entry)
        db.session.commit()
        
        return jsonify({'success': True, 'entry': entry.to_dict()})
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"Error creating journal entry: {str(e)}")
        return jsonify({'success': False, 'message': 'Error creating journal entry'})

@api_bp.route('/quiz/generate', methods=['POST'])
@login_required
def generate_quiz():
    """Generate a quiz using AI"""
    user_id = session['user_id']
    course_id = request.json.get('course_id')
    topic = request.json.get('topic')
    num_questions = request.json.get('num_questions', 5)
    
    if not course_id:
        return jsonify({'success': False, 'message': 'Course ID is required'})
    
    course = CourseService.get_by_course_id(course_id)
    if not course:
        return jsonify({'success': False, 'message': 'Course not found'})
    
    try:
        prompt = f"""Generate {num_questions} multiple-choice questions (MCQs) on the topic: "{topic or course.description}" from the course "{course.title}".

Each question must be in JSON format:
[
{{
    "question": "...",
    "options": ["A", "B", "C", "D"],
    "answer": 0  # correct option index (0 to 3)
}},
...
]

Only return valid JSON — no markdown, no explanations, no intro/outro text."""
        
        response = bedrock.invoke_model(prompt)
        
        # Parse JSON from response
        json_match = re.search(r'```json\s*(.*?)```', response, re.DOTALL)
        if json_match:
            raw = json_match.group(1).strip()
        else:
            raw = re.search(r'\[\s*\{.*\}\s*\]', response, re.DOTALL)
            if raw:
                raw = raw.group(0)
            else:
                raise ValueError("Could not find JSON array in response")
        
        questions = json.loads(raw)
        
        # Create quiz attempt
        quiz_attempt = QuizAttempt(
            user_id=user_id,
            course_id=course_id,
            topic=topic or "General",
            total=len(questions)
        )
        quiz_attempt.set_questions(questions)
        
        db.session.add(quiz_attempt)
        db.session.commit()
        
        quiz_data = {
            'id': quiz_attempt.created_at.strftime("%Y-%m-%d %H:%M"),
            'timestamp': quiz_attempt.created_at.strftime("%Y-%m-%d %H:%M"),
            'course_id': course_id,
            'course_name': course.title,
            'questions': questions,
            'topic': topic or "General"
        }
        
        return jsonify({'success': True, 'quiz': quiz_data})
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"Error generating quiz: {str(e)}")
        logger.exception("Full traceback:")  # Log full traceback
        return jsonify({'success': False, 'message': f'Failed to generate quiz: {str(e)}'})

@api_bp.route('/learning/mark_topic', methods=['POST'])
@login_required
def mark_topic_completed():
    """Mark a topic as completed (can only be done once per topic)"""
    user_id = session['user_id']
    course_id = request.json.get('course_id')
    topic_id = request.json.get('topic_id')
    
    if not all([course_id, topic_id]):
        return jsonify({'success': False, 'message': 'Missing required fields'})
    
    try:
        from app.models.database import Enrollment, LearningProgress
        course = CourseService.get_by_course_id(course_id)
        if not course:
            return jsonify({'success': False, 'message': 'Course not found'})
            
        enrollment = Enrollment.query.filter_by(
            user_id=user_id,
            course_id=course.id
        ).first()
        
        if not enrollment:
            return jsonify({'success': False, 'message': 'Not enrolled in course'})
        
        # Check if topic already completed
        existing_completion = LearningProgress.query.filter_by(
            enrollment_id=enrollment.id,
            topic_id=topic_id,
            completed=True
        ).filter(LearningProgress.page_id.is_(None)).first()
        
        if existing_completion:
            return jsonify({'success': False, 'message': 'Topic already completed'})
        
        # Mark topic as completed
        topic_progress = LearningProgress(
            enrollment_id=enrollment.id,
            topic_id=topic_id,
            page_id=None,
            completed=True,
            completed_at=datetime.utcnow()
        )
        db.session.add(topic_progress)
        
        # Mark all pages in this topic as completed
        course_content = course.get_content()
        topic_data = next((t for t in course_content.get('topics', []) if t['id'] == topic_id), None)
        if topic_data:
            for i, page in enumerate(topic_data.get('pages', [])):
                page_id = f"{topic_id}-page{i}"
                page_progress = LearningProgress.query.filter_by(
                    enrollment_id=enrollment.id,
                    topic_id=topic_id,
                    page_id=page_id
                ).first()
                
                if page_progress:
                    page_progress.completed = True
                    page_progress.completed_at = datetime.utcnow()
                else:
                    new_page_progress = LearningProgress(
                        enrollment_id=enrollment.id,
                        topic_id=topic_id,
                        page_id=page_id,
                        completed=True,
                        completed_at=datetime.utcnow()
                    )
                    db.session.add(new_page_progress)
        
        # Update overall progress based on completed topics
        course_content = course.get_content()
        total_topics = len(course_content.get('topics', []))
        if total_topics > 0:
            completed_topics_count = LearningProgress.query.filter_by(
                enrollment_id=enrollment.id,
                completed=True
            ).filter(LearningProgress.topic_id.isnot(None)).filter(LearningProgress.page_id.is_(None)).count()
            
            enrollment.progress = (completed_topics_count / total_topics * 100)
        else:
            enrollment.progress = 0
        
        db.session.commit()
        
        return jsonify({
            'success': True,
            'progress': enrollment.progress,
            'message': 'Topic marked as completed'
        })
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"Error marking topic as completed: {str(e)}")
        return jsonify({'success': False, 'message': 'Error updating progress'})

@api_bp.route('/learning/mark_page', methods=['POST'])
@login_required
def mark_page_viewed():
    """Mark a page as viewed (after 5+ seconds)"""
    user_id = session['user_id']
    course_id = request.json.get('course_id')
    topic_id = request.json.get('topic_id')
    page_id = request.json.get('page_id')
    duration_seconds = request.json.get('duration_seconds', 0)
    
    if not all([course_id, topic_id, page_id]) or duration_seconds < 5:
        return jsonify({'success': False, 'message': 'Page must be viewed for at least 5 seconds'})
    
    try:
        from app.models.database import Enrollment, LearningProgress
        course = CourseService.get_by_course_id(course_id)
        if not course:
            return jsonify({'success': False, 'message': 'Course not found'})
            
        enrollment = Enrollment.query.filter_by(
            user_id=user_id,
            course_id=course.id
        ).first()
        
        if not enrollment:
            return jsonify({'success': False, 'message': 'Not enrolled in course'})
        
        # Check if page already viewed
        progress = LearningProgress.query.filter_by(
            enrollment_id=enrollment.id,
            topic_id=topic_id,
            page_id=page_id
        ).first()
        
        if not progress:
            progress = LearningProgress(
                enrollment_id=enrollment.id,
                topic_id=topic_id,
                page_id=page_id,
                time_spent=duration_seconds,
                completed=False
            )
            db.session.add(progress)
        else:
            progress.time_spent += duration_seconds
        
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': 'Page view recorded'
        })
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"Error marking page as viewed: {str(e)}")
        return jsonify({'success': False, 'message': 'Error recording page view'})

@api_bp.route('/learning/get_progress', methods=['GET'])
@login_required
def get_learning_progress():
    """Get learning progress for a course"""
    user_id = session['user_id']
    course_id = request.args.get('course_id')
    
    if not course_id:
        return jsonify({'success': False, 'message': 'Course ID required'})
    
    try:
        from app.models.database import Enrollment, LearningProgress
        course = CourseService.get_by_course_id(course_id)
        if not course:
            return jsonify({'success': False, 'message': 'Course not found'})
            
        enrollment = Enrollment.query.filter_by(
            user_id=user_id,
            course_id=course.id
        ).first()
        
        if not enrollment:
            return jsonify({'success': False, 'message': 'Not enrolled in course'})
        
        # Get completed topics (only topic-level, not page-level)
        completed_topics = LearningProgress.query.filter_by(
            enrollment_id=enrollment.id,
            completed=True
        ).filter(LearningProgress.topic_id.isnot(None)).filter(LearningProgress.page_id.is_(None)).all()
        
        completed_topic_ids = [p.topic_id for p in completed_topics if p.topic_id]
        
        return jsonify({
            'success': True,
            'progress': enrollment.progress,
            'completed_topics': completed_topic_ids
        })
        
    except Exception as e:
        logger.error(f"Error getting learning progress: {str(e)}")
        return jsonify({'success': False, 'message': 'Error getting progress'})
@api_bp.route('/chat/send', methods=['POST'])
@login_required
def chat_send():
    """Send a chat message"""
    user_id = session['user_id']
    course_id = request.json.get('course_id')
    chat_type = request.json.get('chat_type')
    message = request.json.get('message')
    
    if not all([course_id, chat_type, message]):
        return jsonify({'success': False, 'message': 'Missing required fields'})
    
    if chat_type not in ['academic', 'srl']:
        return jsonify({'success': False, 'message': 'Invalid chat type'})
    
    try:
        course = CourseService.get_by_course_id(course_id)
        if not course:
            return jsonify({'success': False, 'message': 'Course not found'})
        
        # Get recent chat history
        recent_chats = ChatHistory.query.filter_by(
            user_id=user_id,
            course_id=course_id,
            chat_type=chat_type
        ).order_by(ChatHistory.created_at.desc()).limit(6).all()
        
        history = []
        for chat in reversed(recent_chats):
            history.append({"role": "user", "content": chat.user_message})
            history.append({"role": "assistant", "content": chat.bot_response})
        
        # Generate system prompt based on chat type
        if chat_type == 'academic':
            system_prompt = f"""You are a university tutor for {course.title}. Help students by:
1. Providing step-by-step explanations
2. Relating concepts to course materials
3. Asking guiding questions
4. Maintaining academic accuracy

Course: {course.description}"""
        else:  # srl
            journal_entries = JournalEntry.query.filter_by(
                user_id=user_id,
                course_id=course_id
            ).order_by(JournalEntry.created_at.desc()).limit(5).all()
            
            recent_goal = journal_entries[0].text if journal_entries and journal_entries[0].journal_type == 'forethought' else "No recent goals"
            
            system_prompt = f"""You are a Self-Regulated Learning (SRL) coach based on Zimmerman's model.
Your role is to help the student reflect on their learning habits, improve study strategies, and stay motivated.

Context:
- Course: {course.title}
- Recent Goal: "{recent_goal}"

Guidelines:
1. Ask probing questions to encourage self-reflection
2. Connect to learning goals
3. Suggest evidence-based techniques
4. Maintain supportive, conversational tone"""
        
        # Get AI response
        response = bedrock.invoke_model(
            user_message=message,
            system_prompt=system_prompt,
            history=history
        )
        
        # Save to database
        chat_record = ChatHistory(
            user_id=user_id,
            course_id=course_id,
            chat_type=chat_type,
            user_message=message,
            bot_response=response
        )
        db.session.add(chat_record)
        db.session.commit()
        
        # Get updated history
        all_chats = ChatHistory.query.filter_by(
            user_id=user_id,
            course_id=course_id,
            chat_type=chat_type
        ).order_by(ChatHistory.created_at.asc()).all()
        
        history_list = [c.to_dict() for c in all_chats]
        
        return jsonify({
            'success': True,
            'response': response,
            'history': history_list
        })
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"Error in chat: {str(e)}")
        return jsonify({'success': False, 'message': 'Error processing chat message'})

@api_bp.route('/quiz/submit', methods=['POST'])
@login_required
def submit_quiz():
    """Submit quiz results"""
    user_id = session['user_id']
    course_id = request.json.get('course_id')
    timestamp = request.json.get('timestamp')
    user_answers = request.json.get('user_answers')
    
    if not all([course_id, timestamp, user_answers]):
        return jsonify({'success': False, 'message': 'Missing required fields'})
    
    try:
        # Find quiz attempt
        # Parse the timestamp and create a time range for database-agnostic querying
        try:
            quiz_time = datetime.strptime(timestamp, "%Y-%m-%d %H:%M")
            # Query within the same minute (handles both SQLite and PostgreSQL)
            quiz_attempt = QuizAttempt.query.filter_by(
                user_id=user_id,
                course_id=course_id
            ).filter(
                QuizAttempt.created_at >= quiz_time,
                QuizAttempt.created_at < quiz_time + timedelta(minutes=1)
            ).first()
        except ValueError:
            return jsonify({'success': False, 'message': 'Invalid timestamp format'})
        
        if not quiz_attempt:
            return jsonify({'success': False, 'message': 'Quiz not found'})
        
        questions = quiz_attempt.get_questions()
        score = 0
        correct_answers = []
        feedback = []
        
        for i, question in enumerate(questions):
            if i < len(user_answers) and user_answers[i] is not None:
                correct_answer_index = question.get('answer', 0)
                user_answer_index = user_answers[i]
                
                if user_answer_index == correct_answer_index + 1:  # User answers are 1-indexed
                    score += 1
                    correct_answers.append(i)
                else:
                    # Generate AI feedback for incorrect answers
                    try:
                        course = CourseService.get_by_course_id(course_id)
                        correct_option = question.get('options', [])[correct_answer_index] if correct_answer_index < len(question.get('options', [])) else "Unknown"
                        user_option = question.get('options', [])[user_answer_index - 1] if user_answer_index <= len(question.get('options', [])) else "Unknown"
                        
                        feedback_prompt = f"""A student answered a quiz question incorrectly. Provide brief, helpful feedback (1-2 sentences).

Question: {question.get('question', '')}
Correct Answer: {correct_option}
Student's Answer: {user_option}
Course: {course.title if course else 'General'}

Provide constructive feedback explaining why the correct answer is right and what concept the student should review."""
                        
                        ai_feedback = bedrock.invoke_model(feedback_prompt)
                        feedback.append(ai_feedback.strip())
                    except Exception as e:
                        logger.error(f"Error generating AI feedback: {str(e)}")
                        correct_option = question.get('options', [])[correct_answer_index] if correct_answer_index < len(question.get('options', [])) else "Unknown"
                        feedback.append(f"The correct answer is: {correct_option}. Review the related concepts to improve your understanding.")
        
        quiz_attempt.score = score
        quiz_attempt.percentage = (score / quiz_attempt.total * 100) if quiz_attempt.total > 0 else 0
        
        db.session.commit()
        
        return jsonify({
            'success': True,
            'score': score,
            'total': quiz_attempt.total,
            'percentage': round(quiz_attempt.percentage),
            'correct_answers': correct_answers,
            'feedback': feedback
        })
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"Error submitting quiz: {str(e)}")
        return jsonify({'success': False, 'message': 'Error submitting quiz'})
