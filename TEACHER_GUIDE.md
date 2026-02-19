# Teacher Features - Quick Guide

## Setup

1. **Initialize database and create test users:**
```bash
python3 -c "from app import create_app; from app.models.database import db; app = create_app('development'); app.app_context().push(); db.create_all()"
python3 create_test_users.py
python3 load_courses.py
```

2. **Test Logins:**
- Teacher: `test-teach` / `123`
- Student: `test-stud` / `123`

## Teacher Features

### 1. **Registration**
- Users can register as Student or Teacher
- Visual role selector with icons
- Role determines dashboard access

### 2. **Teacher Dashboard** (`/teacher/dashboard`)
- View all courses (created or admin)
- See student count and avg progress per course
- Published/Draft status
- Quick actions: Edit, View Students, Manage Admins

### 3. **Create Course** (`/teacher/course/create`)
- Course ID (unique identifier)
- Title and description
- Instructor name
- Creates empty course structure

### 4. **Edit Course Content** (`/teacher/course/<id>/edit`)
**Modular Structure:**
- **Topics** → **Pages** → **Sections**
- Add unlimited topics (chapters/modules)
- Each topic has multiple pages
- Each page has multiple sections

**Section Types:**
- Text (Markdown supported)
- Image (URL)
- Video (embed URL)

**Features:**
- Drag-and-drop interface
- Real-time editing
- Save/Publish controls
- Sidebar navigation

### 5. **View Students** (`/teacher/course/<id>/students`)
**Dashboard Stats:**
- Total students
- Average progress
- Average quiz score
- Active students (7 days)

**Student Table:**
- Username
- Progress bar
- Quiz count
- Journal count
- Average score (color-coded)
- Last activity date

### 6. **Manage Admins** (`/teacher/course/<id>/admins`)
- Add other teachers as co-admins
- View all admins
- Remove admins (except creator)
- Creator has full control

## API Endpoints

- `PUT /api/teacher/course/<id>/content` - Update course content
- `POST /api/teacher/course/<id>/publish` - Publish/unpublish
- `POST /api/teacher/course/<id>/admin` - Add admin
- `DELETE /api/teacher/course/<id>/admin/<user_id>` - Remove admin
- `DELETE /api/teacher/course/<id>/delete` - Delete course

## Permissions

**Course Creator:**
- Full edit access
- Add/remove admins
- Delete course
- Publish/unpublish

**Course Admin:**
- Edit content
- View students
- Add other admins
- Cannot delete course

**Students:**
- View published courses only
- Enroll/unenroll
- Access learning materials

## UI Features

**Animations:**
- Fade-in on page load
- Slide-up for cards
- Hover effects
- Smooth transitions

**Responsive:**
- Mobile-friendly
- Grid layouts
- Flexible components

**Consistent Design:**
- Matches student UI
- Same color scheme
- Same button styles
- Same navigation

## Course Structure Example

```json
{
  "courseId": "CS101",
  "title": "Intro to Programming",
  "topics": [
    {
      "id": "topic1",
      "title": "Variables",
      "pages": [
        {
          "id": "page1",
          "title": "Introduction",
          "sections": [
            {"type": "text", "content": "# Variables\n\nVariables store data..."},
            {"type": "image", "content": "https://example.com/img.png"},
            {"type": "video", "content": "https://youtube.com/embed/..."}
          ]
        }
      ]
    }
  ]
}
```

## Next Steps

1. Test teacher login
2. Create a course
3. Add content (topics/pages/sections)
4. Publish course
5. Test as student (enroll and view)
6. Monitor student activity

## Notes

- Organization logic removed for simplicity
- Teachers and students exist independently
- Any teacher can create courses
- Teachers can collaborate by adding admins
- All data stored in database (no mock data)
