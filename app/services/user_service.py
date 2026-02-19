import re
import logging
from app.models.database import db, User

logger = logging.getLogger(__name__)

class UserService:
    """Service for user management"""
    
    @staticmethod
    def register(username, password, role='student'):
        """
        Register a new user
        
        Args:
            username: Username
            password: Password
            role: User role (student, teacher, admin)
            
        Returns:
            tuple: (success: bool, message: str, user: User or None)
        """
        # Validate username format
        if not re.match(r'^[a-zA-Z0-9_-]+$', username):
            return False, "Invalid username. Use only letters, numbers, underscores, and hyphens.", None
        
        # Check if user exists
        if User.query.filter_by(username=username).first():
            return False, "Username already exists.", None
        
        try:
            user = User(username=username, role=role)
            user.set_password(password)
            
            db.session.add(user)
            db.session.commit()
            
            logger.info(f"User registered: {username} as {role}")
            return True, f"User {username} created successfully!", user
            
        except Exception as e:
            db.session.rollback()
            logger.error(f"Error registering user: {str(e)}")
            return False, "Error creating user. Please try again.", None
    
    @staticmethod
    def login(username, password):
        """
        Authenticate user
        
        Args:
            username: Username
            password: Password
            
        Returns:
            tuple: (success: bool, message: str, user: User or None)
        """
        user = User.query.filter_by(username=username).first()
        
        if not user:
            return False, "User not found.", None
        
        if not user.check_password(password):
            return False, "Incorrect password.", None
        
        logger.info(f"User logged in: {username}")
        return True, f"Welcome back, {username}!", user
    
    @staticmethod
    def get_by_id(user_id):
        """Get user by ID"""
        return User.query.get(user_id)
    
    @staticmethod
    def get_by_username(username):
        """Get user by username"""
        return User.query.filter_by(username=username).first()
