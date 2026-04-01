from flask import Flask
from flask_migrate import Migrate
import logging
import os
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

from app.models.database import db
from app.config.settings import config

migrate = Migrate()

def create_app(config_name=None):
    """Application factory"""
    if config_name is None:
        config_name = os.environ.get('FLASK_ENV', 'production')
    
    app = Flask(__name__, 
                template_folder='../templates',
                static_folder='../static')
    
    # Load configuration
    app.config.from_object(config[config_name])

    if not app.config.get('SQLALCHEMY_DATABASE_URI'):
        raise RuntimeError('Database configuration missing. Set DATABASE_URL (or DEV_DATABASE_URL / TEST_DATABASE_URL).')
    
    # Initialize extensions
    db.init_app(app)
    migrate.init_app(app, db)
    
    # Setup logging
    setup_logging(app)
    
    # Log database configuration for debugging
    app.logger.info(f"Using database: {app.config.get('SQLALCHEMY_DATABASE_URI', 'Not configured')[:50]}...")
    
    # Register blueprints
    register_blueprints(app)
    
    # Register template filters
    register_filters(app)
    
    # Create tables
    try:
        with app.app_context():
            db.create_all()
            app.logger.info("Database tables created successfully")
    except Exception as e:
        app.logger.error(f"Database initialization failed: {str(e)}")
        raise
    
    return app

def setup_logging(app):
    """Configure logging"""
    if not app.debug:
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s %(levelname)s: %(message)s [in %(pathname)s:%(lineno)d]'
        )

def register_blueprints(app):
    """Register Flask blueprints"""
    from app.routes.auth import auth_bp
    from app.routes.main import main_bp
    from app.routes.courses import courses_bp
    from app.routes.learning import learning_bp
    from app.routes.teacher import teacher_bp
    from app.routes.api import api_bp
    from app.routes.teacher_api import teacher_api_bp
    
    app.register_blueprint(auth_bp)
    app.register_blueprint(main_bp)
    app.register_blueprint(courses_bp)
    app.register_blueprint(learning_bp)
    app.register_blueprint(teacher_bp)
    app.register_blueprint(api_bp, url_prefix='/api')
    app.register_blueprint(teacher_api_bp)

def register_filters(app):
    """Register Jinja2 template filters"""
    import markdown
    from markupsafe import Markup
    
    @app.template_filter('markdown')
    def render_markdown(text):
        """Render markdown text to HTML"""
        if text is None:
            return ""
        return Markup(markdown.markdown(text, extensions=['fenced_code', 'tables']))
