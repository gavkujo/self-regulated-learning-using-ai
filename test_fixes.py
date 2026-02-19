#!/usr/bin/env python3
"""
Test script to verify the fixes are working
"""

import sys
import os

# Add the app directory to the path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'app'))

def test_imports():
    """Test that all imports work correctly"""
    try:
        from app import create_app
        from app.models.database import db, User, Course, Enrollment, LearningProgress
        from app.services.course_service import CourseService
        print("✓ All imports successful")
        return True
    except ImportError as e:
        print(f"✗ Import error: {e}")
        return False

def test_app_creation():
    """Test that the app can be created"""
    try:
        from app import create_app
        app = create_app('development')
        print("✓ App creation successful")
        return True
    except Exception as e:
        print(f"✗ App creation error: {e}")
        return False

def main():
    """Run all tests"""
    print("Testing ELARA fixes...")
    print("=" * 50)
    
    tests = [
        test_imports,
        test_app_creation
    ]
    
    passed = 0
    total = len(tests)
    
    for test in tests:
        if test():
            passed += 1
        print()
    
    print("=" * 50)
    print(f"Tests passed: {passed}/{total}")
    
    if passed == total:
        print("✓ All tests passed! The fixes should work correctly.")
        return 0
    else:
        print("✗ Some tests failed. Please check the errors above.")
        return 1

if __name__ == "__main__":
    sys.exit(main())