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
            
            # Check if we're using PostgreSQL or SQLite
            engine_name = db.engine.name
            
            if engine_name == 'postgresql':
                # PostgreSQL syntax
                db.session.execute(db.text('SET session_replication_role = replica;'))
                
                for table in tables:
                    result = db.session.execute(db.text(f'DELETE FROM {table};'))
                    print(f"   Cleared {result.rowcount} rows from {table}")
                
                db.session.execute(db.text('SET session_replication_role = DEFAULT;'))
            
            else:
                # SQLite syntax
                db.session.execute(db.text('PRAGMA foreign_keys = OFF;'))
                
                for table in tables:
                    result = db.session.execute(db.text(f'DELETE FROM {table};'))
                    print(f"   Cleared {result.rowcount} rows from {table}")
                
                db.session.execute(db.text('PRAGMA foreign_keys = ON;'))
            
            db.session.commit()
            print("✅ Database data wiped successfully!")
            
        except Exception as e:
            db.session.rollback()
            print(f"❌ Error: {e}")

if __name__ == '__main__':
    wipe_database_data()