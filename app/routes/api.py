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

MAIN_QUIZ_DEFAULT_QUESTIONS = 10
TOPIC_QUIZ_QUESTION_COUNT = 5

# Initialize Bedrock service
bedrock = BedrockService(
    region_name=os.environ.get('AWS_REGION', 'us-east-1'),
    model_id=os.environ.get('BEDROCK_MODEL_ID', 'anthropic.claude-3-sonnet-20240229-v1:0')
)


def _normalize_text(value):
    """Normalize markdown-ish content into compact plain text."""
    if not isinstance(value, str):
        return ""

    text = value.strip()
    if not text:
        return ""

    text = re.sub(r'`{1,3}', '', text)
    text = re.sub(r'[#>*_\[\]()]+', ' ', text)
    text = re.sub(r'\s+', ' ', text)
    return text.strip()


def _build_quiz_context(course, topic_id=None, topic_title=None, max_chars=12000):
    """Build a grounded text context from stored course content."""
    content = course.get_content() or {}
    topics = content.get('topics', []) if isinstance(content, dict) else []

    selected_topics = []
    if topic_id:
        selected_topics = [t for t in topics if str(t.get('id', '')) == str(topic_id)]

    if not selected_topics and topic_title:
        needle = topic_title.strip().lower()
        if needle:
            selected_topics = [t for t in topics if needle in str(t.get('title', '')).lower()]

    if not selected_topics and not (topic_id or topic_title):
        selected_topics = topics

    lines = [f"Course: {course.title}"]
    if course.description:
        lines.append(f"Description: {_normalize_text(course.description)}")
    lines.append("Course Material Context:")

    remaining = max_chars

    def append_line(line):
        nonlocal remaining
        if remaining <= 0 or not line:
            return

        payload = f"{line}\n"
        if len(payload) > remaining:
            payload = payload[:remaining].rstrip() + "...\n"
        lines.append(payload.rstrip())
        remaining -= len(payload)

    for topic in selected_topics:
        topic_name = topic.get('title') or topic.get('id') or 'Untitled Topic'
        append_line(f"Topic: {topic_name}")

        for page in topic.get('pages', []):
            page_title = page.get('title') or 'Untitled Page'
            append_line(f"Page: {page_title}")

            for section in page.get('sections', []):
                section_text = _normalize_text(section.get('content', ''))
                if not section_text:
                    continue

                if len(section_text) > 600:
                    section_text = section_text[:600].rstrip() + '...'
                append_line(f"- {section_text}")

    context_text = "\n".join(lines).strip()
    return context_text, selected_topics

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
    topic_id = request.json.get('topic_id')
    quiz_scope = (request.json.get('quiz_scope') or '').strip().lower()
    requested_questions = request.json.get('num_questions')
    
    if not course_id:
        return jsonify({'success': False, 'message': 'Course ID is required'})
    
    course = CourseService.get_by_course_id(course_id)
    if not course:
        return jsonify({'success': False, 'message': 'Course not found'})

    if quiz_scope not in ['course', 'topic']:
        quiz_scope = 'topic' if topic_id else 'course'

    try:
        requested_questions = int(requested_questions) if requested_questions is not None else None
    except (TypeError, ValueError):
        requested_questions = None

    if quiz_scope == 'topic' or topic_id:
        quiz_scope = 'topic'
        num_questions = TOPIC_QUIZ_QUESTION_COUNT
    else:
        num_questions = requested_questions or MAIN_QUIZ_DEFAULT_QUESTIONS
        num_questions = max(5, min(num_questions, 20))

    context_text, selected_topics = _build_quiz_context(
        course,
        topic_id=topic_id,
        topic_title=topic
    )

    if quiz_scope == 'topic' and not selected_topics:
        return jsonify({'success': False, 'message': 'Selected topic not found in this course'})

    selected_topic_title = None
    if selected_topics:
        selected_topic_title = selected_topics[0].get('title') or selected_topics[0].get('id')

    if not context_text:
        context_text = f"Course: {course.title}\nDescription: {course.description or ''}"

    quiz_label = selected_topic_title if quiz_scope == 'topic' and selected_topic_title else (
        topic if topic else 'Entire Course'
    )
    
    try:
        scope_text = selected_topic_title if quiz_scope == 'topic' else 'entire course'
        prompt = f"""You are generating assessment questions strictly from provided course material.

Course: {course.title}
Quiz Scope: {scope_text}
Question Count: {num_questions}

Use ONLY facts from the COURSE CONTEXT below.
Do NOT introduce external facts, assumptions, or unsupported details.
If context is limited, ask comprehension questions about what is explicitly present.

COURSE CONTEXT:
<context>
{context_text}
</context>

Return ONLY a valid JSON array with exactly {num_questions} multiple-choice questions:
[
    {{
        "question": "...",
        "options": ["...", "...", "...", "..."],
        "answer": 0
    }}
]

Rules:
- "answer" must be an integer from 0 to 3.
- "options" must contain exactly 4 choices.
- Do not return markdown fences or additional prose."""
        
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

        normalized_questions = []
        for question in questions:
            if not isinstance(question, dict):
                continue

            question_text = str(question.get('question', '')).strip()
            options = question.get('options', [])
            if not question_text or not isinstance(options, list) or len(options) < 4:
                continue

            clean_options = [str(opt).strip() for opt in options[:4]]
            if any(not opt for opt in clean_options):
                continue

            try:
                answer_index = int(question.get('answer', 0))
            except (TypeError, ValueError):
                answer_index = 0

            if answer_index < 0 or answer_index > 3:
                answer_index = 0

            normalized_questions.append({
                'question': question_text,
                'options': clean_options,
                'answer': answer_index
            })

            if len(normalized_questions) == num_questions:
                break

        if len(normalized_questions) < num_questions:
            raise ValueError('AI response did not contain enough valid questions grounded in course context')
        
        # Create quiz attempt
        quiz_attempt = QuizAttempt(
            user_id=user_id,
            course_id=course_id,
            topic=quiz_label,
            total=len(normalized_questions)
        )
        quiz_attempt.set_questions(normalized_questions)
        
        db.session.add(quiz_attempt)
        db.session.commit()
        
        quiz_data = {
            'id': quiz_attempt.id,
            'timestamp': quiz_attempt.created_at.strftime("%Y-%m-%d %H:%M"),
            'course_id': course_id,
            'course_name': course.title,
            'questions': normalized_questions,
            'topic': quiz_label,
            'scope': quiz_scope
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
                course_id=course_id,
                journal_type='forethought'
            ).order_by(JournalEntry.created_at.desc()).limit(1).all()
            
            recent_goal = journal_entries[0].text if journal_entries else "No recent goals"
            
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

@api_bp.route('/chat/clear', methods=['POST'])
@login_required
def chat_clear():
    """Clear chat history for a user/course/chat_type"""
    user_id = session['user_id']
    course_id = request.json.get('course_id')
    chat_type = request.json.get('chat_type')
    
    if not all([course_id, chat_type]):
        return jsonify({'success': False, 'message': 'Missing required fields'})
    
    try:
        ChatHistory.query.filter_by(
            user_id=user_id,
            course_id=course_id,
            chat_type=chat_type
        ).delete()
        db.session.commit()
        return jsonify({'success': True, 'message': 'Chat history cleared'})
    except Exception as e:
        db.session.rollback()
        logger.error(f"Error clearing chat: {str(e)}")
        return jsonify({'success': False, 'message': 'Error clearing chat history'})

@api_bp.route('/quiz/submit', methods=['POST'])
@login_required
def submit_quiz():
    """Submit quiz results"""
    user_id = session['user_id']
    course_id = request.json.get('course_id')
    quiz_id = request.json.get('quiz_id')
    timestamp = request.json.get('timestamp')
    user_answers = request.json.get('user_answers')
    
    if not course_id or user_answers is None or (quiz_id is None and not timestamp):
        return jsonify({'success': False, 'message': 'Missing required fields'})
    
    try:
        def find_quiz_by_timestamp(ts_value):
            try:
                quiz_time = datetime.strptime(ts_value, "%Y-%m-%d %H:%M")
            except (TypeError, ValueError):
                return None

            return QuizAttempt.query.filter_by(
                user_id=user_id,
                course_id=course_id
            ).filter(
                QuizAttempt.created_at >= quiz_time,
                QuizAttempt.created_at < quiz_time + timedelta(minutes=1)
            ).first()

        quiz_attempt = None
        if quiz_id is not None:
            try:
                quiz_attempt = QuizAttempt.query.filter_by(
                    id=int(quiz_id),
                    user_id=user_id,
                    course_id=course_id
                ).first()
            except (TypeError, ValueError):
                # Backward-compatible support for older timestamp-style quiz identifiers
                quiz_attempt = find_quiz_by_timestamp(str(quiz_id))

        if not quiz_attempt and timestamp:
            quiz_attempt = find_quiz_by_timestamp(timestamp)
        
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

                try:
                    user_answer_index = int(user_answer_index)
                except (TypeError, ValueError):
                    feedback.append("Invalid answer format received. Please retry this quiz question.")
                    continue
                
                if user_answer_index == correct_answer_index + 1:  # User answers are 1-indexed
                    score += 1
                    correct_answers.append(i)
                    feedback.append(None)  # placeholder to keep indices aligned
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

Provide constructive feedback explaining why the correct answer is right and what concept the student should review. Talk directly to the student in an encouraging tone (instead of 'the student' say 'you')."""
                        
                        ai_feedback = bedrock.invoke_model(feedback_prompt)
                        feedback.append(ai_feedback.strip())
                    except Exception as e:
                        logger.error(f"Error generating AI feedback: {str(e)}")
                        correct_option = question.get('options', [])[correct_answer_index] if correct_answer_index < len(question.get('options', [])) else "Unknown"
                        feedback.append(f"The correct answer is: {correct_option}. Review the related concepts to improve your understanding.")
            else:
                feedback.append(None)  # unanswered question placeholder
        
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
