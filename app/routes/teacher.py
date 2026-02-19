from flask import Blueprint, render_template, request, redirect, url_for, session, flash, jsonify
from functools import wraps
from app.services.teacher_service import TeacherService
from app.services.course_service import CourseService
from app.models.database import db, Course, User
import json
import logging

teacher_bp = Blueprint('teacher', __name__, url_prefix='/teacher')
logger = logging.getLogger(__name__)

def teacher_required(f):
    """Decorator to require teacher role"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            flash('Please log in', 'warning')
            return redirect(url_for('auth.login'))
        
        if not TeacherService.is_teacher(session['user_id']):
            flash('Teacher access required', 'danger')
            return redirect(url_for('main.dashboard'))
        
        return f(*args, **kwargs)
    return decorated_function

def course_admin_required(f):
    """Decorator to require course admin access"""
    @wraps(f)
    def decorated_function(course_id, *args, **kwargs):
        if 'user_id' not in session:
            flash('Please log in', 'warning')
            return redirect(url_for('auth.login'))
        
        if not TeacherService.is_course_admin(session['user_id'], course_id):
            flash('Course admin access required', 'danger')
            return redirect(url_for('teacher.dashboard'))
        
        return f(course_id, *args, **kwargs)
    return decorated_function

@teacher_bp.route('/dashboard')
@teacher_required
def dashboard():
    """Teacher dashboard"""
    user_id = session['user_id']
    username = session['username']
    
    courses = TeacherService.get_teacher_courses(user_id)
    
    course_list = []
    for course in courses:
        stats = TeacherService.get_course_stats(course.course_id)
        course_list.append({
            'id': course.course_id,
            'title': course.title,
            'description': course.description,
            'is_published': course.is_published,
            'student_count': stats['student_count'] if stats else 0,
            'avg_progress': stats['avg_progress'] if stats else 0,
            'is_creator': course.creator_id == user_id
        })
    
    return render_template('teacher/dashboard.html',
                          username=username,
                          courses=course_list)

@teacher_bp.route('/course/create', methods=['GET', 'POST'])
@teacher_required
def create_course():
    """Create new course"""
    if request.method == 'POST':
        course_id = request.form.get('course_id')
        title = request.form.get('title')
        description = request.form.get('description')
        instructor = request.form.get('instructor')
        
        if not all([course_id, title]):
            flash('Course ID and title are required', 'danger')
            return render_template('teacher/create_course.html')
        
        # Check if course_id exists
        if Course.query.filter_by(course_id=course_id).first():
            flash('Course ID already exists', 'danger')
            return render_template('teacher/create_course.html')
        
        try:
            course = Course(
                course_id=course_id,
                title=title,
                description=description,
                instructor=instructor or session['username'],
                creator_id=session['user_id'],
                is_published=False
            )
            
            # Initialize empty content structure
            initial_content = {
                'courseId': course_id,
                'title': title,
                'description': description,
                'instructor': instructor or session['username'],
                'topics': []
            }
            course.set_content(initial_content)
            
            db.session.add(course)
            db.session.commit()
            
            flash(f'Course "{title}" created successfully!', 'success')
            return redirect(url_for('teacher.edit_course', course_id=course_id))
            
        except Exception as e:
            db.session.rollback()
            logger.error(f"Error creating course: {str(e)}")
            flash('Error creating course', 'danger')
    
    return render_template('teacher/create_course.html')

@teacher_bp.route('/course/<course_id>/edit')
@teacher_required
@course_admin_required
def edit_course(course_id):
    """Edit course content"""
    course = CourseService.get_by_course_id(course_id)
    if not course:
        flash('Course not found', 'danger')
        return redirect(url_for('teacher.dashboard'))
    
    content = course.get_content()
    
    return render_template('teacher/edit_course.html',
                          course_id=course_id,
                          course=course,
                          content=content)

@teacher_bp.route('/course/<course_id>/students')
@teacher_required
@course_admin_required
def view_students(course_id):
    """View students in course"""
    course = CourseService.get_by_course_id(course_id)
    if not course:
        flash('Course not found', 'danger')
        return redirect(url_for('teacher.dashboard'))
    
    students = TeacherService.get_course_students(course_id)
    stats = TeacherService.get_course_stats(course_id)
    
    return render_template('teacher/students.html',
                          course_id=course_id,
                          course=course,
                          students=students,
                          stats=stats)

@teacher_bp.route('/course/<course_id>/student/<int:student_id>')
@teacher_required
@course_admin_required
def view_student_profile(course_id, student_id):
    """View individual student profile"""
    course = CourseService.get_by_course_id(course_id)
    if not course:
        flash('Course not found', 'danger')
        return redirect(url_for('teacher.dashboard'))
    
    student = User.query.get(student_id)
    if not student:
        flash('Student not found', 'danger')
        return redirect(url_for('teacher.view_students', course_id=course_id))
    
    # Get student's activity
    from app.models.database import JournalEntry, QuizAttempt
    
    journal_entries = JournalEntry.query.filter_by(
        user_id=student_id,
        course_id=course_id
    ).order_by(JournalEntry.created_at.desc()).all()
    
    quiz_attempts = QuizAttempt.query.filter_by(
        user_id=student_id,
        course_id=course_id
    ).order_by(QuizAttempt.created_at.desc()).all()
    
    # Calculate stats
    avg_score = sum(q.percentage for q in quiz_attempts) / len(quiz_attempts) if quiz_attempts else 0
    
    forethought = [j for j in journal_entries if j.journal_type == 'forethought']
    performance = [j for j in journal_entries if j.journal_type == 'performance']
    reflection = [j for j in journal_entries if j.journal_type == 'reflection']
    
    return render_template('teacher/student_profile.html',
                          course_id=course_id,
                          course=course,
                          student=student,
                          journal_entries=journal_entries,
                          forethought=forethought,
                          performance=performance,
                          reflection=reflection,
                          quiz_attempts=quiz_attempts,
                          avg_score=round(avg_score, 1))

@teacher_bp.route('/course/<course_id>/admins')
@teacher_required
@course_admin_required
def manage_admins(course_id):
    """Manage course admins"""
    course = CourseService.get_by_course_id(course_id)
    if not course:
        flash('Course not found', 'danger')
        return redirect(url_for('teacher.dashboard'))
    
    # Get current admins
    from app.models.database import CourseAdmin
    admin_records = CourseAdmin.query.filter_by(course_id=course.id).all()
    
    admins = []
    for record in admin_records:
        admins.append({
            'id': record.user.id,
            'username': record.user.username,
            'added_at': record.added_at
        })
    
    # Add creator
    if course.creator:
        admins.insert(0, {
            'id': course.creator.id,
            'username': course.creator.username,
            'added_at': course.created_at,
            'is_creator': True
        })
    
    return render_template('teacher/admins.html',
                          course_id=course_id,
                          course=course,
                          admins=admins)
