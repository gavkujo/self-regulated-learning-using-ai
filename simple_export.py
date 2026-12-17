#!/usr/bin/env python3
"""Simple research data export from AWS Postgres database."""

import csv
import json
import os
import sys
from datetime import datetime
import pg8000

from urllib.parse import urlparse, unquote

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

# Database connection comes from the DATABASE_URL environment variable (or .env)
DB_URL = os.environ.get("DATABASE_URL")

def connect_db():
    """Connect to PostgreSQL database."""
    try:
        if not DB_URL:
            print("DATABASE_URL is not set. Add it to your environment or .env file.")
            sys.exit(1)
        url = urlparse(DB_URL)
        conn = pg8000.connect(
            host=url.hostname,
            port=url.port or 5432,
            database=url.path.lstrip("/"),
            user=unquote(url.username or ""),
            password=unquote(url.password or "")
        )
        return conn
    except Exception as e:
        print(f"Database connection failed: {e}")
        sys.exit(1)

def export_data(output_dir="test_exports", limit=None):
    """Export research data to CSV and JSON."""
    os.makedirs(output_dir, exist_ok=True)
    
    conn = connect_db()
    cursor = conn.cursor()
    
    # Get users
    user_query = "SELECT id, username, role FROM users ORDER BY id"
    if limit:
        user_query += f" LIMIT {limit}"
    
    cursor.execute(user_query)
    users = cursor.fetchall()
    
    print(f"Found {len(users)} users")
    
    # Get all related data
    cursor.execute("SELECT user_id, course_id, progress FROM enrollments")
    enrollments = cursor.fetchall()
    
    cursor.execute("SELECT user_id, journal_type, rating FROM journal_entries")
    journals = cursor.fetchall()
    
    cursor.execute("SELECT user_id, percentage FROM quiz_attempts")
    quizzes = cursor.fetchall()
    
    cursor.execute("SELECT user_id, chat_type, user_message, bot_response FROM chat_history")
    chats = cursor.fetchall()
    
    print(f"Data loaded: {len(enrollments)} enrollments, {len(journals)} journals, {len(quizzes)} quizzes, {len(chats)} chats")
    
    # Process data
    summary_rows = []
    chat_rows = []
    
    for user in users:
        user_id, username, role = user
        
        # Count user data
        user_enrollments = [e for e in enrollments if e[0] == user_id]
        user_journals = [j for j in journals if j[0] == user_id]
        user_quizzes = [q for q in quizzes if q[0] == user_id]
        user_chats = [c for c in chats if c[0] == user_id]
        
        # Calculate averages
        avg_quiz = 0.0
        if user_quizzes:
            percentages = [q[1] for q in user_quizzes if q[1] is not None]
            if percentages:
                avg_quiz = sum(percentages) / len(percentages)
        
        # Journal averages by type
        forethought_scores = [j[2] for j in user_journals if j[1] == 'forethought' and j[2] is not None]
        performance_scores = [j[2] for j in user_journals if j[1] == 'performance' and j[2] is not None]
        reflection_scores = [j[2] for j in user_journals if j[1] == 'reflection' and j[2] is not None]
        
        # Chat counts by type
        academic_chats = len([c for c in user_chats if c[1] == 'academic'])
        srl_chats = len([c for c in user_chats if c[1] == 'srl'])
        
        summary_rows.append({
            "user_id": user_id,
            "username": username or "",
            "role": role or "student",
            "courses_enrolled": len(user_enrollments),
            "total_quizzes": len(user_quizzes),
            "avg_quiz_percentage": round(avg_quiz, 2),
            "total_journals": len(user_journals),
            "forethought_avg": round(sum(forethought_scores) / len(forethought_scores), 2) if forethought_scores else 0,
            "performance_avg": round(sum(performance_scores) / len(performance_scores), 2) if performance_scores else 0,
            "reflection_avg": round(sum(reflection_scores) / len(reflection_scores), 2) if reflection_scores else 0,
            "total_chats": len(user_chats),
            "academic_chats": academic_chats,
            "srl_chats": srl_chats,
        })
        
        # Add chat records
        for chat in user_chats:
            chat_rows.append({
                "user_id": user_id,
                "username": username or "",
                "chat_type": chat[1] or "",
                "user_message": chat[2] or "",
                "bot_response": chat[3] or "",
            })
    
    # Write CSV files
    summary_path = os.path.join(output_dir, "user_summary.csv")
    with open(summary_path, 'w', newline='', encoding='utf-8') as f:
        if summary_rows:
            writer = csv.DictWriter(f, fieldnames=summary_rows[0].keys())
            writer.writeheader()
            writer.writerows(summary_rows)
    
    chat_path = os.path.join(output_dir, "chat_history.csv")
    with open(chat_path, 'w', newline='', encoding='utf-8') as f:
        if chat_rows:
            writer = csv.DictWriter(f, fieldnames=chat_rows[0].keys())
            writer.writeheader()
            writer.writerows(chat_rows)
    
    # Write JSON
    json_path = os.path.join(output_dir, "research_data.json")
    with open(json_path, 'w', encoding='utf-8') as f:
        json.dump({
            "exported_at": datetime.now().isoformat(),
            "total_users": len(users),
            "summary": summary_rows,
            "chats": chat_rows
        }, f, indent=2)
    
    conn.close()
    
    print(f"✅ Export complete!")
    print(f"📁 Files saved to {output_dir}/")
    print(f"   - {summary_path}")
    print(f"   - {chat_path}")
    print(f"   - {json_path}")

if __name__ == "__main__":
    limit = int(sys.argv[1]) if len(sys.argv) > 1 else None
    output_dir = sys.argv[2] if len(sys.argv) > 2 else "test_exports"
    export_data(output_dir, limit)