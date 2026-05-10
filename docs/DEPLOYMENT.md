# UOG Student Navigator - Deployment Guide

## Overview

This guide covers deploying the UOG Student Navigator to production environments.

## Architecture

- **Backend**: Flask API + AI Server (Python)
- **Frontend**: Flutter Web App (served via Nginx)
- **Database**: MongoDB (local or cloud)
- **Containerization**: Docker + Docker Compose

## Quick Deployment with Docker

### Prerequisites
- Docker and Docker Compose installed
- Environment variables configured

### 1. Configure Environment
```bash
# Copy and edit environment file
cp backend/.env.example backend/.env
# Edit backend/.env with your production values
```

### 2. Deploy with Docker Compose
```bash
# Build and start all services
docker-compose up -d

# Check service status
docker-compose ps

# View logs
docker-compose logs -f
```

### 3. Access Services
- **Main API**: http://localhost:5000
- **AI API**: http://localhost:5001
- **Web App**: http://localhost:8080
- **Admin Panel**: http://localhost:5000/admin

## Cloud Deployment Options

### Backend (Flask API)

#### Render (Recommended)
1. Connect GitHub repository to Render
2. Create new Web Service
3. Configure build settings:
   - **Build Command**: `pip install -r requirements.txt`
   - **Start Command**: `python -m app.server`
4. Add environment variables in Render dashboard
5. Deploy

#### Railway
1. Connect GitHub repo
2. Railway auto-detects Python app
3. Add environment variables
4. Deploy automatically

#### Heroku
1. Create new app
2. Connect GitHub repo
3. Set buildpacks:
   - `heroku/python`
4. Configure environment variables
5. Deploy

### AI Server

Deploy as separate service using same instructions as main API, but with:
- **Start Command**: `python -m app.ai_server`
- Different port (5001)

### Database (MongoDB)

#### MongoDB Atlas (Cloud)
1. Create Atlas account
2. Create cluster (free tier available)
3. Create database user
4. Whitelist IP addresses (0.0.0.0/0 for development)
5. Get connection string
6. Update `MONGO_URI` in environment

#### Local MongoDB
```bash
# Install MongoDB
# Ubuntu/Debian
sudo apt install mongodb

# macOS
brew install mongodb-community

# Start service
sudo systemctl start mongod  # Linux
brew services start mongodb-community  # macOS
```

### Frontend (Flutter Web)

#### Firebase Hosting
```bash
# Install Firebase CLI
npm install -g firebase-tools

# Login and initialize
firebase login
firebase init hosting

# Build and deploy
flutter build web
firebase deploy
```

#### Vercel/Netlify
1. Connect GitHub repository
2. Configure build settings:
   - **Build Command**: `flutter build web`
   - **Output Directory**: `build/web`
3. Deploy

## Environment Variables

### Required for Production
```bash
# Database
MONGO_URI=mongodb+srv://user:pass@cluster.mongodb.net/uog_navigator
MONGO_DB=uog_navigator

# Security
TELEGRAM_BOT_TOKEN=your_production_bot_token
SECRET_KEY=your_secure_random_key

# AI (choose one)
AIPIPE_TOKEN=your_aipipe_token
# OR
OPENAI_API_KEY=your_openai_key

# Server
PORT=5000
FLASK_ENV=production
```

### Optional
```bash
# SMS for password reset
SMS_API_KEY=your_sms_key
SMS_API_URL=https://api.example.com/send

# Maps
GOOGLE_MAPS_API_KEY=your_maps_key
```

## Security Checklist

### Before Production Deployment
- [ ] Change default admin password
- [ ] Use HTTPS (enable in hosting platform)
- [ ] Configure CORS properly
- [ ] Set secure session cookies
- [ ] Enable rate limiting
- [ ] Use environment variables for secrets
- [ ] Regular security updates

### Database Security
- [ ] Use MongoDB Atlas with authentication
- [ ] IP whitelisting enabled
- [ ] Database user with minimal permissions
- [ ] Backup strategy in place

### API Security
- [ ] Input validation on all endpoints
- [ ] Error messages don't leak sensitive info
- [ ] Rate limiting implemented
- [ ] API keys rotated regularly

## Monitoring & Maintenance

### Health Checks
```bash
# API health
curl https://your-api-url/api/health

# AI service health
curl https://your-ai-url/api/ai/health
```

### Logs
```bash
# Docker logs
docker-compose logs -f api-server
docker-compose logs -f ai-server

# Application logs (in containers)
docker exec -it uog-student-navigator_api-server_1 tail -f /app/logs/app.log
```

### Backups
```bash
# MongoDB backup
mongodump --uri="your_mongodb_uri" --out=/backup/$(date +%Y%m%d)

# Automated backups with cron
0 2 * * * mongodump --uri="your_mongodb_uri" --out=/backup/$(date +\%Y\%m\%d)
```

## Scaling

### Horizontal Scaling
- Deploy multiple instances behind load balancer
- Use Redis for session storage
- Implement database connection pooling

### Performance Optimization
- Enable gzip compression
- Use CDN for static assets
- Implement caching (Redis/Memcached)
- Database query optimization

## Troubleshooting

### Common Issues

**Container Won't Start:**
```bash
# Check logs
docker-compose logs

# Check environment variables
docker-compose exec api-server env
```

**Database Connection Failed:**
- Verify MongoDB URI
- Check network connectivity
- Confirm database user permissions

**AI Service Not Working:**
- Check API token validity
- Verify API rate limits
- Check internet connectivity

**Flutter Web App Issues:**
- Ensure correct build configuration
- Check browser console for errors
- Verify API endpoints are accessible

### Rollback Strategy
```bash
# Rollback to previous version
docker-compose down
git checkout previous-commit-hash
docker-compose up -d --build
```

## Cost Optimization

### Free Tiers
- **MongoDB Atlas**: 512MB free
- **Render**: 750 hours/month free
- **Railway**: $5/month credit
- **Vercel**: Generous free tier

### Paid Services (if needed)
- **MongoDB Atlas**: $9/month for 2GB
- **Render**: $7/month for persistent apps
- **Railway**: $5-10/month depending on usage

## Support

- Check application logs
- Monitor health endpoints
- Test API endpoints manually
- Review deployment platform documentation