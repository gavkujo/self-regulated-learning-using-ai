#!/bin/bash
# Local Setup Script for ELARA

echo "🚀 Setting up ELARA locally..."

# Step 1: Install dependencies
echo "📦 Installing dependencies..."
pip3 install -r requirements.txt

# Step 2: Initialize database
echo "🗄️  Initializing database..."
python3 -c "from app import create_app; from app.models.database import db; app = create_app('development'); app.app_context().push(); db.create_all(); print('✓ Database created')"

# Step 3: Create test users
echo "👥 Creating test users..."
python3 create_test_users.py

# Step 4: Load courses
echo "📚 Loading course data..."
python3 load_courses.py

echo ""
echo "✅ Setup complete!"
echo ""
echo "🎓 Test Accounts:"
echo "   Teacher: test-teach / 123"
echo "   Student: test-stud / 123"
echo ""
echo "🚀 To start the server, run:"
echo "   python3 run.py"
echo ""
echo "📱 Then visit: http://localhost:5000"
