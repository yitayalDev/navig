# UOG Student Navigator - API Reference

## Overview

The UOG Student Navigator provides RESTful APIs for campus navigation, AI chat, and administrative functions.

## Base URLs

- **Main API**: `http://localhost:5000` (or your deployed URL)
- **AI API**: `http://localhost:5001` (or your deployed URL)

## Authentication

Most endpoints don't require authentication. Admin endpoints use Flask-Login sessions.

## Endpoints

### Health & Status

#### GET /api/health
Health check endpoint.

**Response:**
```json
{
  "status": "healthy",
  "service": "UOG Navigator API",
  "timestamp": "2024-01-01T12:00:00"
}
```

### Locations

#### GET /api/locations
Get all campus locations.

**Query Parameters:**
- `campus_id` (optional): Filter by campus

**Response:**
```json
{
  "success": true,
  "locations": [
    {
      "name": "Main Library",
      "category": "library",
      "campus": "tewodros",
      "coords": "12.59078,37.44360",
      "description": "Main campus library"
    }
  ]
}
```

#### GET /api/locations/{campus_id}
Get locations for a specific campus.

#### GET /api/locations/category/{category}
Get locations by category (building, library, cafe, etc.).

### Campuses

#### GET /api/campuses
Get all campuses with location counts.

**Response:**
```json
{
  "success": true,
  "campuses": [
    {
      "name": "Tewodros Campus",
      "id": "tewodros",
      "location_count": 45
    }
  ]
}
```

### User Management

#### POST /api/register-user
Register a user from the mobile app.

**Request:**
```json
{
  "user_id": 123456789,
  "username": "student123",
  "name": "John Doe"
}
```

#### POST /api/share-location
Share current location to a friend.

**Request:**
```json
{
  "user_id": 123456789,
  "friend_username": "friend123"
}
```

### AI Chat (Port 5001)

#### POST /api/ai/chat
Send a message to the AI assistant.

**Request:**
```json
{
  "message": "Where is the library?",
  "user_id": 123456789
}
```

**Response:**
```json
{
  "success": true,
  "response": "The library is located in Tewodros Campus...",
  "db_context": "...",
  "suggestions": ["Where is the cafeteria?", "..."],
  "provider": "aipipe_rag"
}
```

#### GET /api/ai/suggestions
Get suggested questions.

#### GET /api/ai/health
AI service health check.

### Admin Endpoints

#### GET /admin
Admin dashboard (requires login).

#### GET /admin/login
Admin login page.

#### GET /admin/buildings
Manage campus buildings (requires login).

#### POST /admin/buildings/add
Add new building (requires login).

## Error Responses

All endpoints return errors in this format:

```json
{
  "success": false,
  "error": "Error description"
}
```

## Rate Limiting

Currently no rate limiting is implemented. Consider adding for production use.

## CORS

CORS is enabled for all origins in development. Configure appropriately for production.