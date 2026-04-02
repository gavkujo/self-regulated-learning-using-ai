from datetime import datetime
import pytz
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
import json

db = SQLAlchemy()

class User(db.Model):
    """User model"""
    __tablename__ = 'users'
    
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), default='student')  # student, teacher, admin
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    enrollments = db.relationship('Enrollment', back_populates='user', cascade='all, delete-orphan')
    journal_entries = db.relationship('JournalEntry', back_populates='user', foreign_keys='JournalEntry.user_id', cascade='all, delete-orphan')
    quiz_attempts = db.relationship('QuizAttempt', back_populates='user', cascade='all, delete-orphan')
    created_courses = db.relationship('Course', back_populates='creator', foreign_keys='Course.creator_id')
    course_admins = db.relationship('CourseAdmin', back_populates='user', cascade='all, delete-orphan')
    
    def set_password(self, password):
        """Hash and set password"""
        self.password_hash = generate_password_hash(password)
    
    def check_password(self, password):
        """Verify password"""
        return check_password_hash(self.password_hash, password)
    
    def to_dict(self):
        """Convert to dictionary"""
        return {
            'id': self.id,
            'username': self.username,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }

class Course(db.Model):
    """Course model"""
    __tablename__ = 'courses'
    
    id = db.Column(db.Integer, primary_key=True)
    course_id = db.Column(db.String(50), unique=True, nullable=False, index=True)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    instructor = db.Column(db.String(100))
    content = db.Column(db.Text)  # JSON string of course content
    creator_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    is_published = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    enrollments = db.relationship('Enrollment', back_populates='course', cascade='all, delete-orphan')
    creator = db.relationship('User', back_populates='created_courses', foreign_keys=[creator_id])
    admins = db.relationship('CourseAdmin', back_populates='course', cascade='all, delete-orphan')
    
    def get_content(self):
        """Parse and return course content"""
        return json.loads(self.content) if self.content else {}
    
    def set_content(self, content_dict):
        """Set course content from dictionary"""
        self.content = json.dumps(content_dict)
    
    def to_dict(self):
        """Convert to dictionary"""
        return {
            'id': self.id,
            'course_id': self.course_id,
            'title': self.title,
            'description': self.description,
            'instructor': self.instructor,
            'content': self.get_content()
        }

class Enrollment(db.Model):
    """Enrollment model - links users to courses"""
    __tablename__ = 'enrollments'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    course_id = db.Column(db.Integer, db.ForeignKey('courses.id'), nullable=False)
    progress = db.Column(db.Float, default=0.0)
    enrolled_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Relationships
    user = db.relationship('User', back_populates='enrollments')
    course = db.relationship('Course', back_populates='enrollments')
    learning_progress = db.relationship('LearningProgress', back_populates='enrollment', cascade='all, delete-orphan')
    
    __table_args__ = (db.UniqueConstraint('user_id', 'course_id', name='unique_enrollment'),)
    
    def to_dict(self):
        """Convert to dictionary"""
        return {
            'id': self.id,
            'user_id': self.user_id,
            'course_id': self.course_id,
            'progress': self.progress,
            'enrolled_at': self.enrolled_at.replace(tzinfo=pytz.UTC).isoformat() if self.enrolled_at else None
        }

class JournalEntry(db.Model):
    """Journal entry model"""
    __tablename__ = 'journal_entries'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    course_id = db.Column(db.String(50), nullable=False)
    journal_type = db.Column(db.String(20), nullable=False)  # forethought, performance, reflection
    text = db.Column(db.Text, nullable=False)
    rating = db.Column(db.Integer)
    suggestion = db.Column(db.Text)
    teacher_comment = db.Column(db.Text)  # Teacher feedback
    teacher_id = db.Column(db.Integer, db.ForeignKey('users.id'))  # Who commented
    commented_at = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Relationships
    user = db.relationship('User', back_populates='journal_entries', foreign_keys=[user_id])
    teacher = db.relationship('User', foreign_keys=[teacher_id], backref='teacher_comments')
    
    @property
    def created_at_sgt(self):
        """Legacy timestamp accessor returning UTC ISO string."""
        if self.created_at:
            return self.created_at.replace(tzinfo=pytz.UTC).isoformat()
        return ''
    
    @property
    def commented_at_sgt(self):
        """Legacy timestamp accessor returning UTC ISO string."""
        if self.commented_at:
            return self.commented_at.replace(tzinfo=pytz.UTC).isoformat()
        return ''
    
    def to_dict(self):
        """Convert to dictionary"""
        timestamp = self.created_at.replace(tzinfo=pytz.UTC).isoformat() if self.created_at else None
        commented_at = self.commented_at.replace(tzinfo=pytz.UTC).isoformat() if self.commented_at else None
            
        return {
            'id': self.id,
            'text': self.text,
            'rating': self.rating,
            'suggestion': self.suggestion,
            'teacher_comment': self.teacher_comment,
            'teacher_username': self.teacher.username if self.teacher else None,
            'commented_at': commented_at,
            'timestamp': timestamp
        }

class QuizAttempt(db.Model):
    """Quiz attempt model"""
    __tablename__ = 'quiz_attempts'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    course_id = db.Column(db.String(50), nullable=False)
    topic = db.Column(db.String(200))
    questions = db.Column(db.Text)  # JSON string
    score = db.Column(db.Integer, default=0)
    total = db.Column(db.Integer, nullable=False)
    percentage = db.Column(db.Float, default=0.0)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Relationships
    user = db.relationship('User', back_populates='quiz_attempts')
    
    @property
    def created_at_sgt(self):
        """Legacy timestamp accessor returning UTC ISO string."""
        if self.created_at:
            return self.created_at.replace(tzinfo=pytz.UTC).isoformat()
        return ''
    
    def get_questions(self):
        """Parse and return questions"""
        return json.loads(self.questions) if self.questions else []
    
    def set_questions(self, questions_list):
        """Set questions from list"""
        self.questions = json.dumps(questions_list)
    
    def to_dict(self):
        """Convert to dictionary"""
        return {
            'id': self.id,
            'course_id': self.course_id,
            'topic': self.topic,
            'score': self.score,
            'total': self.total,
            'percentage': self.percentage,
            'timestamp': self.created_at.replace(tzinfo=pytz.UTC).isoformat() if self.created_at else None
        }

class LearningProgress(db.Model):
    """Learning progress model"""
    __tablename__ = 'learning_progress'
    
    id = db.Column(db.Integer, primary_key=True)
    enrollment_id = db.Column(db.Integer, db.ForeignKey('enrollments.id'), nullable=False)
    topic_id = db.Column(db.String(50), nullable=False)
    page_id = db.Column(db.String(50))
    time_spent = db.Column(db.Integer, default=0)  # in seconds
    completed = db.Column(db.Boolean, default=False)
    completed_at = db.Column(db.DateTime)
    
    # Relationships
    enrollment = db.relationship('Enrollment', back_populates='learning_progress')
    
    def to_dict(self):
        """Convert to dictionary"""
        return {
            'id': self.id,
            'topic_id': self.topic_id,
            'page_id': self.page_id,
            'time_spent': self.time_spent,
            'completed': self.completed,
            'completed_at': self.completed_at.replace(tzinfo=pytz.UTC).isoformat() if self.completed_at else None
        }

class ChatHistory(db.Model):
    """Chat history model"""
    __tablename__ = 'chat_history'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    course_id = db.Column(db.String(50), nullable=False)
    chat_type = db.Column(db.String(20), nullable=False)  # academic, srl
    user_message = db.Column(db.Text, nullable=False)
    bot_response = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def to_dict(self):
        """Convert to dictionary"""
        return {
            'user': self.user_message,
            'assistant': self.bot_response,
            'timestamp': self.created_at.replace(tzinfo=pytz.UTC).isoformat() if self.created_at else None
        }

class CourseAdmin(db.Model):
    """Course admin/co-teacher model"""
    __tablename__ = 'course_admins'
    
    id = db.Column(db.Integer, primary_key=True)
    course_id = db.Column(db.Integer, db.ForeignKey('courses.id'), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    added_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Relationships
    course = db.relationship('Course', back_populates='admins')
    user = db.relationship('User', back_populates='course_admins')
    
    __table_args__ = (db.UniqueConstraint('course_id', 'user_id', name='unique_course_admin'),)
