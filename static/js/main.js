// Vision-Learning - Main JavaScript

function parseUtcDate(rawValue) {
    if (!rawValue) return null;

    let normalized = String(rawValue).trim();

    // If timezone is missing on an ISO-like value, treat it as UTC.
    if (/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d+)?$/.test(normalized)) {
        normalized += 'Z';
    }

    const date = new Date(normalized);
    return Number.isNaN(date.getTime()) ? null : date;
}

function formatLocalTimestamp(rawValue, format = 'datetime') {
    const date = parseUtcDate(rawValue);
    if (!date) return rawValue || '';

    let options = {
        day: '2-digit',
        month: 'short',
        year: 'numeric',
        hour: '2-digit',
        minute: '2-digit',
        hour12: false
    };

    if (format === 'date') {
        options = {
            day: '2-digit',
            month: 'short',
            year: 'numeric'
        };
    } else if (format === 'time') {
        options = {
            hour: '2-digit',
            minute: '2-digit',
            hour12: false
        };
    }

    // Keep timezone local to the viewer, but lock display order/shape consistently.
    return new Intl.DateTimeFormat('en-GB', options).format(date);
}

function localizeTimestampElements() {
    const timeNodes = document.querySelectorAll('.js-local-time[data-utc]');
    timeNodes.forEach(node => {
        const rawValue = node.getAttribute('data-utc');
        const format = node.getAttribute('data-format') || 'datetime';
        node.textContent = formatLocalTimestamp(rawValue, format);
    });
}

window.elaraFormatLocalTimestamp = formatLocalTimestamp;

document.addEventListener('DOMContentLoaded', function() {
    localizeTimestampElements();

    // Flash message close button
    const closeButtons = document.querySelectorAll('.flash-message .close-btn');
    closeButtons.forEach(button => {
        button.addEventListener('click', function() {
            this.parentElement.style.display = 'none';
        });
    });

    // Accessible account dropdown
    const dropdownToggles = document.querySelectorAll('.dropdown-toggle');
    const closeAllDropdowns = () => {
        dropdownToggles.forEach(toggle => {
            const parent = toggle.closest('.dropdown');
            if (parent) {
                parent.classList.remove('open');
                toggle.setAttribute('aria-expanded', 'false');
            }
        });
    };
    dropdownToggles.forEach(toggle => {
        const parent = toggle.closest('.dropdown');
        toggle.addEventListener('click', event => {
            event.stopPropagation();
            const isOpen = parent.classList.contains('open');
            closeAllDropdowns();
            if (!isOpen) {
                parent.classList.add('open');
                toggle.setAttribute('aria-expanded', 'true');
            }
        });
    });
    document.addEventListener('click', () => closeAllDropdowns());
    document.addEventListener('keydown', event => {
        if (event.key === 'Escape') {
            closeAllDropdowns();
        }
    });

    // Journal tabs
    const journalTabs = document.querySelectorAll('.journal-tab');
    const journalContents = document.querySelectorAll('.journal-content');
    
    if (journalTabs.length > 0 && journalContents.length > 0) {
        journalTabs.forEach(tab => {
            tab.addEventListener('click', function() {
                // Remove active class from all tabs
                journalTabs.forEach(t => t.classList.remove('active'));
                
                // Add active class to clicked tab
                this.classList.add('active');
                
                // Hide all content
                journalContents.forEach(content => content.style.display = 'none');
                
                // Show corresponding content
                const contentId = this.getAttribute('data-tab');
                document.getElementById(contentId).style.display = 'block';
            });
        });
    }

    // Quiz functionality
    // NOTE: Quiz form submission is handled by inline JS in quiz.html template.
    // Do not add a duplicate handler here.

    // Option selection highlighting
    const optionLabels = document.querySelectorAll('.option-label');
    if (optionLabels.length > 0) {
        optionLabels.forEach(label => {
            label.addEventListener('click', function() {
                // Remove selected class from all options in the same question
                const questionCard = this.closest('.question-card');
                const options = questionCard.querySelectorAll('.option-label');
                options.forEach(option => option.classList.remove('selected'));
                
                // Add selected class to clicked option
                this.classList.add('selected');
            });
        });
    }

    // Chat functionality
    const chatForm = document.getElementById('chat-form');
    const chatInput = document.getElementById('chat-input');
    const chatMessages = document.getElementById('chat-messages');
    const newChatBtn = document.getElementById('new-chat-btn');
    
    if (chatForm && chatInput && chatMessages) {
        // Handle keyboard shortcuts
        chatInput.addEventListener('keydown', function(e) {
            // Submit on Enter (but not with Shift+Enter which should create a new line)
            if (e.key === 'Enter' && !e.shiftKey) {
                e.preventDefault();
                chatForm.dispatchEvent(new Event('submit'));
            }
        });
        
        chatForm.addEventListener('submit', function(e) {
            e.preventDefault();
            
            const message = chatInput.value.trim();
            if (!message) return;
            
            // Clear input
            chatInput.value = '';
            
            // Add user message to chat
            addMessage('user', message);
            
            // Scroll to bottom
            chatMessages.scrollTop = chatMessages.scrollHeight;
            
            // Get chat data
            const courseId = chatForm.getAttribute('data-course-id');
            const chatType = chatForm.getAttribute('data-chat-type');
            
            // Send message to server
            sendChatMessage(courseId, chatType, message);
        });
        
        // Scroll to bottom on page load
        function scrollToBottom() {
            setTimeout(() => {
                chatMessages.scrollTop = chatMessages.scrollHeight;
            }, 0);
        }
        scrollToBottom();
    }
    
    // New chat functionality
    if (newChatBtn && chatMessages) {
        newChatBtn.addEventListener('click', function() {
            const courseId = chatForm ? chatForm.getAttribute('data-course-id') : null;
            const chatType = chatForm ? chatForm.getAttribute('data-chat-type') : null;
            
            if (courseId && chatType) {
                // Clear history from database
                fetch('/api/chat/clear', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ course_id: courseId, chat_type: chatType })
                }).then(response => response.json()).then(data => {
                    if (data.success) {
                        // Clear all messages except the first one (welcome message)
                        while (chatMessages.children.length > 1) {
                            chatMessages.removeChild(chatMessages.lastChild);
                        }
                    } else {
                        alert('Failed to clear chat history');
                    }
                }).catch(err => {
                    console.error('Error clearing chat:', err);
                });
            } else {
                // Fallback: just clear DOM
                while (chatMessages.children.length > 1) {
                    chatMessages.removeChild(chatMessages.lastChild);
                }
            }
            
            if (chatInput) {
                chatInput.focus();
            }
        });
    }
    
    // Example prompts click handler
    const examplePrompts = document.querySelectorAll('.example-prompts li');
    if (examplePrompts.length > 0 && chatInput) {
        examplePrompts.forEach(prompt => {
            prompt.addEventListener('click', function() {
                chatInput.value = this.textContent;
                chatInput.focus();
            });
        });
    }

    // Learning page functionality
    const topicLinks = document.querySelectorAll('.topic-link');
    const pageLinks = document.querySelectorAll('.page-link');
    const contentArea = document.getElementById('content-area');
    
    if (topicLinks.length > 0 && contentArea) {
        topicLinks.forEach(link => {
            link.addEventListener('click', function(e) {
                e.preventDefault();
                
                // Remove active class from all topic links
                topicLinks.forEach(l => l.classList.remove('active'));
                
                // Add active class to clicked link
                this.classList.add('active');
                
                // Get topic data
                const topicId = this.getAttribute('data-topic-id');
                const courseId = this.getAttribute('data-course-id');
                
                // Load topic content
                loadTopicContent(courseId, topicId);
            });
        });
    }

    if (pageLinks.length > 0 && contentArea) {
        pageLinks.forEach(link => {
            link.addEventListener('click', function(e) {
                e.preventDefault();
                
                // Get page data
                const pageId = this.getAttribute('data-page-id');
                const topicId = this.getAttribute('data-topic-id');
                const courseId = this.getAttribute('data-course-id');
                
                // Start timer for page
                const startTime = new Date();
                
                // Load page content
                loadPageContent(courseId, topicId, pageId, startTime);
            });
        });
    }

    // Next/Previous page navigation
    const nextPageBtn = document.getElementById('next-page');
    const prevPageBtn = document.getElementById('prev-page');
    
    if (nextPageBtn) {
        nextPageBtn.addEventListener('click', function(e) {
            e.preventDefault();
            
            // Get current page data
            const currentPage = document.querySelector('.page-content');
            if (!currentPage) return;
            
            const pageId = currentPage.getAttribute('data-page-id');
            const topicId = currentPage.getAttribute('data-topic-id');
            const courseId = currentPage.getAttribute('data-course-id');
            const nextPageId = currentPage.getAttribute('data-next-page');
            
            if (nextPageId) {
                // Calculate time spent on current page
                const endTime = new Date();
                const startTime = new Date(currentPage.getAttribute('data-start-time'));
                const timeSpent = Math.floor((endTime - startTime) / 1000); // in seconds
                
                // Mark current page as completed
                markPageCompleted(courseId, topicId, pageId, timeSpent, function() {
                    // Load next page
                    loadPageContent(courseId, topicId, nextPageId, new Date());
                });
            } else {
                // This is the last page of the topic
                // Mark current page as completed
                const endTime = new Date();
                const startTime = new Date(currentPage.getAttribute('data-start-time'));
                const timeSpent = Math.floor((endTime - startTime) / 1000); // in seconds
                
                markPageCompleted(courseId, topicId, pageId, timeSpent, function() {
                    // Mark topic as completed
                    markTopicCompleted(courseId, topicId, function() {
                        // Show topic completion message
                        showTopicCompletionMessage(courseId, topicId);
                    });
                });
            }
        });
    }

    if (prevPageBtn) {
        prevPageBtn.addEventListener('click', function(e) {
            e.preventDefault();
            
            // Get current page data
            const currentPage = document.querySelector('.page-content');
            if (!currentPage) return;
            
            const topicId = currentPage.getAttribute('data-topic-id');
            const courseId = currentPage.getAttribute('data-course-id');
            const prevPageId = currentPage.getAttribute('data-prev-page');
            
            if (prevPageId) {
                // Load previous page
                loadPageContent(courseId, topicId, prevPageId, new Date());
            }
        });
    }

    // Journal entry form
    const journalForm = document.getElementById('journal-form');
    if (journalForm) {
        journalForm.addEventListener('submit', function(e) {
            e.preventDefault();
            
            const entryText = document.getElementById('journal-entry').value.trim();
            if (!entryText) {
                alert('Please enter your journal entry.');
                return;
            }
            
            // Get journal data
            const courseId = journalForm.getAttribute('data-course-id');
            const journalType = journalForm.getAttribute('data-journal-type');
            
            // Submit journal entry
            submitJournalEntry(courseId, journalType, entryText);
        });
    }

    // Course registration
    const registerButtons = document.querySelectorAll('.register-course-btn');
    if (registerButtons.length > 0) {
        registerButtons.forEach(button => {
            button.addEventListener('click', function() {
                const courseId = this.getAttribute('data-course-id');
                registerForCourse(courseId);
            });
        });
    }

    // Course unregistration
    const unregisterButtons = document.querySelectorAll('.unregister-course-btn');
    if (unregisterButtons.length > 0) {
        unregisterButtons.forEach(button => {
            button.addEventListener('click', function() {
                if (confirm('Are you sure you want to unregister from this course?')) {
                    const courseId = this.getAttribute('data-course-id');
                    unregisterFromCourse(courseId);
                }
            });
        });
    }
});

// API Functions

// Submit quiz results
function submitQuizResults(courseId, timestamp, score, total) {
    fetch('/api/quiz/submit', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
        },
        body: JSON.stringify({
            course_id: courseId,
            timestamp: timestamp,
            score: score,
            total: total
        })
    })
    .then(response => response.json())
    .then(data => {
        if (data.success) {
            // Show results
            document.getElementById('quiz-form').style.display = 'none';
            
            const resultsDiv = document.getElementById('quiz-results');
            resultsDiv.innerHTML = `
                <div class="card">
                    <div class="card-header">Quiz Results</div>
                    <div class="card-body">
                        <h3>Your Score: ${score}/${total} (${Math.round(score/total*100)}%)</h3>
                        <p>Thank you for completing the quiz!</p>
                        <a href="/course/${courseId}" class="btn btn-primary">Back to Course</a>
                    </div>
                </div>
            `;
            resultsDiv.style.display = 'block';
        } else {
            alert('Failed to submit quiz results. Please try again.');
        }
    })
    .catch(error => {
        console.error('Error:', error);
        alert('An error occurred. Please try again.');
    });
}

// Send chat message
function sendChatMessage(courseId, chatType, message) {
    fetch('/api/chat/send', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
        },
        body: JSON.stringify({
            course_id: courseId,
            chat_type: chatType,
            message: message
        })
    })
    .then(response => response.json())
    .then(data => {
        if (data.success) {
            // Add assistant response to chat
            addMessage('assistant', data.response);
            
            // Scroll to bottom
            const chatMessages = document.getElementById('chat-messages');
            chatMessages.scrollTop = chatMessages.scrollHeight;
        } else {
            alert('Failed to send message. Please try again.');
        }
    })
    .catch(error => {
        console.error('Error:', error);
        alert('An error occurred. Please try again.');
    });
}

// Escape message text for safe rendering
function escapeHtml(text) {
    const div = document.createElement('div');
    div.textContent = text == null ? '' : String(text);
    return div.innerHTML;
}

function formatMessage(text) {
    const escaped = escapeHtml(text);
    const withBreaks = escaped
        .replace(/\n{2,}/g, '</p><p>')
        .replace(/\n/g, '<br>');
    return `<p>${withBreaks}</p>`;
}

// Add message to chat
function addMessage(role, text) {
    const chatMessages = document.getElementById('chat-messages');
    if (!chatMessages) return;

    const messageDiv = document.createElement('div');
    messageDiv.className = `message ${role}-message`;
    
    const contentDiv = document.createElement('div');
    contentDiv.className = 'message-content';
    contentDiv.innerHTML = formatMessage(text);
    messageDiv.appendChild(contentDiv);
    
    const timeDiv = document.createElement('div');
    timeDiv.className = 'message-time';
    const now = new Date();
    timeDiv.textContent = now.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
    
    messageDiv.appendChild(timeDiv);
    chatMessages.appendChild(messageDiv);
    chatMessages.scrollTop = chatMessages.scrollHeight;
}

// Load topic content
function loadTopicContent(courseId, topicId) {
    // Show loading indicator
    const contentArea = document.getElementById('content-area');
    contentArea.innerHTML = '<div class="loading">Loading topic content...</div>';
    
    // Fetch topic content
    fetch(`/course/${courseId}/topic/${topicId}`)
    .then(response => response.text())
    .then(html => {
        contentArea.innerHTML = html;
        
        // Add event listeners to page links
        const pageLinks = contentArea.querySelectorAll('.page-link');
        pageLinks.forEach(link => {
            link.addEventListener('click', function(e) {
                e.preventDefault();
                
                // Get page data
                const pageId = this.getAttribute('data-page-id');
                
                // Load page content
                loadPageContent(courseId, topicId, pageId, new Date());
            });
        });
    })
    .catch(error => {
        console.error('Error:', error);
        contentArea.innerHTML = '<div class="error">Failed to load topic content. Please try again.</div>';
    });
}

// Load page content
function loadPageContent(courseId, topicId, pageId, startTime) {
    // Show loading indicator
    const contentArea = document.getElementById('content-area');
    contentArea.innerHTML = '<div class="loading">Loading page content...</div>';
    
    // Fetch page content
    fetch(`/course/${courseId}/topic/${topicId}/page/${pageId}`)
    .then(response => response.text())
    .then(html => {
        contentArea.innerHTML = html;
        
        // Set start time attribute
        const pageContent = contentArea.querySelector('.page-content');
        if (pageContent) {
            pageContent.setAttribute('data-start-time', startTime.toISOString());
        }
        
        // Add event listeners to next/prev buttons
        const nextPageBtn = document.getElementById('next-page');
        const prevPageBtn = document.getElementById('prev-page');
        
        if (nextPageBtn) {
            nextPageBtn.addEventListener('click', function(e) {
                e.preventDefault();
                
                // Get current page data
                const currentPage = document.querySelector('.page-content');
                if (!currentPage) return;
                
                const pageId = currentPage.getAttribute('data-page-id');
                const nextPageId = currentPage.getAttribute('data-next-page');
                
                if (nextPageId) {
                    // Calculate time spent on current page
                    const endTime = new Date();
                    const startTime = new Date(currentPage.getAttribute('data-start-time'));
                    const timeSpent = Math.floor((endTime - startTime) / 1000); // in seconds
                    
                    // Mark current page as completed
                    markPageCompleted(courseId, topicId, pageId, timeSpent, function() {
                        // Load next page
                        loadPageContent(courseId, topicId, nextPageId, new Date());
                    });
                } else {
                    // This is the last page of the topic
                    // Mark current page as completed
                    const endTime = new Date();
                    const startTime = new Date(currentPage.getAttribute('data-start-time'));
                    const timeSpent = Math.floor((endTime - startTime) / 1000); // in seconds
                    
                    markPageCompleted(courseId, topicId, pageId, timeSpent, function() {
                        // Mark topic as completed
                        markTopicCompleted(courseId, topicId, function() {
                            // Show topic completion message
                            showTopicCompletionMessage(courseId, topicId);
                        });
                    });
                }
            });
        }
        
        if (prevPageBtn) {
            prevPageBtn.addEventListener('click', function(e) {
                e.preventDefault();
                
                // Get current page data
                const currentPage = document.querySelector('.page-content');
                if (!currentPage) return;
                
                const prevPageId = currentPage.getAttribute('data-prev-page');
                
                if (prevPageId) {
                    // Load previous page
                    loadPageContent(courseId, topicId, prevPageId, new Date());
                }
            });
        }
    })
    .catch(error => {
        console.error('Error:', error);
        contentArea.innerHTML = '<div class="error">Failed to load page content. Please try again.</div>';
    });
}

// Mark page as completed
function markPageCompleted(courseId, topicId, pageId, durationSeconds, callback) {
    fetch('/api/learning/mark_page', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
        },
        body: JSON.stringify({
            course_id: courseId,
            topic_id: topicId,
            page_id: pageId,
            duration_seconds: durationSeconds
        })
    })
    .then(response => response.json())
    .then(data => {
        if (data.success) {
            // Update progress bar if exists
            const progressBar = document.querySelector('.progress-bar');
            const progressText = document.querySelector('.progress-text');
            
            if (progressBar && progressText) {
                progressBar.style.width = `${data.progress}%`;
                progressText.textContent = `${Math.round(data.progress)}%`;
            }
            
            // Call callback function
            if (callback) callback();
        } else {
            alert('Failed to mark page as completed. Please try again.');
        }
    })
    .catch(error => {
        console.error('Error:', error);
        alert('An error occurred. Please try again.');
    });
}

// Mark topic as completed
function markTopicCompleted(courseId, topicId, callback) {
    fetch('/api/learning/mark_topic', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
        },
        body: JSON.stringify({
            course_id: courseId,
            topic_id: topicId
        })
    })
    .then(response => response.json())
    .then(data => {
        if (data.success) {
            // Call callback function
            if (callback) callback();
        } else {
            alert('Failed to mark topic as completed. Please try again.');
        }
    })
    .catch(error => {
        console.error('Error:', error);
        alert('An error occurred. Please try again.');
    });
}

// Show topic completion message
function showTopicCompletionMessage(courseId, topicId) {
    const contentArea = document.getElementById('content-area');
    contentArea.innerHTML = `
        <div class="card">
            <div class="card-header">Topic Completed!</div>
            <div class="card-body">
                <h3>Congratulations!</h3>
                <p>You have completed this topic.</p>
                <div class="topic-completion-actions">
                    <a href="/course/${courseId}/quiz?topic=${topicId}" class="btn btn-primary">Take Quiz</a>
                    <a href="/course/${courseId}" class="btn btn-secondary">Back to Course</a>
                </div>
            </div>
        </div>
    `;
}

// Submit journal entry
function submitJournalEntry(courseId, journalType, entryText) {
    fetch('/api/journal/create', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
        },
        body: JSON.stringify({
            course_id: courseId,
            journal_type: journalType,
            entry_text: entryText
        })
    })
    .then(response => response.json())
    .then(data => {
        if (data.success) {
            // Clear form
            document.getElementById('journal-entry').value = '';
            
            // Show success message
            alert('Journal entry saved successfully!');
            
            // Reload page to show new entry
            window.location.reload();
        } else {
            alert('Failed to save journal entry. Please try again.');
        }
    })
    .catch(error => {
        console.error('Error:', error);
        alert('An error occurred. Please try again.');
    });
}

// Register for course
function registerForCourse(courseId) {
    fetch('/api/register_course', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
        },
        body: JSON.stringify({
            course_id: courseId
        })
    })
    .then(response => response.json())
    .then(data => {
        if (data.success) {
            alert('Successfully registered for the course!');
            window.location.reload();
        } else {
            alert(data.message || 'Failed to register for the course. Please try again.');
        }
    })
    .catch(error => {
        console.error('Error:', error);
        alert('An error occurred. Please try again.');
    });
}

// Unregister from course
function unregisterFromCourse(courseId) {
    fetch('/api/unregister_course', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
        },
        body: JSON.stringify({
            course_id: courseId
        })
    })
    .then(response => response.json())
    .then(data => {
        if (data.success) {
            alert('Successfully unregistered from the course.');
            window.location.reload();
        } else {
            alert(data.message || 'Failed to unregister from the course. Please try again.');
        }
    })
    .catch(error => {
        console.error('Error:', error);
        alert('An error occurred. Please try again.');
    });
}
