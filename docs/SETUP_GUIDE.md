# UOG Student Navigator - Setup Guide

## Prerequisites

- **Python 3.8+** installed
- **Flutter SDK** (for frontend development)
- **MongoDB** (local or cloud)
- **Git** for version control

## Quick Start

### 1. Clone and Setup Backend

```bash
# Navigate to backend directory
cd backend

# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Copy environment template
cp .env.example .env

# Edit .env with your configuration
nano .env  # or notepad .env on Windows
```

### 2. Configure Environment Variables

Edit `.env` file with your actual values:

```bash
# Required
TELEGRAM_BOT_TOKEN=your_bot_token_from_botfather
MONGO_URI=mongodb://localhost:27017
MONGO_DB=uog_navigator

# Optional (for AI features)
AIPIPE_TOKEN=your_aipipe_token
```

### 3. Setup MongoDB

**Option A: Local MongoDB**
```bash
# Install MongoDB Community Edition
# Windows: https://www.mongodb.com/try/download/community
# macOS: brew install mongodb-community
# Linux: Follow official documentation

# Start MongoDB service
sudo systemctl start mongod  # Linux
brew services start mongodb-community  # macOS
```

**Option B: MongoDB Atlas (Cloud)**
1. Create account at https://www.mongodb.com/atlas
2. Create free cluster
3. Get connection string and update `MONGO_URI` in `.env`

### 4. Initialize Database

```bash
# Seed initial data
python scripts/seed_real_data.py

# Create admin user
python -c "from app.database import db; db.connect(); db.initialize_default_admin('admin', 'secure_password')"
```

### 5. Run Backend Servers

```bash
# Terminal 1: Main API server
python -m app.server

# Terminal 2: AI server
python -m app.ai_server
```

### 6. Setup Frontend (Optional)

```bash
# Navigate to frontend directory
cd ../frontend

# Install Flutter dependencies
flutter pub get

# Run on connected device/emulator
flutter run
```

## Detailed Configuration

### Telegram Bot Setup

1. Message @BotFather on Telegram
2. Create new bot with `/newbot`
3. Copy token to `.env` as `TELEGRAM_BOT_TOKEN`

### AI Service Setup

Choose one provider:

**AIPIPE (Recommended):**
1. Sign up at https://aipipe.org
2. Get API token
3. Add to `.env`:
   ```
   AIPIPE_TOKEN=your_token
   OPENAI_BASE_URL=https://aipipe.org/openai/v1
   ```

**OpenAI:**
```
OPENAI_API_KEY=your_openai_key
```

**Groq:**
```
GROQ_API_KEY=your_groq_key
```

### SMS Service (Optional)

For admin password reset:

```bash
SMS_API_KEY=your_sms_service_key
SMS_API_URL=https://api.example.com/send
```

## Testing Setup

### Run Tests
```bash
# Install test dependencies
pip install pytest

# Run all tests
python -m pytest tests/

# Run specific test
python -m pytest tests/test_api.py
```

### Manual Testing

**API Health Check:**
```bash
curl http://localhost:5000/api/health
```

**AI Chat Test:**
```bash
curl -X POST http://localhost:5001/api/ai/chat \
  -H "Content-Type: application/json" \
  -d '{"message": "Where is the library?"}'
```

## Troubleshooting

### Common Issues

**MongoDB Connection Failed:**
- Ensure MongoDB is running
- Check `MONGO_URI` in `.env`
- Verify network connectivity for Atlas

**AI Not Working:**
- Check API token is valid
- Verify internet connection
- Check API rate limits

**Flutter Issues:**
- Ensure Flutter SDK is installed
- Run `flutter doctor` to check setup
- Connect device or start emulator

**Import Errors:**
- Ensure you're in the correct directory
- Check Python path: `python -c "import sys; print(sys.path)"`
- Verify virtual environment is activated

### Logs

Check server logs for errors:
- Main server: Check console output
- AI server: Check console output
- MongoDB: Check MongoDB logs

### Reset Everything

```bash
# Clear database
python scripts/cleanup_db.py

# Reset admin
python scripts/reset_admin_password.py

# Re-seed data
python scripts/seed_real_data.py
```

## Production Deployment

### Environment Variables
- Set `FLASK_DEBUG=false`
- Use production MongoDB URI
- Configure proper CORS origins
- Set secure admin password

### Docker Deployment
```bash
# Build and run with Docker
docker-compose up -d
```

### Cloud Platforms
- **Render**: Connect GitHub repo, set environment variables
- **Railway**: Automatic deployment from Git
- **Heroku**: Use Procfile for process management

## Support

- Check logs for error messages
- Verify all prerequisites are installed
- Ensure all environment variables are set
- Test with simple API calls first