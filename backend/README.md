# UOG Student Navigator - Backend

A Flask-based backend API for the University of Gondar campus navigation system.

## Features

- **RESTful API** for campus locations and navigation
- **AI-powered chat** with RAG (Retrieval-Augmented Generation)
- **Admin panel** for managing campus data
- **MongoDB integration** for data persistence
- **SMS-based password reset** for admin accounts
- **Location sharing** between users

## Project Structure

```
backend/
├── app/                    # Core application code
│   ├── __init__.py
│   ├── server.py          # Main Flask server
│   ├── ai_server.py      # AI chat server
│   ├── config.py          # Configuration
│   └── database.py        # Database operations
├── routes/                # Flask route handlers
│   ├── __init__.py
│   ├── admin_routes.py    # Admin panel routes
│   └── api_routes.py      # REST API routes
├── services/              # Business logic services
│   ├── __init__.py
│   └── sms_service.py     # SMS service for password reset
├── utils/                 # Utility functions
│   ├── __init__.py
│   └── config.py          # (duplicate - will be removed)
├── templates/             # Flask HTML templates
├── scripts/               # Utility scripts
│   ├── __init__.py
│   ├── seed_real_data.py
│   └── reset_admin_password.py
├── tests/                 # Test files
│   ├── __init__.py
│   └── test_*.py
├── requirements.txt       # Python dependencies
├── .env.example          # Environment variables template
└── README.md
```

## Setup

1. **Install Python dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

2. **Configure environment variables:**
   ```bash
   cp .env.example .env
   # Edit .env with your actual values
   ```

3. **Set up MongoDB:**
   - Install MongoDB locally or use MongoDB Atlas
   - Update `MONGO_URI` in `.env`

4. **Run the servers:**
   ```bash
   # Main API server (port 5000)
   python -m app.server

   # AI server (port 5001) - in separate terminal
   python -m app.ai_server
   ```

## API Endpoints

### Main API (Port 5000)
- `GET /api/health` - Health check
- `GET /api/locations` - Get all locations
- `GET /api/campuses` - Get all campuses
- `POST /api/register-user` - Register mobile app user
- `POST /api/share-location` - Share location between users

### AI API (Port 5001)
- `POST /api/ai/chat` - AI chat with RAG
- `GET /api/ai/suggestions` - Get suggested questions
- `GET /api/ai/health` - AI service health check

### Admin Panel (Port 5000)
- `GET /admin` - Admin dashboard
- `GET /admin/login` - Admin login
- `GET /admin/buildings` - Manage buildings

## Environment Variables

See `.env.example` for all required configuration options.

**Required:**
- `TELEGRAM_BOT_TOKEN` - For bot functionality
- `MONGO_URI` - MongoDB connection string

**Optional:**
- `AIPIPE_TOKEN` - For AI chat functionality
- `SMS_API_KEY` - For admin password reset

## Development

### Running Tests
```bash
python -m pytest tests/
```

### Database Management
```bash
# Seed real data
python scripts/seed_real_data.py

# Reset admin password
python scripts/reset_admin_password.py
```

## Deployment

The backend is designed to work with:
- **Local development** with Python virtual environment
- **Docker** containers (see docker/ directory)
- **Cloud platforms** like Render, Heroku, or Railway

## Security Notes

- Change default admin password in production
- Use HTTPS in production
- Keep API keys secure
- Regular security updates for dependencies
