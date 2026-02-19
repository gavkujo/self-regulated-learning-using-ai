from flask import Blueprint, request, jsonify, session
from app.routes.auth import login_required
from app.services.course_service import CourseService
from app.services.bedrock_service import BedrockService
from app.models.database import db, JournalEntry, QuizAttempt, ChatHistory
from datetime import datetime
import os
import logging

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
        
        # Parse JSON
        import re
        import json
        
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
        return jsonify({'success': False, 'message': 'Failed to generate quiz'})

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
        quiz_attempt = QuizAttempt.query.filter_by(
            user_id=user_id,
            course_id=course_id
        ).filter(
            db.func.strftime("%Y-%m-%d %H:%M", QuizAttempt.created_at) == timestamp
        ).first()
        
        if not quiz_attempt:
            return jsonify({'success': False, 'message': 'Quiz not found'})
        
        questions = quiz_attempt.get_questions()
        score = 0
        
        for i, question in enumerate(questions):
            if i < len(user_answers):
                if user_answers[i] == question.get('answer') + 1:
                    score += 1
        
        quiz_attempt.score = score
        quiz_attempt.percentage = (score / quiz_attempt.total * 100) if quiz_attempt.total > 0 else 0
        
        db.session.commit()
        
        return jsonify({
            'success': True,
            'score': score,
            'total': quiz_attempt.total,
            'percentage': round(quiz_attempt.percentage)
        })
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"Error submitting quiz: {str(e)}")
        return jsonify({'success': False, 'message': 'Error submitting quiz'})
