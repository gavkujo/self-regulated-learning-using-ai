#!/usr/bin/env python3
"""
Debug script to check production database configuration
"""
import os
import requests

def check_production_config():
    """Check what config is being used in production"""
    
    # Check environment variables that would be set
    print("Local environment check:")
    print(f"FLASK_ENV: {os.environ.get('FLASK_ENV', 'Not set')}")
    print(f"DATABASE_URL: {os.environ.get('DATABASE_URL', 'Not set')}")
    
    # Try to make a request to production to see if it's working
    try:
        response = requests.get('https://Vision-lms-env.eba-zuggec2g.us-east-1.elasticbeanstalk.com/', timeout=10)
        print(f"Production site status: {response.status_code}")
        if response.status_code == 200:
            print("✅ Production site is accessible")
        else:
            print("❌ Production site returned error")
    except Exception as e:
        print(f"❌ Cannot reach production site: {e}")

if __name__ == '__main__':
    check_production_config()