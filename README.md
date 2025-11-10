# ChatFlow - Real-Time Chat Application

A modern, full-featured chat application built with React, FastAPI, and MongoDB.

## Features

### Authentication
- **User Registration**: Create new accounts with email, username, and password
- **Secure Login**: JWT-based authentication with 7-day token expiry
- **Password Hashing**: Bcrypt encryption for secure password storage

### Messaging
- **One-to-One Chat**: Direct messaging between users
- **Group Chat**: Create group conversations with multiple participants
- **Real-Time Updates**: Polling mechanism (every 2 seconds) for instant message delivery
- **Message History**: Persistent storage of all conversations

### File Sharing
- **Upload Support**: Share images, videos, audio, PDFs, and documents
- **Image Preview**: In-chat preview for images
- **File Download**: Download shared files directly from chat

### User Interface
- **Modern Design**: Clean, professional UI with gradient accents
- **Responsive Layout**: Works on desktop and mobile devices
- **User Search**: Find other users by name or email
- **Conversation List**: View all chats with last message preview
- **Avatar System**: Auto-generated user avatars

## Tech Stack

### Backend
- **FastAPI**: Modern Python web framework
- **MongoDB**: NoSQL database for data persistence
- **Motor**: Async MongoDB driver
- **JWT**: JSON Web Tokens for authentication
- **Passlib & Bcrypt**: Password hashing and verification

### Frontend
- **React 19**: Latest React with hooks
- **Shadcn/UI**: Modern component library
- **Tailwind CSS**: Utility-first CSS framework
- **Axios**: HTTP client for API requests
- **React Router**: Client-side routing
- **Sonner**: Toast notifications

## API Endpoints

### Authentication
- `POST /api/auth/register` - Register new user
- `POST /api/auth/login` - Login user
- `GET /api/auth/me` - Get current user info

### Users
- `GET /api/users/search?q={query}` - Search for users

### Conversations
- `GET /api/conversations` - Get user's conversations
- `POST /api/conversations` - Create new conversation
- `GET /api/conversations/{id}` - Get specific conversation

### Messages
- `GET /api/messages/{conversation_id}` - Get messages in conversation
- `POST /api/messages` - Send new message
- `GET /api/messages/poll/{conversation_id}` - Poll for new messages

### Files
- `POST /api/upload` - Upload file
- `GET /api/uploads/{filename}` - Download file

## How to Use

1. **Register**: Create an account with email, username, and password
2. **Start Chat**: Click "New Chat" to find users and start conversations
3. **Send Messages**: Type and send text messages
4. **Share Files**: Click the paperclip icon to upload and share files
5. **Real-Time**: Messages appear automatically via polling (every 2 seconds)

## Testing Results

✅ All features tested and working:
- User registration and login
- Direct and group conversations
- Message sending and receiving
- File upload and sharing
- Polling mechanism for real-time updates
- User search functionality
