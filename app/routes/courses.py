from flask import Blueprint, render_template, session, flash, redirect, url_for
from app.routes.auth import login_required
from app.services.course_service import CourseService

courses_bp = Blueprint('courses', __name__)

@courses_bp.route('/courses')
@login_required
def courses():
    """Courses page"""
    user_id = session['user_id']
    
    # Get all courses
    all_courses = CourseService.get_all_courses()
    
    # Get user enrollments
    enrollments = CourseService.get_user_enrollments(user_id)
    enrolled_course_ids = [e.course.course_id for e in enrollments]
    
    registered_courses = []
    available_courses = []
    
    for course in all_courses:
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
    course = CourseService.get_by_course_id(course_id)
    
    if not course:
        flash('Course not found', 'danger')
        return redirect(url_for('courses.courses'))
    
    course_data = {
        'name': course.title,
        'syllabus': course.description,
        'professor': course.instructor
    }
    
    return render_template('course_detail.html',
                          course=course_data,
                          course_id=course_id,
                          course_data={})
