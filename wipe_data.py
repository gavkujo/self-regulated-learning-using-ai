#!/usr/bin/env python3
"""
ELARA Database Data Wipe Script
Clears all data from tables while preserving the schema
"""

from app import create_app
from app.models.database import db

def wipe_database_data():
    """Clear all data from database tables"""
    app = create_app()
    
    with app.app_context():
        try:
            # Get all table names
            tables = [
                'chat_history',
                'learning_progress', 
                'quiz_attempts',
                'journal_entries',
                'course_admins',
                'enrollments',
                'courses',
                'users'
            ]
            
            print("🗑️ Wiping database data...")
            
            # Disable foreign key constraints temporarily
            db.session.execute(db.text('SET FOREIGN_KEY_CHECKS = 0;'))
            
            # Clear each table
            for table in tables:
                result = db.session.execute(db.text(f'DELETE FROM {table};'))
                print(f"   Cleared {result.rowcount} rows from {table}")
            
            # Re-enable foreign key constraints
            db.session.execute(db.text('SET FOREIGN_KEY_CHECKS = 1;'))
            
            db.session.commit()
            print("✅ Database data wiped successfully!")
            
        except Exception as e:
            db.session.rollback()
            print(f"❌ Error: {e}")

if __name__ == '__main__':
    wipe_database_data()