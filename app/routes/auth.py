from flask import Blueprint, render_template, request, redirect, url_for, session, flash
from functools import wraps
from app.services.user_service import UserService

auth_bp = Blueprint('auth', __name__)

def login_required(f):
    """Decorator to require login"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            flash('Please log in to access this page', 'warning')
            return redirect(url_for('auth.login'))
        return f(*args, **kwargs)
    return decorated_function

@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    """Login page"""
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        
        success, message, user = UserService.login(username, password)
        
        if success:
            session['user_id'] = user.id
            session['username'] = user.username
            session['role'] = user.role
            flash(message, 'success')
            
            # Redirect based on role
            if user.role in ['teacher', 'admin']:
                return redirect(url_for('teacher.dashboard'))
            return redirect(url_for('main.dashboard'))
        else:
            flash(message, 'danger')
    
    return render_template('login.html')

@auth_bp.route('/register', methods=['GET', 'POST'])
def register():
    """Registration page"""
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        confirm_password = request.form.get('confirm_password')
        role = request.form.get('role', 'student')
        
        if password != confirm_password:
            flash('Passwords do not match', 'danger')
            return render_template('register.html')
        
        if role not in ['student', 'teacher']:
            role = 'student'
        
        success, message, user = UserService.register(username, password, role)
        
        if success:
            flash(message, 'success')
            return redirect(url_for('auth.login'))
        else:
            flash(message, 'danger')
    
    return render_template('register.html')

@auth_bp.route('/logout')
def logout():
    """Logout"""
    session.clear()
    flash('You have been logged out', 'success')
    return redirect(url_for('main.index'))
