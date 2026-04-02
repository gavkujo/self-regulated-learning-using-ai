# ELARA - Software Requirements Document

## Overview
ELARA is an AI-supported learning platform that helps students learn more effectively and teachers manage their courses. The platform uses artificial intelligence to provide personalized feedback, generate quizzes, and support self-regulated learning.

---

## Student Features

### 1. Core Learning

#### 1.1 Browse and Enroll in Courses
- Students can view all available courses and enroll with one click
- Easy unenrollment option with confirmation dialog
- Enrollment status synced across devices

#### 1.2 Structured Course Content
- Courses organized as: **Course → Topics → Pages → Content Sections**
- Content types: text (markdown), images, and embedded videos
- Students navigate at their own pace with previous/next buttons

#### 1.3 Learning Progress Tracking
- **Page Views**: Tracked after 5+ seconds of viewing time
- **Topic Completion**: Manual completion when students finish all pages in a topic
- **Progress Formula**: `(completed topics ÷ total topics) × 100%`
- Auto-updates progress bars and completion indicators

### 2. Assessment & Feedback

#### 2.1 AI-Generated Quizzes
**How it works**:
- **Course Quiz**: Students click "Start Quiz" on the quiz page to generate **10** multiple-choice questions.
- **Topic Quiz**: On the last page of a topic, students can click **"Test This Topic!"** to generate a focused **5-question** quiz for that topic.

**AI Prompt Used**:
```
You are generating assessment questions strictly from provided course material.

Course: {course_title}
Quiz Scope: {scope}  # entire course or specific topic
Question Count: {num_questions}

Use ONLY facts from the COURSE CONTEXT below.
Do NOT introduce external facts, assumptions, or unsupported details.
If context is limited, ask comprehension questions about what is explicitly present.

COURSE CONTEXT:
<context>
{course_topics_pages_sections_content}
</context>

Return ONLY a valid JSON array with exactly {num_questions} multiple-choice questions:
[
  {
    "question": "...",
    "options": ["...", "...", "...", "..."],
    "answer": 0
  }
]

Rules:
- "answer" must be an integer from 0 to 3.
- "options" must contain exactly 4 choices.
- Do not return markdown fences or additional prose.
```

**Features**:
- Grounded generation using stored course content (topics, pages, and section text)
- Two quiz modes: 10-question course quiz and 5-question topic quiz
- Unlimited attempts with different questions each time
- 15-minute time limit with visual countdown timer

#### 2.2 Instant Quiz Feedback with AI Explanations
**Scoring**: Automatic comparison of student answers vs. correct answers

**AI Feedback for Wrong Answers**:
```
A student answered a quiz question incorrectly. Provide brief, helpful feedback (1-2 sentences).

Question: {question_text}
Correct Answer: {correct_option}
Student's Answer: {student_option}
Course: {course_title}

Provide constructive feedback explaining why the correct answer is right and what concept the student should review.
```

**Results Display**:
- Immediate score and percentage
- Question-by-question breakdown with AI explanations for incorrect answers
- Performance tracking across all attempts

#### 2.3 Grade Predictions
- **Requirement**: Minimum 2 quiz attempts
- **Formula**: Simple average of all quiz scores mapped to letter grades (A: 90%+, B: 80-89%, C: 70-79%, D: 60-69%, F: <60%)
- Updates automatically after each quiz attempt

### 3. Self-Regulated Learning (SRL)

#### 3.1 Three-Phase Journaling System
Based on Zimmerman's Self-Regulated Learning model with AI-powered feedback:

##### Forethought Phase - Planning & Goal Setting
**Purpose**: Students write about learning goals and study plans before starting

**AI Rating Prompt**:
```
Rate this forethought journal entry for a student:
Rating Criteria: Goal Specificity (GSS) on scale 1-10
Provide ONLY the numeric rating followed by one improvement suggestion.

Format: "Rating: X\nSuggestion: ..."

Entry: "{student_journal_text}"
```

**AI Processing**:
- Extracts numeric rating (1-10) using regex pattern
- Extracts suggestion text after "Suggestion:" keyword
- Stores both rating and suggestion with journal entry

##### Performance Phase - During Learning
**Purpose**: Real-time documentation of learning process and challenges

**AI Rating Prompt**:
```
Rate this performance journal entry for a student:
Rating Criteria: Action-Oriented Clarity on scale 1-10
Provide ONLY the numeric rating followed by one improvement suggestion.

Format: "Rating: X\nSuggestion: ..."

Entry: "{student_journal_text}"
```

**Focus**: Evaluates how clearly students describe their learning actions and strategies

##### Reflection Phase - After Learning
**Purpose**: Analysis of learning outcomes and strategy effectiveness

**AI Rating Prompt**:
```
Rate this reflection journal entry for a student:
Rating Criteria: Reflection Depth (RDS) on scale 1-10
Provide ONLY the numeric rating followed by one improvement suggestion.

Format: "Rating: X\nSuggestion: ..."

Entry: "{student_journal_text}"
```

**Focus**: Measures depth of self-analysis and connection to learning goals

#### 3.2 Journal Analytics
- **Individual Scores**: Track improvement in each journal type over time
- **Average Calculations**: Separate averages for Goal Specificity, Action Clarity, and Reflection Depth
- **Trend Analysis**: Visual charts showing journal quality improvement
- **AI Suggestions**: Personalized tips displayed with lightbulb icon below each entry

### 4. AI Chat Support

#### 4.1 Academic Tutor Chat
**Purpose**: Course-specific help with concepts, explanations, and Q&A

**System Prompt**:
```
You are a university tutor for {course_title}. Help students by:
1. Providing step-by-step explanations
2. Relating concepts to course materials
3. Asking guiding questions
4. Maintaining academic accuracy

Course: {course_description}
```

**Context Enhancement**:
- Includes recent 6 chat messages for conversation continuity
- Course title and description provide subject-specific context
- Responses tailored to university-level academic support

**Example Student Questions**:
- "Can you explain the concept of [topic]?"
- "What's the difference between [concept A] and [concept B]?"
- "I'm struggling with [specific problem]. Can you help?"

#### 4.2 SRL Coach Chat
**Purpose**: Learning strategy guidance, motivation, and study habit improvement

**System Prompt**:
```
You are a Self-Regulated Learning (SRL) coach based on Zimmerman's model.
Your role is to help the student reflect on their learning habits, improve study strategies, and stay motivated.

Context:
- Course: {course_title}
- Recent Goal: "{most_recent_forethought_entry}"

Guidelines:
1. Ask probing questions to encourage self-reflection
2. Connect to learning goals
3. Suggest evidence-based techniques
4. Maintain supportive, conversational tone
```

**Context Enhancement**:
- Includes student's most recent forethought journal entry
- References specific course context
- Conversation history for personalized advice

**Example Student Questions**:
- "How can I improve my focus during study sessions?"
- "I'm feeling overwhelmed by the material. What should I do?"
- "What strategies can help me remember information better?"

#### 4.3 Chat Features
- **History Persistence**: Last 20 messages saved per course/chat type
- **Clear History**: Students can reset conversations anytime
- **Real-time Responses**: Streaming AI responses with typing indicators
- **Error Handling**: Graceful fallbacks when AI services are unavailable

### 5. Personal Analytics Dashboard

#### 5.1 Learning Statistics
- **Time Tracking**: Sum of all page viewing time across courses
- **Activity Counts**: Total quizzes, journal entries, and pages viewed
- **Course Progress**: Visual progress bars for each enrolled course

#### 5.2 Engagement Score Calculation
**Complex Formula**:
```
engagement_score = 0

# Pages per minute component (max 50 points)
if total_time_minutes > 0 and pages_viewed > 0:
    pages_per_minute = pages_viewed / total_time_minutes
    engagement_score += min(pages_per_minute * 50, 50)

# Quiz-to-journal ratio component (max 25 points)
if performance_journal_count > 0:
    quiz_ratio = total_quizzes / performance_journal_count
    engagement_score += min(quiz_ratio * 25, 25)

# Completion-to-reflection ratio component (max 25 points)
if reflection_journal_count > 0:
    completion_ratio = completed_topics / reflection_journal_count
    engagement_score += min(completion_ratio * 25, 25)

# Final score capped at 100
final_engagement = min(engagement_score, 100)
```

#### 5.3 AI-Generated SWOT Analysis
**Purpose**: Personalized learning profile based on all student activity

**AI Prompt**:
```
Generate a concise SWOT (Strengths, Weaknesses, Opportunities, Threats) analysis for a student in the course "{course_title}".

Context:
- Course: {course_title} ({course_description})
- Average Quiz Score: {average_score}%
- Score Trend: {trend} (improving/declining/stable)
- Journal Entries: {forethought_count} planning, {reflection_count} reflection entries

Format your response with clear sections for Strengths, Weaknesses, Opportunities, and Threats.
Keep it concise and actionable, focusing on learning strategies.
```

**Data Processing**:
- **Trend Calculation**: Compares recent 3 quiz scores vs. overall average
- **Section Parsing**: Extracts SWOT items using keyword detection
- **Display Format**: Organized cards with icons for each SWOT category

#### 5.4 Performance Visualizations
- **Quiz Trends**: Line charts showing score progression over time
- **Progress Pie Charts**: Completed vs. in-progress vs. not-started content
- **Journal Quality Radar**: Three-axis chart for Forethought/Performance/Reflection scores

---

## Teacher Features

### 1. Course Management

#### 1.1 Course Creation & Publishing
- Create courses with unique IDs (regex pattern: letters, numbers, underscores, hyphens only)
- Draft mode for private development, publish when ready
- Toggle publish/unpublish status anytime

#### 1.2 Content Authoring
- **Hierarchical Structure**: Topics contain Pages, Pages contain Sections
- **Section Types**: Text (markdown), Images (URLs), Videos (embed URLs)
- **Content Editor**: Form-based interface with real-time preview
- **Organization**: Drag-and-drop reordering of content elements

### 2. Student Monitoring

#### 2.1 Class Overview Dashboard
**Key Metrics Displayed**:
- Total enrolled students
- Average class progress percentage
- Average quiz score across all students
- Number of active students (activity in last 7 days)

#### 2.2 Individual Student Profiles
**Comprehensive View**:
- **Learning Timeline**: Chronological activity history
- **Progress Details**: Topic-by-topic completion status with timestamps
- **Quiz Performance**: All attempts with scores, dates, and time spent
- **Journal Collection**: All three journal types with AI ratings and teacher comments
- **Engagement Metrics**: Time spent, pages viewed, activity patterns

#### 2.3 Student Performance Analytics
- **Progress Tracking**: Visual indicators for students falling behind
- **Engagement Alerts**: Identify students with low activity levels
- **Performance Trends**: Charts showing class-wide quiz score distributions

### 3. Feedback & Interaction

#### 3.1 Journal Commenting System
**Teacher Feedback Process**:
- Teachers can add comments to any student journal entry
- Comments include teacher name and timestamp
- Students see teacher feedback highlighted below their entries
- API endpoint: `POST /api/teacher/journal/<entry_id>/comment`

#### 3.2 Chat History Monitoring
- **Read-Only Access**: Teachers can view student chat conversations
- **Privacy Balance**: Academic discussions visible, but students control their own data
- **Learning Insights**: Understand common student questions and struggles

### 4. Collaboration Features

#### 4.1 Co-Teaching Support
- **Course Admins**: Add multiple teachers to single course
- **Shared Permissions**: All admins can edit content, view students, add feedback
- **Admin Management**: Course creators can add/remove admin access

---

## Platform-Wide Features

### 1. Authentication & Security
- Secure password hashing with Werkzeug
- 24-hour session management
- Role-based access control (student/teacher/admin)

### 2. Data Persistence
- All activities automatically saved to PostgreSQL database
- Cross-device synchronization
- Complete learning history preservation

### 3. AI Integration Architecture

#### 3.1 AWS Bedrock Service
- **Model**: Claude-3-Sonnet (anthropic.claude-3-sonnet-20240229-v1:0)
- **Region**: Configurable via environment variables
- **Request Format**: Anthropic API with system prompts and user messages

#### 3.2 Error Handling & Reliability
**Error Types & Responses**:
- `ThrottlingException`: "API overloaded. Please wait and try again."
- `AccessDeniedException`: "Access denied to Bedrock. Please enable model access in AWS console."
- Generic errors: Return specific error message to user
- **Logging**: Full error traces for debugging
- **Fallback**: Default responses when AI unavailable

#### 3.3 Context Management
- **Conversation History**: Recent messages included for continuity
- **Course Context**: Title, description, and content inform AI responses
- **Student Context**: Recent goals, performance data enhance personalization
- **Prompt Engineering**: Structured prompts with clear instructions and formatting requirements

---

## How It All Works Together

### Student Learning Flow:
1. **Enroll** → Browse courses and join with one click
2. **Learn** → Work through structured content with progress tracking
3. **Assess** → Take AI-generated quizzes with instant feedback
4. **Reflect** → Write journals with AI ratings and suggestions
5. **Get Help** → Chat with AI tutors for concepts or study strategies
6. **Track Progress** → View personalized analytics and SWOT analysis

### Teacher Management Flow:
1. **Create** → Build structured course content with authoring tools
2. **Publish** → Make courses available to students
3. **Monitor** → Track student progress and engagement
4. **Support** → Add feedback to student journals
5. **Collaborate** → Work with co-teachers on course development
6. **Analyze** → Use student data to improve teaching strategies

### AI Enhancement Layer:
- **Personalized Feedback**: Every interaction tailored to individual student needs
- **24/7 Availability**: Students get help anytime, not just during office hours
- **Scalable Support**: AI handles routine feedback, teachers focus on high-value interactions
- **Evidence-Based**: All AI features grounded in learning science research