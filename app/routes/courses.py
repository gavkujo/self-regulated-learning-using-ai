from flask import Blueprint, render_template, session, flash, redirect, url_for
from app.routes.auth import login_required
from app.services.course_service import CourseService

courses_bp = Blueprint('courses', __name__)

@courses_bp.route('/courses')
@login_required
def courses():
    """Courses page"""
    user_id = session['user_id']
    user_role = session.get('role', 'student')
    
    # Teachers should see their teacher dashboard
    if user_role in ['teacher', 'admin']:
        return redirect(url_for('teacher.dashboard'))
    
    # Get only published courses for students
    all_courses = CourseService.get_all_courses()
    published_courses = [c for c in all_courses if c.is_published]
    
    # Get user enrollments
    enrollments = CourseService.get_user_enrollments(user_id)
    enrolled_course_ids = [e.course.course_id for e in enrollments]
    
    registered_courses = []
    available_courses = []
    
    for course in published_courses:
        course_dict = {
            'id': course.course_id,
            'name': course.title,
            'professor': course.instructor,
            'description': course.description
        }
        
        if course.course_id in enrolled_course_ids:
            enrollment = next(e for e in enrollments if e.course.course_id == course.course_id)
            course_dict['progress'] = enrollment.progress
            registered_courses.append(course_dict)
        else:
            available_courses.append(course_dict)
    
    return render_template('courses.html',
                          registered_courses=registered_courses,
                          available_courses=available_courses)

@courses_bp.route('/course/<course_id>')
@login_required
def course_detail(course_id):
    """Course detail page"""
    user_id = session['user_id']
    course = CourseService.get_by_course_id(course_id)
    
    if not course:
        flash('Course not found', 'danger')
        return redirect(url_for('courses.courses'))
    
    # Get enrollment status
    enrollment = CourseService.get_enrollment(user_id, course_id)
    is_enrolled = enrollment is not None
    
    # Get course content
    course_content = course.get_content()
    
    course_data = {
        'name': course.title,
        'syllabus': course.description,
        'professor': course.instructor,
        'topics': course_content.get('topics', []),
        'chapters': course_content.get('chapters', [])
    }
    
    return render_template('course_detail.html',
                          course=course_data,
                          course_id=course_id,
                          is_enrolled=is_enrolled,
                          course_data={'progress': enrollment.progress if enrollment else 0})
