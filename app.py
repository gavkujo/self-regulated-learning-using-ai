import json
import os
import re
import random
import hashlib
import boto3
import markdown
from botocore.exceptions import ClientError
from datetime import datetime
from flask import Flask, render_template, request, redirect, url_for, session, jsonify, flash, Markup
from werkzeug.security import generate_password_hash, check_password_hash
from functools import wraps

# Initialize Flask app
app = Flask(__name__)
app.secret_key = os.environ.get('SECRET_KEY', os.urandom(24))  # For session management
app.config['SESSION_TYPE'] = 'filesystem'
app.config['SESSION_PERMANENT'] = True
app.config['PERMANENT_SESSION_LIFETIME'] = 86400  # 24 hours

# Add markdown filter
@app.template_filter('markdown')
def render_markdown(text):
    """Render markdown text to HTML."""
    if text is None:
        return ""
    return Markup(markdown.markdown(text, extensions=['fenced_code', 'tables']))

# AWS Bedrock Client
class BedrockClient:
    """Client for interacting with AWS Bedrock API for AI model inference."""
    
    def __init__(self):
        """Initialize the Bedrock client with the appropriate region."""
        self.bedrock = boto3.client('bedrock-runtime', region_name='us-east-1')

    def invoke_model(self, user_message, system_prompt=None, history=None, model_id="anthropic.claude-3-sonnet-20240229-v1:0"):
        """
        Invoke the AI model with the given message and context.
        
        Args:
            user_message (str): The user's message to send to the model
            system_prompt (str, optional): System instructions for the model
            history (list, optional): Previous conversation history
            model_id (str, optional): The model ID to use
            
        Returns:
            str or None: The model's response text, or None if an error occurred
        """
        # Construct full prompt
        full_prompt = ""
        
        if system_prompt:
            full_prompt += system_prompt.strip() + "\n\n"

        if history:
            for turn in history:
                role = turn["role"].capitalize()
                full_prompt += f"{role}: {turn['content'].strip()}\n\n"

        full_prompt += f"User: {user_message.strip()}\n\nAssistant:"

        body = json.dumps({
            "anthropic_version": "bedrock-2023-05-31",
            "max_tokens": 2048,
            "messages": [
                {"role": "user", "content": full_prompt}
            ]
        })

        try:
            response = self.bedrock.invoke_model(
                body=body,
                modelId=model_id
            )
            response_body = response['body'].read()
            return json.loads(response_body)['content'][0]['text']
        except ClientError as e:  # More specific exception first
            error_code = e.response['Error']['Code']
            if error_code == 'ThrottlingException':
                return "API overloaded. Please wait 10 seconds and try again"
            else:
                return f"AWS Error ({error_code}): {e.response['Error']['Message']}"
        except Exception as e:  # Generic exception last
            return f"Unexpected error: {str(e)}"

# Initialize Bedrock client
bedrock = BedrockClient()

# User Data Manager
class UserDataManager:
    """Manages user data including authentication, storage, and retrieval."""
    
    def __init__(self):
        """Initialize the user data manager and create the data directory if it doesn't exist."""
        self.data_dir = "user_data"
        os.makedirs(self.data_dir, exist_ok=True)
    
    def hash_password(self, password, salt=None):
        """
        Hash a password using PBKDF2 with SHA-256.
        
        Args:
            password (str): The password to hash
            salt (bytes, optional): Salt to use for hashing. If None, a new salt is generated.
            
        Returns:
            bytes: The salt + hashed password
        """
        if salt is None:
            salt = os.urandom(32)  # 32 bytes of random data
        
        # Use SHA-256 for hashing
        key = hashlib.pbkdf2_hmac(
            'sha256',
            password.encode('utf-8'),
            salt,
            100000  # Number of iterations
        )
        
        return salt + key  # Store salt with the key
    
    def verify_password(self, stored_password_bytes, provided_password):
        """
        Verify a password against its stored hash.
        
        Args:
            stored_password_bytes (bytes): The stored salt + hashed password
            provided_password (str): The password to verify
            
        Returns:
            bool: True if the password matches, False otherwise
        """
        salt = stored_password_bytes[:32]  # First 32 bytes are salt
        stored_key = stored_password_bytes[32:]
        
        # Hash the provided password with the same salt
        key = hashlib.pbkdf2_hmac(
            'sha256',
            provided_password.encode('utf-8'),
            salt,
            100000
        )
        
        # Compare the keys
        return key == stored_key
    
    def register_user(self, username, password):
        """
        Register a new user with username and password.
        
        Args:
            username (str): The username to register
            password (str): The password to register
            
        Returns:
            bool: True if registration was successful, False otherwise
            str: Error message if registration failed
        """
        # Validate username format
        if not re.match(r'^[a-zA-Z0-9_-]+$', username):
            return False, "Invalid username! Use only letters, numbers, underscores, and hyphens."
        
        user_file = os.path.join(self.data_dir, f"{username}.json")
        if os.path.exists(user_file):
            return False, "Username already exists!"
        
        # Hash the password
        hashed_password = self.hash_password(password)
        
        user_data = {
            "username": username,
            "password": hashed_password.hex(),  # Store as hex string
            "courses": {},
            "registered_courses": []  # List of course IDs the user is registered for
        }
        
        try:
            with open(user_file, 'w') as f:
                json.dump(user_data, f, indent=2)
            
            return True, f"User {username} created successfully!"
        except Exception as e:
            return False, f"Error creating user: {str(e)}"
    
    def login(self, username, password):
        """
        Log in a user with username and password.
        
        Args:
            username (str): The username to log in
            password (str): The password to log in
            
        Returns:
            bool: True if login was successful, False otherwise
            str: Error message if login failed
        """
        user_file = os.path.join(self.data_dir, f"{username}.json")
        if not os.path.exists(user_file):
            return False, "User not found!"
        
        try:
            with open(user_file, 'r') as f:
                user_data = json.load(f)
            
            # Convert hex string back to bytes
            stored_password = bytes.fromhex(user_data['password'])
            
            if not self.verify_password(stored_password, password):
                return False, "Incorrect password!"
            
            return True, f"Welcome back, {username}!"
        except Exception as e:
            return False, f"Error during login: {str(e)}"
    
    def get_user_data(self, username):
        """
        Get the user's data.
        
        Args:
            username (str): The username to get data for
            
        Returns:
            dict or None: The user's data, or None if no user is logged in
        """
        try:
            user_file = os.path.join(self.data_dir, f"{username}.json")
            with open(user_file, 'r') as f:
                return json.load(f)
        except Exception as e:
            print(f"Error reading user data: {str(e)}")
            return None
    
    def save_user_data(self, username, data):
        """
        Save the user's data.
        
        Args:
            username (str): The username to save data for
            data (dict): The user data to save
        """
        # Validate username format for security
        if not re.match(r'^[a-zA-Z0-9_-]+$', username):
            return False, "Invalid username format!"
        
        try:
            user_file = os.path.join(self.data_dir, f"{username}.json")
            with open(user_file, 'w') as f:
                json.dump(data, f, indent=2)
            return True, "Data saved successfully"
        except Exception as e:
            return False, f"Error saving user data: {str(e)}"
    
    def get_course(self, username, course_id):
        """
        Get a course from the user's data.
        
        Args:
            username (str): The username to get course for
            course_id (str): The ID of the course to get
            
        Returns:
            dict: The course data, or a new empty course if it doesn't exist
        """
        data = self.get_user_data(username)
        if not data:
            return {
                "journal": {"forethought": [], "performance": [], "reflection": []},
                "analytics": {"scores": []},
                "progress": 0,
                "predicted_grade": "",
                "attention_data": {},
                "swot": ""
            }
        
        return data['courses'].get(course_id, {
            "journal": {"forethought": [], "performance": [], "reflection": []},
            "analytics": {"scores": []},
            "progress": 0,
            "predicted_grade": "",
            "attention_data": {},
            "swot": ""
        })
    
    def save_course(self, username, course_id, course_data):
        """
        Save a course to the user's data.
        
        Args:
            username (str): The username to save course for
            course_id (str): The ID of the course to save
            course_data (dict): The course data to save
        """
        data = self.get_user_data(username)
        if not data:
            return False, "User data not found"
        
        data['courses'][course_id] = course_data
        return self.save_user_data(username, data)

# Initialize Data Manager
data_manager = UserDataManager()

# Course Management
class CourseManager:
    """Manages course information and access."""
    
    def __init__(self):
        """Initialize by loading courses from JSON files."""
        self.courses = {}
        self.load_courses()
    
    def load_courses(self):
        """
        Load course data from JSON files in the courses directory.
        
        Each course file should be named with the course ID (e.g., MATH101.json).
        """
        courses_dir = "courses"
        
        try:
            # Get all JSON files in the courses directory
            course_files = [f for f in os.listdir(courses_dir) if f.endswith('.json')]
            
            for file_name in course_files:
                course_id = file_name.split('.')[0]  # Remove .json extension to get course ID
                file_path = os.path.join(courses_dir, file_name)
                
                try:
                    with open(file_path, 'r') as f:
                        course_data = json.load(f)
                        self.courses[course_id] = course_data
                        print(f"Loaded course: {course_data.get('title', course_id)}")
                except Exception as e:
                    print(f"Error loading course {course_id}: {str(e)}")
                    
            if not self.courses:
                print("Warning: No course files found in the courses directory")
                
        except Exception as e:
            print(f"Error accessing courses directory: {str(e)}")
    
    def get_course_ids(self):
        """
        Get a list of all course IDs.
        
        Returns:
            list: List of course IDs
        """
        return list(self.courses.keys())
    
    def get_course_info(self, course_id):
        """
        Get information about a specific course.
        
        Args:
            course_id (str): The ID of the course to get
            
        Returns:
            dict or None: The course information, or None if the course doesn't exist
        """
        course_data = self.courses.get(course_id, None)
        if not course_data:
            return None
            
        # Convert from the new JSON structure to the format expected by the application
        course_info = {
            "name": course_data.get("title", ""),
            "syllabus": course_data.get("description", ""),
            "professor": course_data.get("instructor", ""),
            "resources": [],  # Will be populated if needed
            "topics": [],     # Will be populated from the topics array
            "quizzes": []     # Will be populated from the quizzes in topics
        }
        
        # Extract topics
        for topic in course_data.get("topics", []):
            course_info["topics"].append(topic.get("title", ""))
            
            # Extract quiz questions if available
            quiz = topic.get("quiz")
            if quiz and "questions" in quiz:
                for q in quiz.get("questions", []):
                    question = {
                        "question": q.get("question", ""),
                        "options": q.get("options", []),
                        "answer": q.get("correctAnswer", 0)
                    }
                    course_info["quizzes"].append(question)
        
        return course_info
    
    def get_raw_course(self, course_id):
        """
        Get the raw course data.
        
        Args:
            course_id (str): The ID of the course to get
            
        Returns:
            dict or None: The raw course data, or None if the course doesn't exist
        """
        return self.courses.get(course_id, None)

# Initialize Course Manager
course_manager = CourseManager()

# Chatbot System
class ChatbotSystem:
    """Manages AI-powered chatbots for academic support and SRL coaching."""
    
    def __init__(self, bedrock_client):
        """
        Initialize the chatbot system.
        
        Args:
            bedrock_client (BedrockClient): The Bedrock client for AI capabilities
        """
        self.bedrock = bedrock_client
        self.chat_history = {}

    def update_chat_history(self, user_id, course_id, chatbot_type, user_msg, bot_msg):
        """
        Update the chat history.
        
        Args:
            user_id (str): The user ID
            course_id (str): The course ID
            chatbot_type (str): The type of chatbot
            user_msg (str): The user's message
            bot_msg (str): The bot's response
        """
        key = (user_id, course_id, chatbot_type)
        if key not in self.chat_history:
            self.chat_history[key] = []
        self.chat_history[key].append({"user": user_msg, "assistant": bot_msg})
        self.chat_history[key] = self.chat_history[key][-6:]  # Keep only last 6 messages
        return self.chat_history[key]

    def get_chat_messages(self, user_id, course_id, chatbot_type):
        """
        Get the chat history in a format suitable for the AI model.
        
        Args:
            user_id (str): The user ID
            course_id (str): The course ID
            chatbot_type (str): The type of chatbot
            
        Returns:
            list: The chat history
        """
        key = (user_id, course_id, chatbot_type)
        history = self.chat_history.get(key, [])
        messages = []
        for exchange in history:
            messages.append({"role": "user", "content": exchange["user"]})
            messages.append({"role": "assistant", "content": exchange["assistant"]})
        return messages, history

    def academic_chat(self, user_id, course_id, message):
        """
        Handle academic support chat.
        
        Args:
            user_id (str): The user ID
            course_id (str): The course ID
            message (str): The user's message
            
        Returns:
            str: The chatbot's response
        """
        course = course_manager.get_course_info(course_id)
        if not course:
            return "Course not found"
            
        system_prompt = f"""
        You are a university tutor for {course['name']}. Help students by:
        1. Providing step-by-step explanations
        2. Relating concepts to course materials
        3. Asking guiding questions
        4. Maintaining academic accuracy

        Course Syllabus: {course['syllabus']}
        Available Resources: {', '.join(course['resources'])}
        """
        messages, _ = self.get_chat_messages(user_id, course_id, "academic")
        response = self.bedrock.invoke_model(
            user_message=message,
            system_prompt=system_prompt,
            history=messages
        )
        history = self.update_chat_history(user_id, course_id, "academic", message, response)
        return response, history

    def srl_coach_chat(self, user_id, course_id, message):
        """
        Handle SRL coaching chat.
        
        Args:
            user_id (str): The user ID
            course_id (str): The course ID
            message (str): The user's message
            
        Returns:
            str: The chatbot's response
        """
        user_data = data_manager.get_user_data(user_id)
        course_data = user_data['courses'].get(course_id, {})
        journal_data = course_data.get('journal', {})

        # Handle empty journal entries
        last_forethought = journal_data.get("forethought", [])
        last_reflection = journal_data.get("reflection", [])

        recent_goal = last_forethought[-1]['text'] if last_forethought else "No recent goals found."
        last_reflection_text = last_reflection[-1]['text'] if last_reflection else "No reflection available."
        gss_rating = last_forethought[-1]['rating'] if last_forethought else 'N/A'
        rds_rating = last_reflection[-1]['rating'] if last_reflection else 'N/A'

        course_info = course_manager.get_course_info(course_id)
        if not course_info:
            return "Course information not available"

        # Get course topics
        topics = course_info.get('topics', [])
        topics_str = "\n".join([f"- {topic}" for topic in topics])
        
        system_prompt = f"""
        You are a Self-Regulated Learning (SRL) coach based on Zimmerman's model. 
        Your role is to help the student reflect on their learning habits, improve study strategies, and stay motivated.

        Context:
        - Course: {course_info['name']}
        - Syllabus: {course_info['syllabus']}
        - Instructor: {course_info.get('professor', 'Unknown')}
        - Course Topics ({len(topics)} topics):
        {topics_str}
        - Recent Goal: "{recent_goal}"
        - Last Reflection: "{last_reflection_text}"
        - GSS Rating: {gss_rating}
        - RDS Rating: {rds_rating}
        - Progress: {course_data.get('progress', 0)}%

        Guidelines:
        1. Ask probing questions to encourage self-reflection
        2. Connect to learning goals and course topics
        3. Suggest evidence-based techniques specific to the course content
        4. Maintain supportive, conversational tone
        5. Reference specific topics from the course when relevant
        """

        messages, _ = self.get_chat_messages(user_id, course_id, "srl")
        response = self.bedrock.invoke_model(
            user_message=message,
            system_prompt=system_prompt,
            history=messages
        )
        history = self.update_chat_history(user_id, course_id, "srl", message, response)
        return response, history

# Initialize Chatbot System
chatbot_system = ChatbotSystem(bedrock)

# Journal Management
class JournalManager:
    """Manages journal entries for self-regulated learning."""
    
    def __init__(self, bedrock_client):
        """
        Initialize the journal manager.
        
        Args:
            bedrock_client (BedrockClient): The Bedrock client for AI capabilities
        """
        self.bedrock = bedrock_client
        self.journal_types = ["forethought", "performance", "reflection"]
    
    def rate_entry(self, entry, journal_type):
        """
        Rate a journal entry using AI.
        
        Args:
            entry (str): The journal entry text
            journal_type (str): The type of journal entry
            
        Returns:
            tuple: (rating, suggestion)
        """
        rating_criteria = {
            "forethought": "Goal Specificity (GSS) on scale 1-10",
            "performance": "Action-Oriented Clarity on scale 1-10",
            "reflection": "Reflection Depth (RDS) on scale 1-10"
        }
        
        prompt = f"""
        Rate this {journal_type} journal entry for a student:
        Rating Criteria: {rating_criteria[journal_type]}
        Provide ONLY the numeric rating followed by one improvement suggestion.
        
        Format: "Rating: X\nSuggestion: ..."
        
        Entry: "{entry}"
        """
        
        response = self.bedrock.invoke_model(prompt)
        if not response:
            return 5, "No suggestion available due to AI error."
        
        match = re.search(r"Rating:\s*(\d+)", response)
        if not match:
            rating = 5
            suggestion = "No suggestion available"
        else: 
            rating = int(match.group(1)) if match else 5 
            suggestion = response.split("Suggestion:")[-1].strip() if "Suggestion:" in response else ""
        return rating, suggestion

    def create_new_entry(self, username, course_id, journal_type, entry_text):
        """
        Create a new journal entry.
        
        Args:
            username (str): The username
            course_id (str): The course ID
            journal_type (str): The type of journal entry
            entry_text (str): The journal entry text
            
        Returns:
            dict: The created journal entry
        """
        course_data = data_manager.get_course(username, course_id)
        
        rating, suggestion = self.rate_entry(entry_text, journal_type)
        
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M")
        journal_entry = {
            "text": entry_text,
            "rating": rating,
            "suggestion": suggestion,
            "timestamp": timestamp
        }
        
        if 'journal' not in course_data:
            course_data['journal'] = {}
        if journal_type not in course_data['journal']:
            course_data['journal'][journal_type] = []
            
        course_data['journal'][journal_type].append(journal_entry)
        data_manager.save_course(username, course_id, course_data)
        
        return journal_entry

    def get_entries(self, username, course_id, journal_type):
        """
        Get journal entries.
        
        Args:
            username (str): The username
            course_id (str): The course ID
            journal_type (str): The type of journal entries to get
            
        Returns:
            list: The journal entries
        """
        course_data = data_manager.get_course(username, course_id)
        return course_data.get('journal', {}).get(journal_type, [])

# Initialize Journal Manager
journal_manager = JournalManager(bedrock)

# Quiz System
class QuizSystem:
    """Manages quizzes, including AI-generated ones."""
    
    def __init__(self, bedrock_client):
        """
        Initialize the quiz system.
        
        Args:
            bedrock_client (BedrockClient): The Bedrock client for AI capabilities
        """
        self.bedrock = bedrock_client
    
    def generate_ai_quiz(self, course_id, topic=None, num_questions=5):
        """
        Generate an AI quiz.
        
        Args:
            course_id (str): The course ID
            topic (str, optional): The topic for the quiz
            num_questions (int, optional): The number of questions to generate
            
        Returns:
            list or None: The generated questions, or None if generation failed
        """
        course = course_manager.get_course_info(course_id)
        if not course:
            return None
            
        prompt = f"""
        You are an expert question generator.

        Generate {num_questions} multiple-choice questions (MCQs) on the topic: "{topic or course['syllabus']}" from the course "{course['name']}".

        Each question must be in JSON format:
        [
        {{
            "question": "...",
            "options": ["A", "B", "C", "D"],
            "answer": 0  # correct option index (0 to 3)
        }},
        ...
        ]

        Only return valid JSON — no markdown, no explanations, no intro/outro text.
        """
        
        response = self.bedrock.invoke_model(prompt)
        
        if not response:
            return None
            
        try:
            # Extract JSON block (prefer codeblock, fallback to full list)
            json_match = re.search(r'```json\s*(.*?)```', response, re.DOTALL)
            if json_match:
                raw = json_match.group(1).strip()
            else:
                # Try to find anything that looks like a JSON array
                raw = re.search(r'\[\s*\{.*\}\s*\]', response, re.DOTALL)
                if raw:
                    raw = raw.group(0)
                else:
                    raise ValueError("Could not find JSON array in response")

            # Clean up common Claude formatting messes
            raw = re.sub(r'\n\s+', ' ', raw)  # collapse line breaks with indentation
            raw = re.sub(r'(?<!\\)"\s*\n\s*"', '', raw)  # kill accidental quote breaks

            # Try loading JSON
            questions = json.loads(raw)

            if not isinstance(questions, list):
                raise ValueError("Response is not a list")
                
            # Validate each question has the required fields
            for i, q in enumerate(questions):
                if not all(key in q for key in ["question", "options", "answer"]):
                    raise ValueError(f"Question {i+1} is missing required fields")
                if not isinstance(q["options"], list):
                    raise ValueError(f"Options for question {i+1} is not a list")
                if not isinstance(q["answer"], int):
                    # Try to convert to int if possible
                    try:
                        q["answer"] = int(q["answer"])
                    except:
                        raise ValueError(f"Answer for question {i+1} is not an integer")

            return questions
        except Exception as e:
            print(f"Failed to parse quiz questions: {e}")
            return None

    def take_quiz(self, username, course_id, questions, topic=None):
        """
        Take a quiz and save the results.
        
        Args:
            username (str): The username
            course_id (str): The course ID
            questions (list): The questions for the quiz
            topic (str, optional): The topic for the quiz
            
        Returns:
            dict: The quiz results
        """
        course = course_manager.get_course_info(course_id)
        if not course:
            return {"error": "Course not found"}
            
        # Get user course data
        course_data = data_manager.get_course(username, course_id)
        
        # Initialize analytics if it doesn't exist
        if 'analytics' not in course_data:
            course_data['analytics'] = {}
        if 'scores' not in course_data['analytics']:
            course_data['analytics']['scores'] = []
        
        # Save the quiz score
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M")
        score_entry = {
            "timestamp": timestamp,
            "course_id": course_id,
            "course_name": course['name'],
            "score": 0,  # Will be updated with actual score
            "total": len(questions),
            "percentage": 0,  # Will be updated with actual percentage
            "topic": topic or "General"
        }
        
        # Add to user data
        course_data['analytics']['scores'].append(score_entry)
        data_manager.save_course(username, course_id, course_data)
        
        return {
            "course_id": course_id,
            "course_name": course['name'],
            "questions": questions,
            "topic": topic or "General",
            "timestamp": timestamp
        }
    
    def save_quiz_results(self, username, course_id, timestamp, score, total):
        """
        Save quiz results.
        
        Args:
            username (str): The username
            course_id (str): The course ID
            timestamp (str): The timestamp of the quiz
            score (int): The score achieved
            total (int): The total possible score
            
        Returns:
            bool: True if successful, False otherwise
        """
        # Get user course data
        course_data = data_manager.get_course(username, course_id)
        
        # Find the quiz entry by timestamp
        for entry in course_data.get('analytics', {}).get('scores', []):
            if entry.get('timestamp') == timestamp:
                # Update the score
                entry['score'] = score
                entry['percentage'] = (score / total) * 100 if total > 0 else 0
                data_manager.save_course(username, course_id, course_data)
                return True
        
        return False

# Initialize Quiz System
quiz_system = QuizSystem(bedrock)

# Dashboard System
class Dashboard:
    """Manages analytics and dashboard for student progress."""
    
    def __init__(self, bedrock_client):
        """
        Initialize the dashboard system.
        
        Args:
            bedrock_client (BedrockClient): The Bedrock client for AI capabilities
        """
        self.bedrock = bedrock_client
    
    def generate_swot(self, username, course_id):
        """
        Generate a SWOT analysis for a course.
        
        Args:
            username (str): The username
            course_id (str): The course ID
            
        Returns:
            str: The SWOT analysis
        """
        course = course_manager.get_course_info(course_id)
        if not course:
            return "Course information not available"
            
        # Get user course data
        course_data = data_manager.get_course(username, course_id)
            
        # Extract data for analysis
        journal_data = course_data.get('journal', {})
        scores = course_data.get('analytics', {}).get('scores', [])
        
        # Calculate metrics
        avg_score = sum(s.get('percentage', 0) for s in scores) / len(scores) if scores else 0
        recent_scores = scores[-3:] if len(scores) >= 3 else scores
        recent_avg = sum(s.get('percentage', 0) for s in recent_scores) / len(recent_scores) if recent_scores else 0
        trend = "improving" if recent_avg > avg_score else "declining" if recent_avg < avg_score else "stable"
        
        # Get journal metrics
        forethought_entries = len(journal_data.get('forethought', []))
        reflection_entries = len(journal_data.get('reflection', []))
        
        # Prepare prompt for AI
        prompt = f"""
        Generate a concise SWOT (Strengths, Weaknesses, Opportunities, Threats) analysis for a student in the course "{course['name']}".
        
        Context:
        - Course: {course['name']} ({course['syllabus']})
        - Average Quiz Score: {avg_score:.1f}%
        - Score Trend: {trend}
        - Journal Entries: {forethought_entries} planning, {reflection_entries} reflection entries
        - Progress: {course_data.get('progress', 0)}%
        
        Format your response with clear sections for Strengths, Weaknesses, Opportunities, and Threats.
        Keep it concise and actionable, focusing on learning strategies.
        """
        
        response = self.bedrock.invoke_model(prompt)
        if not response:
            return "Unable to generate SWOT analysis at this time."
            
        return response
    
    def get_overall_analytics(self, username):
        """
        Get overall analytics across all courses.
        
        Args:
            username (str): The username
            
        Returns:
            dict: The overall analytics
        """
        user_data = data_manager.get_user_data(username)
        if not user_data:
            return None
            
        # Collect all quiz scores across courses
        all_scores = []
        for course_id, course_data in user_data.get('courses', {}).items():
            scores = course_data.get('analytics', {}).get('scores', [])
            all_scores.extend(scores)
        
        # Sort by timestamp (most recent first)
        all_scores.sort(key=lambda x: x.get('timestamp', ''), reverse=True)
        
        # Calculate engagement metrics
        total_quizzes = len(all_scores)
        
        # Count journal entries
        journal_entries = 0
        reflection_depth_total = 0
        reflection_entries = 0
        goal_specificity_total = 0
        forethought_entries = 0
        
        # Time metrics
        total_time_spent = 0
        total_pages_viewed = 0
        total_topics_completed = 0
        
        for course_id, course_data in user_data.get('courses', {}).items():
            # Journal metrics
            journal_data = course_data.get('journal', {})
            
            # Count entries
            for entry_type, entries in journal_data.items():
                journal_entries += len(entries)
                
                # Calculate average ratings
                if entry_type == 'reflection':
                    for entry in entries:
                        reflection_depth_total += entry.get('rating', 0)
                        reflection_entries += 1
                elif entry_type == 'forethought':
                    for entry in entries:
                        goal_specificity_total += entry.get('rating', 0)
                        forethought_entries += 1
            
            # Time metrics
            learning_data = course_data.get('learning', {})
            time_metrics = course_data.get('time_metrics', {})
            
            # Add time spent
            total_time_spent += time_metrics.get('total_time_seconds', 0)
            
            # Count pages and topics
            total_pages_viewed += len(learning_data.get('completed_pages', []))
            total_topics_completed += len(learning_data.get('completed_topics', []))
        
        # Calculate average ratings
        reflection_depth_score = reflection_depth_total / reflection_entries if reflection_entries > 0 else 0
        goal_specificity_score = goal_specificity_total / forethought_entries if forethought_entries > 0 else 0
        
        # Calculate time metrics
        avg_time_per_page = total_time_spent / total_pages_viewed if total_pages_viewed > 0 else 0
        avg_time_per_topic = total_time_spent / total_topics_completed if total_topics_completed > 0 else 0
        
        # Calculate overall engagement grade (scale 0-100)
        engagement_components = []
        
        # Quiz engagement (0-25 points)
        quiz_engagement = min(total_quizzes * 5, 25)  # 5 points per quiz, max 25
        engagement_components.append(quiz_engagement)
        
        # Journal engagement (0-25 points)
        journal_engagement = min(journal_entries * 2.5, 25)  # 2.5 points per entry, max 25
        engagement_components.append(journal_engagement)
        
        # Time engagement (0-25 points)
        # Base on total time spent (1 point per 10 minutes, max 25)
        time_engagement = min(total_time_spent / 600, 25)
        engagement_components.append(time_engagement)
        
        # Content coverage (0-25 points)
        # Based on pages viewed and topics completed
        content_coverage = min((total_pages_viewed + total_topics_completed * 3) / 2, 25)
        engagement_components.append(content_coverage)
        
        # Calculate overall grade
        overall_engagement = sum(engagement_components)
        
        # Determine letter grade
        letter_grade = "F"
        if overall_engagement >= 90:
            letter_grade = "A"
        elif overall_engagement >= 80:
            letter_grade = "B"
        elif overall_engagement >= 70:
            letter_grade = "C"
        elif overall_engagement >= 60:
            letter_grade = "D"
        
        # Calculate overall quiz grade
        total_points = 0
        total_possible = 0
        for score in all_scores:
            total_points += score.get('score', 0)
            total_possible += score.get('total', 0)
        
        overall_quiz_percentage = (total_points / total_possible * 100) if total_possible > 0 else 0
        
        # Determine quiz letter grade
        quiz_letter_grade = "F"
        if overall_quiz_percentage >= 90:
            quiz_letter_grade = "A"
        elif overall_quiz_percentage >= 80:
            quiz_letter_grade = "B"
        elif overall_quiz_percentage >= 70:
            quiz_letter_grade = "C"
        elif overall_quiz_percentage >= 60:
            quiz_letter_grade = "D"
        
        # Predict overall grade based on quiz performance and engagement
        # Weight: 70% quiz performance, 30% engagement
        predicted_percentage = (overall_quiz_percentage * 0.7) + (overall_engagement * 0.3)
        
        # Determine predicted letter grade
        predicted_letter_grade = "F"
        if predicted_percentage >= 90:
            predicted_letter_grade = "A"
        elif predicted_percentage >= 80:
            predicted_letter_grade = "B"
        elif predicted_percentage >= 70:
            predicted_letter_grade = "C"
        elif predicted_percentage >= 60:
            predicted_letter_grade = "D"
        
        # Prepare the analytics data
        analytics = {
            "engagement": {
                "total_quizzes": total_quizzes,
                "journal_entries": journal_entries,
                "total_time_spent": total_time_spent,
                "pages_viewed": total_pages_viewed,
                "topics_completed": total_topics_completed,
                "avg_time_per_page": avg_time_per_page,
                "avg_time_per_topic": avg_time_per_topic,
                "reflection_depth_score": reflection_depth_score,
                "goal_specificity_score": goal_specificity_score,
                "overall_engagement": overall_engagement,
                "letter_grade": letter_grade,
                "components": {
                    "quiz_engagement": quiz_engagement,
                    "journal_engagement": journal_engagement,
                    "time_engagement": time_engagement,
                    "content_coverage": content_coverage
                }
            },
            "quiz": {
                "total_questions": total_possible,
                "correct_answers": total_points,
                "percentage": overall_quiz_percentage,
                "letter_grade": quiz_letter_grade
            },
            "predicted": {
                "percentage": predicted_percentage,
                "letter_grade": predicted_letter_grade
            },
            "recent_quizzes": all_scores[:10]  # Top 10 most recent quizzes
        }
        
        return analytics
    
    def get_recent_activity(self, username):
        """
        Get recent activity across all courses.
        
        Args:
            username (str): The username
            
        Returns:
            list: The recent activity
        """
        user_data = data_manager.get_user_data(username)
        if not user_data:
            return []
            
        # Collect all activities with timestamps
        activities = []
        
        # Add quiz activities
        for course_id, course_data in user_data.get('courses', {}).items():
            course = course_manager.get_course_info(course_id)
            course_name = course['name'] if course else course_id
            
            # Add quiz scores
            for score in course_data.get('analytics', {}).get('scores', []):
                activities.append({
                    'timestamp': score.get('timestamp', ''),
                    'type': 'Quiz',
                    'course': course_name,
                    'details': f"Completed quiz on {score.get('topic', 'General')} with score {score.get('percentage', 0):.1f}%"
                })
            
            # Add journal entries
            for journal_type, entries in course_data.get('journal', {}).items():
                for entry in entries:
                    activities.append({
                        'timestamp': entry.get('timestamp', ''),
                        'type': f"{journal_type.capitalize()} Journal",
                        'course': course_name,
                        'details': f"Created entry with rating {entry.get('rating', 0)}/10"
                    })
            
            # Add topic completions
            learning_data = course_data.get('learning', {})
            topic_completions = learning_data.get('topic_completions', [])
            
            for completion in topic_completions:
                topic_id = completion.get('topic_id')
                timestamp = completion.get('timestamp')
                
                # Find the topic title
                topic_title = "Unknown Topic"
                course_content = learning_system.get_course_content(course_id)
                if course_content:
                    for topic in course_content.get('topics', []):
                        if topic['id'] == topic_id:
                            topic_title = topic.get('title', 'Unknown Topic')
                            break
                
                activities.append({
                    'timestamp': timestamp,
                    'type': 'Topic Completion',
                    'course': course_name,
                    'details': f"Completed topic: {topic_title}"
                })
        
        # Sort by timestamp (most recent first)
        activities.sort(key=lambda x: x['timestamp'], reverse=True)
        
        # Return top 5 activities
        return activities[:5]

# Initialize Dashboard
dashboard_manager = Dashboard(bedrock)

# Learning System
class LearningSystem:
    """Manages learning content and progress tracking."""
    
    def get_course_content(self, course_id):
        """
        Get course content.
        
        Args:
            course_id (str): The course ID
            
        Returns:
            dict: The course content
        """
        # Get the original course data (not the converted version)
        original_course_data = course_manager.get_raw_course(course_id)
        if not original_course_data:
            return None
        
        return original_course_data
    
    def get_learning_progress(self, username, course_id):
        """
        Get learning progress.
        
        Args:
            username (str): The username
            course_id (str): The course ID
            
        Returns:
            dict: The learning progress
        """
        # Get user course data
        course_data = data_manager.get_course(username, course_id)
        
        # Initialize learning data if it doesn't exist
        if 'learning' not in course_data:
            course_data['learning'] = {
                'completed_topics': [],
                'completed_pages': [],
                'time_spent': {},
                'last_position': {'topic_idx': 0, 'page_idx': 0}
            }
        
        return course_data.get('learning', {})
    
    def mark_page_completed(self, username, course_id, topic_id, page_id, duration_seconds):
        """
        Mark a page as completed.
        
        Args:
            username (str): The username
            course_id (str): The course ID
            topic_id (str): The topic ID
            page_id (str): The page ID
            duration_seconds (int): The time spent on the page in seconds
            
        Returns:
            bool: True if successful, False otherwise
        """
        # Get user course data
        course_data = data_manager.get_course(username, course_id)
        
        # Initialize learning data if it doesn't exist
        if 'learning' not in course_data:
            course_data['learning'] = {
                'completed_topics': [],
                'completed_pages': [],
                'time_spent': {},
                'last_position': {'topic_idx': 0, 'page_idx': 0}
            }
        
        learning_data = course_data['learning']
        
        # Create page key
        page_key = f"{topic_id}:{page_id}"
        
        # Update time spent
        if page_key not in learning_data['time_spent']:
            learning_data['time_spent'][page_key] = 0
        learning_data['time_spent'][page_key] += duration_seconds
        
        # Mark page as completed if not already
        if page_key not in learning_data['completed_pages']:
            learning_data['completed_pages'].append(page_key)
        
        # Save course data
        data_manager.save_course(username, course_id, course_data)
        
        return True
    
    def mark_topic_completed(self, username, course_id, topic_id):
        """
        Mark a topic as completed.
        
        Args:
            username (str): The username
            course_id (str): The course ID
            topic_id (str): The topic ID
            
        Returns:
            bool: True if successful, False otherwise
        """
        # Get user course data
        course_data = data_manager.get_course(username, course_id)
        
        # Initialize learning data if it doesn't exist
        if 'learning' not in course_data:
            course_data['learning'] = {
                'completed_topics': [],
                'completed_pages': [],
                'topic_completions': [],
                'time_spent': {},
                'last_position': {'topic_idx': 0, 'page_idx': 0}
            }
        
        learning_data = course_data['learning']
        
        # Initialize topic_completions if it doesn't exist
        if 'topic_completions' not in learning_data:
            learning_data['topic_completions'] = []
        
        # Mark topic as completed if not already
        if topic_id not in learning_data['completed_topics']:
            learning_data['completed_topics'].append(topic_id)
            
            # Add completion record with timestamp
            timestamp = datetime.now().strftime("%Y-%m-%d %H:%M")
            learning_data['topic_completions'].append({
                'topic_id': topic_id,
                'timestamp': timestamp
            })
        
        # Save course data
        data_manager.save_course(username, course_id, course_data)
        
        return True
    
    def update_progress(self, username, course_id):
        """
        Update course progress.
        
        Args:
            username (str): The username
            course_id (str): The course ID
            
        Returns:
            float: The progress percentage
        """
        # Get user course data
        course_data = data_manager.get_course(username, course_id)
        
        # Get course content
        course_content = self.get_course_content(course_id)
        if not course_content:
            return 0
        
        # Get learning data
        learning_data = course_data.get('learning', {})
        
        # Calculate total pages and topics
        total_topics = len(course_content.get('topics', []))
        total_pages = sum(len(topic.get('pages', [])) for topic in course_content.get('topics', []))
        
        # Get completed pages and topics
        completed_pages = len(learning_data.get('completed_pages', []))
        completed_topics = len(learning_data.get('completed_topics', []))
        
        # Calculate progress percentage with weighted formula
        # Pages contribute 70% and topics contribute 30% to overall progress
        page_progress = (completed_pages / total_pages) if total_pages > 0 else 0
        topic_progress = (completed_topics / total_topics) if total_topics > 0 else 0
        
        # Combined weighted progress
        progress_percentage = (page_progress * 0.7 + topic_progress * 0.3) * 100
        
        # Update progress in course data
        course_data['progress'] = progress_percentage
        
        # Calculate time metrics
        total_time = sum(learning_data.get('time_spent', {}).values())
        avg_time_per_page = total_time / completed_pages if completed_pages > 0 else 0
        avg_time_per_topic = total_time / completed_topics if completed_topics > 0 else 0
        
        # Store time metrics
        if 'time_metrics' not in course_data:
            course_data['time_metrics'] = {}
        
        course_data['time_metrics'].update({
            'total_time_seconds': total_time,
            'avg_time_per_page_seconds': avg_time_per_page,
            'avg_time_per_topic_seconds': avg_time_per_topic
        })
        
        # Save course data
        data_manager.save_course(username, course_id, course_data)
        
        return progress_percentage

# Initialize Learning System
learning_system = LearningSystem()

# Authentication decorator
def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'username' not in session:
            flash('Please log in to access this page', 'warning')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

# Routes
@app.route('/')
def index():
    """Home page."""
    return render_template('index.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    """Login page."""
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        
        success, message = data_manager.login(username, password)
        
        if success:
            session['username'] = username
            flash(message, 'success')
            return redirect(url_for('dashboard'))
        else:
            flash(message, 'danger')
    
    return render_template('login.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    """Registration page."""
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        confirm_password = request.form.get('confirm_password')
        
        if password != confirm_password:
            flash('Passwords do not match', 'danger')
            return render_template('register.html')
        
        success, message = data_manager.register_user(username, password)
        
        if success:
            flash(message, 'success')
            return redirect(url_for('login'))
        else:
            flash(message, 'danger')
    
    return render_template('register.html')

@app.route('/logout')
def logout():
    """Logout."""
    session.pop('username', None)
    flash('You have been logged out', 'success')
    return redirect(url_for('index'))

@app.route('/dashboard')
@login_required
def dashboard():
    """Dashboard page."""
    username = session['username']
    user_data = data_manager.get_user_data(username)
    
    # Get registered courses
    registered_courses = []
    for course_id in user_data.get('registered_courses', []):
        course = course_manager.get_course_info(course_id)
        if course:
            course_data = user_data['courses'].get(course_id, {})
            registered_courses.append({
                'id': course_id,
                'name': course['name'],
                'progress': course_data.get('progress', 0),
                'professor': course['professor']  # Changed from 'instructor' to 'professor' to match template
            })
    
    # Get recent activity
    recent_activity = dashboard_manager.get_recent_activity(username)
    
    # Calculate total activities (quizzes + journal entries)
    total_activities = 0
    for course_id, course_data in user_data.get('courses', {}).items():
        # Count quiz activities
        total_activities += len(course_data.get('analytics', {}).get('scores', []))
        
        # Count journal entries
        for journal_type, entries in course_data.get('journal', {}).items():
            total_activities += len(entries)
    
    return render_template('dashboard.html', 
                          username=username, 
                          courses=registered_courses, 
                          recent_activity=recent_activity,
                          total_activities=total_activities)

@app.route('/courses')
@login_required
def courses():
    """Courses page."""
    username = session['username']
    user_data = data_manager.get_user_data(username)
    
    # Get registered courses
    registered_courses = []
    for course_id in user_data.get('registered_courses', []):
        course = course_manager.get_course_info(course_id)
        if course:
            course_data = user_data['courses'].get(course_id, {})
            registered_courses.append({
                'id': course_id,
                'name': course['name'],
                'progress': course_data.get('progress', 0),
                'professor': course['professor'],  # Changed from 'instructor' to 'professor' to match template
                'description': course['syllabus']
            })
    
    # Get available courses
    all_courses = course_manager.get_course_ids()
    available_courses = []
    for course_id in all_courses:
        if course_id not in user_data.get('registered_courses', []):
            course = course_manager.get_course_info(course_id)
            if course:
                available_courses.append({
                    'id': course_id,
                    'name': course['name'],
                    'professor': course['professor'],  # Changed from 'instructor' to 'professor' to match template
                    'description': course['syllabus']
                })
    
    return render_template('courses.html', 
                          registered_courses=registered_courses, 
                          available_courses=available_courses)

@app.route('/course/<course_id>')
@login_required
def course_detail(course_id):
    """Course detail page."""
    username = session['username']
    course = course_manager.get_course_info(course_id)
    
    if not course:
        flash('Course not found', 'danger')
        return redirect(url_for('courses'))
    
    # Get user course data
    course_data = data_manager.get_course(username, course_id)
    
    return render_template('course_detail.html', 
                          course=course, 
                          course_data=course_data,
                          course_id=course_id)

@app.route('/course/<course_id>/learn')
@app.route('/course/<course_id>/learn/<topic_id>')
@login_required
def learn(course_id, topic_id=None):
    """Learning page."""
    username = session['username']
    
    # Validate course_id
    if not course_id:
        flash('Course ID is required', 'danger')
        return redirect(url_for('courses'))
        
    course_content = learning_system.get_course_content(course_id)
    
    if not course_content:
        flash('Course not found', 'danger')
        return redirect(url_for('courses'))
    
    # Add course_id to the course object for proper URL generation
    course_content['id'] = course_id
    
    # Get learning progress
    learning_progress = learning_system.get_learning_progress(username, course_id)
    
    # If topic_id is not provided, use the first topic
    if not topic_id and course_content.get('topics') and len(course_content.get('topics')) > 0:
        topic_id = course_content['topics'][0]['id']
    
    # Get the current topic
    current_topic = None
    if topic_id:
        for topic in course_content.get('topics', []):
            if topic['id'] == topic_id:
                current_topic = topic
                break
    
    return render_template('learn.html', 
                          course=course_content,
                          current_topic=current_topic,
                          topic_id=topic_id,
                          course_id=course_id,  # Explicitly pass course_id
                          progress=learning_progress)

@app.route('/course/<course_id>/journal')
@login_required
def journal(course_id):
    """Journal page."""
    username = session['username']
    course = course_manager.get_course_info(course_id)
    
    if not course:
        flash('Course not found', 'danger')
        return redirect(url_for('courses'))
    
    # Get journal entries
    forethought_entries = journal_manager.get_entries(username, course_id, 'forethought')
    performance_entries = journal_manager.get_entries(username, course_id, 'performance')
    reflection_entries = journal_manager.get_entries(username, course_id, 'reflection')
    
    return render_template('journal.html', 
                          course=course, 
                          course_id=course_id,
                          forethought_entries=forethought_entries,
                          performance_entries=performance_entries,
                          reflection_entries=reflection_entries)

@app.route('/course/<course_id>/quiz')
@login_required
def quiz(course_id):
    """Quiz page."""
    username = session['username']
    course = course_manager.get_course_info(course_id)
    
    if not course:
        flash('Course not found', 'danger')
        return redirect(url_for('courses'))
    
    # Get topics
    topics = course.get('topics', [])
    
    # Check if a quiz_id is provided in the URL
    quiz_id = request.args.get('quiz_id')
    quiz_started = False
    quiz_data = None
    
    if quiz_id:
        # Get user course data
        course_data = data_manager.get_course(username, course_id)
        
        # Find the quiz by timestamp/id
        for score_entry in course_data.get('analytics', {}).get('scores', []):
            if score_entry.get('timestamp') == quiz_id:
                # Found the quiz
                quiz_started = True
                
                # Prepare quiz data for the template
                quiz_data = {
                    'id': quiz_id,
                    'time_limit': 15,  # 15 minutes
                    'points': 100,
                    'questions': []
                }
                
                # Get the questions from the API response
                questions = []
                for question in score_entry.get('questions', []):
                    questions.append({
                        'text': question.get('question', ''),
                        'options': question.get('options', []),
                        'type': 'multiple_choice'
                    })
                
                quiz_data['questions'] = questions
                break
    
    return render_template('quiz.html', 
                          course=course, 
                          course_id=course_id,
                          topics=topics,
                          quiz_started=quiz_started,
                          quiz=quiz_data)

@app.route('/analytics')
@login_required
def analytics():
    """Analytics page."""
    username = session['username']
    
    # Get overall analytics
    analytics_data = dashboard_manager.get_overall_analytics(username)
    
    if not analytics_data:
        flash('No analytics data available', 'warning')
        return redirect(url_for('dashboard'))
    
    return render_template('analytics.html', 
                          analytics=analytics_data)

@app.route('/swot/<course_id>')
@login_required
def swot(course_id):
    """SWOT analysis page."""
    username = session['username']
    course = course_manager.get_course_info(course_id)
    
    if not course:
        flash('Course not found', 'danger')
        return redirect(url_for('courses'))
    
    # Get SWOT analysis
    swot_analysis = dashboard_manager.generate_swot(username, course_id)
    
    # Add course ID to the course object for proper URL generation
    course_with_id = dict(course)
    course_with_id['id'] = course_id
    
    # Format SWOT analysis for the template
    formatted_swot = {}
    if swot_analysis:
        # Extract sections from the text
        sections = ["Strengths", "Weaknesses", "Opportunities", "Threats"]
        formatted_swot = {section.lower(): [] for section in sections}
        
        current_section = None
        current_item = None
        
        for line in swot_analysis.split('\n'):
            line = line.strip()
            if not line:
                continue
                
            # Check if this line is a section header
            is_section_header = False
            for section in sections:
                if section in line or section.upper() in line:
                    current_section = section.lower()
                    is_section_header = True
                    current_item = None
                    break
            
            if is_section_header:
                continue
                    
            # If we have a current section and this isn't a header, add it as an item
            if current_section:
                # Check if it's a bullet point or numbered item starting a new item
                if line.startswith('- ') or line.startswith('• ') or re.match(r'^\d+\.', line):
                    # Start a new item
                    if line.startswith('- '):
                        item_text = line[2:].strip()
                    elif line.startswith('• '):
                        item_text = line[2:].strip()
                    else:  # Numbered item
                        item_text = re.sub(r'^\d+\.\s*', '', line).strip()
                    
                    current_item = {
                        "title": item_text,
                        "description": "",
                        "evidence": "",
                        "suggestions": [],
                        "actions": [],
                        "mitigation": []
                    }
                    formatted_swot[current_section].append(current_item)
                elif current_item:
                    # Add to the description of the current item
                    if "Evidence:" in line:
                        # Start of evidence section
                        current_item["evidence"] = line.replace("Evidence:", "").strip()
                    elif "Suggestions:" in line:
                        # Start of suggestions section - will be populated by subsequent lines
                        pass
                    elif "Recommended Actions:" in line:
                        # Start of actions section - will be populated by subsequent lines
                        pass
                    elif "Mitigation Strategies:" in line:
                        # Start of mitigation section - will be populated by subsequent lines
                        pass
                    elif current_item["evidence"] and not current_item["suggestions"] and not current_item["actions"] and not current_item["mitigation"]:
                        # Add to evidence
                        current_item["evidence"] += " " + line
                    elif line.startswith('- ') or line.startswith('• '):
                        # This is a bullet point in a list section
                        item_text = line[2:].strip()
                        if "Suggestions:" in ''.join(formatted_swot[current_section][-5:]):
                            current_item["suggestions"].append(item_text)
                        elif "Recommended Actions:" in ''.join(formatted_swot[current_section][-5:]):
                            current_item["actions"].append(item_text)
                        elif "Mitigation Strategies:" in ''.join(formatted_swot[current_section][-5:]):
                            current_item["mitigation"].append(item_text)
                    else:
                        # Add to description
                        if current_item["description"]:
                            current_item["description"] += " " + line
                        else:
                            current_item["description"] = line
                else:
                    # Create a new item if we don't have one
                    current_item = {
                        "title": line,
                        "description": "",
                        "evidence": "",
                        "suggestions": [],
                        "actions": [],
                        "mitigation": []
                    }
                    formatted_swot[current_section].append(current_item)
        
        # Clean up empty lists
        for section in formatted_swot:
            for item in formatted_swot[section]:
                if not item["suggestions"]:
                    del item["suggestions"]
                if not item["actions"]:
                    del item["actions"]
                if not item["mitigation"]:
                    del item["mitigation"]
                if not item["evidence"]:
                    del item["evidence"]
    
    return render_template('swot.html', 
                          course=course_with_id, 
                          swot=formatted_swot)

@app.route('/chat/<chat_type>/<course_id>')
@login_required
def chat(chat_type, course_id):
    """Chat page."""
    username = session['username']
    course = course_manager.get_course_info(course_id)
    
    if not course:
        flash('Course not found', 'danger')
        return redirect(url_for('courses'))
    
    # Get chat history
    _, history = chatbot_system.get_chat_messages(username, course_id, chat_type)
    
    # Add course ID to the course object for proper URL generation
    course_with_id = dict(course)
    course_with_id['id'] = course_id
    
    return render_template('chat.html', 
                          course=course_with_id, 
                          chat_type=chat_type, 
                          history=history)

# API Routes
@app.route('/api/register_course', methods=['POST'])
@login_required
def api_register_course():
    """Register for a course."""
    username = session['username']
    course_id = request.json.get('course_id')
    
    if not course_id:
        return jsonify({'success': False, 'message': 'Course ID is required'})
    
    # Get user data
    user_data = data_manager.get_user_data(username)
    
    # Check if already registered
    if course_id in user_data.get('registered_courses', []):
        return jsonify({'success': False, 'message': 'Already registered for this course'})
    
    # Get course info
    course = course_manager.get_course_info(course_id)
    if not course:
        return jsonify({'success': False, 'message': 'Course not found'})
    
    # Add course to registered courses
    if 'registered_courses' not in user_data:
        user_data['registered_courses'] = []
        
    user_data['registered_courses'].append(course_id)
    
    # Initialize course data if it doesn't exist
    if course_id not in user_data['courses']:
        user_data['courses'][course_id] = {
            "journal": {"forethought": [], "performance": [], "reflection": []},
            "analytics": {"scores": []},
            "progress": 0,
            "predicted_grade": "",
            "attention_data": {},
            "swot": ""
        }
        
    success, message = data_manager.save_user_data(username, user_data)
    
    return jsonify({'success': success, 'message': message})

@app.route('/api/unregister_course', methods=['POST'])
@login_required
def api_unregister_course():
    """Unregister from a course."""
    username = session['username']
    course_id = request.json.get('course_id')
    
    if not course_id:
        return jsonify({'success': False, 'message': 'Course ID is required'})
    
    # Get user data
    user_data = data_manager.get_user_data(username)
    
    # Check if registered
    if course_id not in user_data.get('registered_courses', []):
        return jsonify({'success': False, 'message': 'Not registered for this course'})
    
    # Remove course from registered courses
    user_data['registered_courses'].remove(course_id)
    
    success, message = data_manager.save_user_data(username, user_data)
    
    return jsonify({'success': success, 'message': message})

@app.route('/api/journal/create', methods=['POST'])
@login_required
def api_create_journal():
    """Create a journal entry."""
    username = session['username']
    course_id = request.json.get('course_id')
    journal_type = request.json.get('journal_type')
    entry_text = request.json.get('entry_text')
    
    # Debug log
    print(f"Creating journal entry with course_id: {course_id}, journal_type: {journal_type}, entry_text: {entry_text}")
    
    if not all([course_id, journal_type, entry_text]):
        return jsonify({'success': False, 'message': 'Missing required fields'})
    
    if journal_type not in journal_manager.journal_types:
        return jsonify({'success': False, 'message': 'Invalid journal type'})
    
    # Create journal entry
    entry = journal_manager.create_new_entry(username, course_id, journal_type, entry_text)
    
    return jsonify({'success': True, 'entry': entry})

@app.route('/api/chat/send', methods=['POST'])
@login_required
def api_chat_send():
    """Send a chat message."""
    username = session['username']
    course_id = request.json.get('course_id')
    chat_type = request.json.get('chat_type')
    message = request.json.get('message')
    
    if not all([course_id, chat_type, message]):
        return jsonify({'success': False, 'message': 'Missing required fields'})
    
    if chat_type not in ['academic', 'srl']:
        return jsonify({'success': False, 'message': 'Invalid chat type'})
    
    # Send message to chatbot
    if chat_type == 'academic':
        response, history = chatbot_system.academic_chat(username, course_id, message)
    else:
        response, history = chatbot_system.srl_coach_chat(username, course_id, message)
    
    return jsonify({
        'success': True, 
        'response': response,
        'history': history
    })

@app.route('/api/quiz/generate', methods=['POST'])
@login_required
def api_generate_quiz():
    """Generate a quiz."""
    username = session['username']
    course_id = request.json.get('course_id')
    topic = request.json.get('topic')
    num_questions = request.json.get('num_questions', 5)
    
    # Debug log
    print(f"Generating quiz with course_id: {course_id}, topic: {topic}, num_questions: {num_questions}")
    
    if not course_id:
        return jsonify({'success': False, 'message': 'Course ID is required'})
    
    # Generate quiz
    questions = quiz_system.generate_ai_quiz(course_id, topic, num_questions)
    
    if not questions:
        return jsonify({'success': False, 'message': 'Failed to generate quiz'})
    
    # Take quiz
    quiz_data = quiz_system.take_quiz(username, course_id, questions, topic)
    
    # Add an id field to the quiz data (using the timestamp as the id)
    quiz_data['id'] = quiz_data['timestamp']
    
    # Store the questions in the user's course data
    course_data = data_manager.get_course(username, course_id)
    for entry in course_data.get('analytics', {}).get('scores', []):
        if entry.get('timestamp') == quiz_data['timestamp']:
            entry['questions'] = questions
            data_manager.save_course(username, course_id, course_data)
            break
    
    return jsonify({'success': True, 'quiz': quiz_data})

@app.route('/api/quiz/submit', methods=['POST'])
@login_required
def api_submit_quiz():
    """Submit quiz results."""
    username = session['username']
    course_id = request.json.get('course_id')
    timestamp = request.json.get('timestamp')
    user_answers = request.json.get('user_answers')
    total = request.json.get('total')
    
    if not all([course_id, timestamp, user_answers, total]):
        return jsonify({'success': False, 'message': 'Missing required fields'})
    
    # Get user course data to retrieve the quiz questions with correct answers
    course_data = data_manager.get_course(username, course_id)
    quiz_entry = None
    
    # Find the quiz by timestamp
    for entry in course_data.get('analytics', {}).get('scores', []):
        if entry.get('timestamp') == timestamp:
            quiz_entry = entry
            break
    
    if not quiz_entry or 'questions' not in quiz_entry:
        return jsonify({'success': False, 'message': 'Quiz not found or no questions available'})
    
    # Compare user answers with correct answers
    questions = quiz_entry.get('questions', [])
    correct_answers = []
    incorrect_answers = []
    feedback = {}
    score = 0
    
    for i, question in enumerate(questions):
        if i < len(user_answers):
            user_answer = user_answers[i]
            correct_answer = question.get('answer')
            
            # For multiple choice, answer is 0-based index but user_answer is 1-based
            if user_answer == correct_answer + 1:
                score += 1
                correct_answers.append(i)
            else:
                incorrect_answers.append(i)
                
                # Generate AI feedback for incorrect answers
                question_text = question.get('question', '')
                options = question.get('options', [])
                user_option = options[user_answer - 1] if 0 <= user_answer - 1 < len(options) else "Unknown"
                correct_option = options[correct_answer] if 0 <= correct_answer < len(options) else "Unknown"
                
                # Prepare prompt for AI feedback
                prompt = f"""
                Generate brief, helpful feedback for a student who answered a quiz question incorrectly.
                
                Question: {question_text}
                Student's answer: {user_option}
                Correct answer: {correct_option}
                
                Provide a concise explanation (2-3 sentences) of why the correct answer is right and why the student's answer is incorrect. 
                Focus on helping the student understand the concept better.
                
                Your feedback should be direct, educational, and encouraging.
                """
                
                # Get AI feedback
                try:
                    ai_feedback = bedrock.invoke_model(prompt)
                    # Clean up the feedback (remove any unnecessary prefixes like "Feedback: ")
                    ai_feedback = re.sub(r'^(Feedback:|Here\'s some feedback:|Note:)\s*', '', ai_feedback, flags=re.IGNORECASE)
                    feedback[str(i)] = ai_feedback.strip()
                except Exception as e:
                    print(f"Error generating feedback: {e}")
                    feedback[str(i)] = "This question requires further review. Focus on understanding the core concepts related to this topic."
    
    # Save quiz results
    success = quiz_system.save_quiz_results(username, course_id, timestamp, score, total)
    
    return jsonify({
        'success': success,
        'score': score,
        'total': total,
        'percentage': round((score / total) * 100) if total > 0 else 0,
        'correct_answers': correct_answers,
        'incorrect_answers': incorrect_answers,
        'feedback': feedback
    })

@app.route('/api/learning/mark_page', methods=['POST'])
@login_required
def api_mark_page():
    """Mark a page as completed."""
    username = session['username']
    course_id = request.json.get('course_id')
    topic_id = request.json.get('topic_id')
    page_id = request.json.get('page_id')
    duration_seconds = request.json.get('duration_seconds', 0)
    
    if not all([course_id, topic_id, page_id]):
        return jsonify({'success': False, 'message': 'Missing required fields'})
    
    # Validate course_id and topic_id
    course_content = learning_system.get_course_content(course_id)
    if not course_content:
        return jsonify({'success': False, 'message': 'Course not found'})
    
    # Find the topic
    topic_found = False
    for topic in course_content.get('topics', []):
        if topic['id'] == topic_id:
            topic_found = True
            break
    
    if not topic_found:
        return jsonify({'success': False, 'message': 'Topic not found'})
    
    # Mark page as completed
    success = learning_system.mark_page_completed(username, course_id, topic_id, page_id, duration_seconds)
    
    # Update progress
    progress = learning_system.update_progress(username, course_id)
    
    return jsonify({'success': success, 'progress': progress})

@app.route('/api/learning/get_progress', methods=['GET'])
@login_required
def api_get_progress():
    """Get learning progress."""
    username = session['username']
    course_id = request.args.get('course_id')
    
    if not course_id:
        return jsonify({'success': False, 'message': 'Course ID is required'})
    
    # Get user course data
    course_data = data_manager.get_course(username, course_id)
    
    # Get progress
    progress = course_data.get('progress', 0)
    
    # Get learning data
    learning_data = course_data.get('learning', {})
    
    return jsonify({
        'success': True, 
        'progress': progress,
        'completed_topics': learning_data.get('completed_topics', []),
        'completed_pages': len(learning_data.get('completed_pages', []))
    })

@app.route('/api/learning/mark_topic', methods=['POST'])
@login_required
def api_mark_topic():
    """Mark a topic as completed."""
    username = session['username']
    course_id = request.json.get('course_id')
    topic_id = request.json.get('topic_id')
    
    if not all([course_id, topic_id]):
        return jsonify({'success': False, 'message': 'Missing required fields'})
    
    # Validate course_id and topic_id
    course_content = learning_system.get_course_content(course_id)
    if not course_content:
        return jsonify({'success': False, 'message': 'Course not found'})
    
    # Find the topic
    topic_found = False
    for topic in course_content.get('topics', []):
        if topic['id'] == topic_id:
            topic_found = True
            break
    
    if not topic_found:
        return jsonify({'success': False, 'message': 'Topic not found'})
    
    # Mark topic as completed
    success = learning_system.mark_topic_completed(username, course_id, topic_id)
    
    # Update progress
    progress = learning_system.update_progress(username, course_id)
    
    # Get updated course data to return
    course_data = data_manager.get_course(username, course_id)
    
    return jsonify({
        'success': success, 
        'progress': progress,
        'completed_topics': course_data.get('learning', {}).get('completed_topics', []),
        'completed_pages': len(course_data.get('learning', {}).get('completed_pages', []))
    })

# Main execution
if __name__ == '__main__':
    # Use environment variable to determine debug mode
    debug_mode = os.environ.get('FLASK_DEBUG', 'False').lower() == 'true'
    app.run(debug=debug_mode, host='0.0.0.0', port=int(os.environ.get('PORT', 5000)))
