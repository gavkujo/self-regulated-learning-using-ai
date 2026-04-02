from flask import Blueprint, request, jsonify, session
from app.services.teacher_service import TeacherService
from app.services.course_service import CourseService
from app.models.database import db, Course
import logging

teacher_api_bp = Blueprint('teacher_api', __name__, url_prefix='/api/teacher')
logger = logging.getLogger(__name__)

def teacher_required_api(f):
    """API decorator for teacher access"""
    from functools import wraps
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'user_id' not in session:
            return jsonify({'success': False, 'message': 'Not authenticated'}), 401
        if not TeacherService.is_teacher(session['user_id']):
            return jsonify({'success': False, 'message': 'Teacher access required'}), 403
        return f(*args, **kwargs)
    return decorated

@teacher_api_bp.route('/course/<course_id>/content', methods=['PUT'])
@teacher_required_api
def update_course_content(course_id):
    """Update course content"""
    if not TeacherService.is_course_admin(session['user_id'], course_id):
        return jsonify({'success': False, 'message': 'Not authorized'}), 403
    
    course = CourseService.get_by_course_id(course_id)
    if not course:
        return jsonify({'success': False, 'message': 'Course not found'}), 404
    
    try:
        content = request.json.get('content')
        if not content:
            return jsonify({'success': False, 'message': 'Content required'}), 400
        
        course.set_content(content)
        db.session.commit()
        
        return jsonify({'success': True, 'message': 'Content updated'})
    except Exception as e:
        db.session.rollback()
        logger.error(f"Error updating content: {str(e)}")
        return jsonify({'success': False, 'message': 'Error updating content'}), 500

@teacher_api_bp.route('/course/<course_id>/publish', methods=['POST'])
@teacher_required_api
def publish_course(course_id):
    """Publish/unpublish course"""
    if not TeacherService.is_course_admin(session['user_id'], course_id):
        return jsonify({'success': False, 'message': 'Not authorized'}), 403
    
    course = CourseService.get_by_course_id(course_id)
    if not course:
        return jsonify({'success': False, 'message': 'Course not found'}), 404
    
    try:
        is_published = request.json.get('is_published', True)
        course.is_published = is_published
        db.session.commit()
        
        status = 'published' if is_published else 'unpublished'
        return jsonify({'success': True, 'message': f'Course {status}'})
    except Exception as e:
        db.session.rollback()
        logger.error(f"Error publishing course: {str(e)}")
        return jsonify({'success': False, 'message': 'Error updating course'}), 500

@teacher_api_bp.route('/course/<course_id>/admin', methods=['POST'])
@teacher_required_api
def add_admin(course_id):
    """Add course admin"""
    username = request.json.get('username')
    if not username:
        return jsonify({'success': False, 'message': 'Username required'}), 400
    
    success, message = TeacherService.add_course_admin(
        course_id,
        username,
        session['user_id']
    )
    
    return jsonify({'success': success, 'message': message})

@teacher_api_bp.route('/course/<course_id>/admin/<int:user_id>', methods=['DELETE'])
@teacher_required_api
def remove_admin(course_id, user_id):
    """Remove course admin"""
    success, message = TeacherService.remove_course_admin(
        course_id,
        user_id,
        session['user_id']
    )
    
    return jsonify({'success': success, 'message': message})

@teacher_api_bp.route('/journal/<int:entry_id>/comment', methods=['POST'])
@teacher_required_api
def add_journal_comment(entry_id):
    """Add teacher comment to journal entry"""
    from app.models.database import JournalEntry
    from datetime import datetime
    
    entry = JournalEntry.query.get(entry_id)
    if not entry:
        return jsonify({'success': False, 'message': 'Entry not found'}), 404
    
    # Check if teacher has access to this course
    if not TeacherService.is_course_admin(session['user_id'], entry.course_id):
        return jsonify({'success': False, 'message': 'Not authorized'}), 403
    
    comment = request.json.get('comment')
    if not comment:
        return jsonify({'success': False, 'message': 'Comment required'}), 400
    
    try:
        entry.teacher_comment = comment
        entry.teacher_id = session['user_id']
        entry.commented_at = datetime.utcnow()
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': 'Comment added',
            'comment': comment,
            'teacher_username': session['username'],
            'commented_at': entry.commented_at.isoformat() if entry.commented_at else None
        })
    except Exception as e:
        db.session.rollback()
        logger.error(f"Error adding comment: {str(e)}")
        return jsonify({'success': False, 'message': 'Error adding comment'}), 500

@teacher_api_bp.route('/course/<course_id>/delete', methods=['DELETE'])
@teacher_required_api
def delete_course(course_id):
    """Delete course"""
    course = CourseService.get_by_course_id(course_id)
    if not course:
        return jsonify({'success': False, 'message': 'Course not found'}), 404
    
    # Only creator can delete
    if course.creator_id != session['user_id']:
        return jsonify({'success': False, 'message': 'Only creator can delete course'}), 403
    
    try:
        db.session.delete(course)
        db.session.commit()
        return jsonify({'success': True, 'message': 'Course deleted'})
    except Exception as e:
        db.session.rollback()
        logger.error(f"Error deleting course: {str(e)}")
        return jsonify({'success': False, 'message': 'Error deleting course'}), 500
