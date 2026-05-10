"""
Advanced AI Chat Server with RAG (Retrieval-Augmented Generation)
University of Gondar Navigator - Uses MongoDB data + AIPIPE API
"""

from flask import Blueprint, request, jsonify
from flask_cors import CORS
import os
import re
import requests

# Load environment variables
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

# Create Blueprint
ai_bp = Blueprint('ai', __name__)

# Check for AIPIPE token
AIPIPE_TOKEN = os.getenv("AIPIPE_TOKEN")
AIPIPE_BASE_URL = os.getenv("OPENAI_BASE_URL", "https://aipipe.org/openai/v1")

if AIPIPE_TOKEN:
    print("[OK] AIPIPE API configured")
else:
    print("[WARN] AIPIPE_TOKEN not found - using enhanced fallback")

# MongoDB Connection
try:
    from pymongo import MongoClient
    MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017")
    MONGO_DB = os.getenv("MONGO_DB", "uog_navigator")
    
    mongo_client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=5000)
    mongo_client.server_info()  # Test connection
    db = mongo_client[MONGO_DB]
    print("[OK] MongoDB connected")
    MONGODB_AVAILABLE = True
except Exception as e:
    print(f"[WARN] MongoDB not available: {e}")
    MONGODB_AVAILABLE = False
    db = None

def get_locations_from_db(query: str = None, campus: str = None, category: str = None):
    """Get locations from MongoDB"""
    if not MONGODB_AVAILABLE or db is None:
        return []
    
    try:
        mongo_query = {}
        
        if campus:
            mongo_query['campus'] = campus.lower()
        
        if category:
            mongo_query['category'] = category.lower()
        
        if query:
            # Search in name and description
            mongo_query['$or'] = [
                {'name': {'$regex': query, '$options': 'i'}},
                {'description': {'$regex': query, '$options': 'i'}}
            ]
        
        locations = list(db.campus_locations.find(mongo_query, {'_id': 0}).limit(20))
        return locations
    except Exception as e:
        print(f"MongoDB query error: {e}")
        return []

def get_all_campuses():
    """Get all campuses from MongoDB"""
    if not MONGODB_AVAILABLE or db is None:
        return []
    
    try:
        campuses = list(db.campus_locations.distinct('campus'))
        return campuses
    except:
        return []

def get_campus_info(campus_name: str):
    """Get all locations in a specific campus"""
    return get_locations_from_db(campus=campus_name)

def format_locations_for_ai(locations: list) -> str:
    """Format locations into readable text for AI"""
    if not locations:
        return "No specific locations found."
    
    formatted = []
    
    # Group by campus
    by_campus = {}
    for loc in locations:
        campus = loc.get('campus', 'unknown').upper()
        if campus not in by_campus:
            by_campus[campus] = []
        by_campus[campus].append(loc)
    
    for campus, locs in by_campus.items():
        formatted.append(f"\n=== {campus} CAMPUS ===")
        
        # Group by category
        by_category = {}
        for loc in locs:
            cat = loc.get('category', 'other').replace('_', ' ').title()
            if cat not in by_category:
                by_category[cat] = []
            by_category[cat].append(loc)
        
        for cat, cat_locs in by_category.items():
            formatted.append(f"\n[{cat}s]:")
            for loc in cat_locs:
                name = loc.get('name', 'Unknown')
                desc = loc.get('description', '')
                coords = loc.get('coords', '')
                formatted.append(f"  - {name}: {desc} (Coords: {coords})")
    
    return "\n".join(formatted)

def build_context_from_db(user_query: str) -> str:
    """Build context by querying MongoDB based on user question"""
    
    # Extract keywords from query
    query_lower = user_query.lower()
    
    locations = []
    
    # Check for campus mentions
    campuses = get_all_campuses()
    mentioned_campuses = []
    for campus in campuses:
        if campus.lower() in query_lower:
            mentioned_campuses.append(campus)
    
    # Check for category mentions
    categories = ['library', 'cafe', 'lab', 'building', 'administration', 'dorm', 'dormitory', 
                  'lecture', 'classroom', 'clinic', 'hospital', 'store', 'stadium', 'animal']
    mentioned_categories = []
    for cat in categories:
        if cat in query_lower:
            mentioned_categories.append(cat)
    
    # Search based on keywords
    if mentioned_campuses and mentioned_categories:
        # Specific campus + specific category
        for campus in mentioned_campuses:
            for cat in mentioned_categories:
                locations.extend(get_locations_from_db(campus=campus, category=cat))
    elif mentioned_campuses:
        # Just campus mentioned - get all from that campus
        for campus in mentioned_campuses:
            locations.extend(get_locations_from_db(campus=campus))
    elif mentioned_categories:
        # Just category mentioned
        for cat in mentioned_categories:
            locations.extend(get_locations_from_db(category=cat))
            # Also try plurals
            if cat.endswith('s'):
                locations.extend(get_locations_from_db(category=cat[:-1]))
            else:
                locations.extend(get_locations_from_db(category=cat + 's'))
    else:
        # General query - search in names and descriptions
        search_terms = re.findall(r'\b\w+\b', query_lower)
        search_terms = [t for t in search_terms if len(t) > 3]  # Skip short words
        
        for term in search_terms[:5]:  # Limit to 5 terms
            results = get_locations_from_db(query=term)
            locations.extend(results)
    
    # Remove duplicates
    seen = set()
    unique_locations = []
    for loc in locations:
        key = loc.get('name', '')
        if key not in seen:
            seen.add(key)
            unique_locations.append(loc)
    
    return format_locations_for_ai(unique_locations)

def generate_ai_response(user_query: str, db_context: str) -> str:
    """Generate AI response using AIPIPE API with database context"""
    
    if not AIPIPE_TOKEN:
        return generate_fallback_response(user_query, db_context)
    
    # Check if user is asking about the app
    app_keywords = ['what is this app', 'about this app', 'app information', 
                    'what can you do', 'help me', 'how does this work',
                    'tell me about the app', 'app features', 'app functionality',
                    'how to use', 'how do i use', 'how can i use', 'usage', 
                    'user guide', 'tutorial', 'instructions', 'share location',
                    'send location', 'how to share', 'navigate', 'directions',
                    'route', 'functions', 'capabilities']
    
    query_lower = user_query.lower()
    if any(kw in query_lower for kw in app_keywords):
        return generate_fallback_response(user_query, db_context)
    
    try:
        system_prompt = f"""You are a helpful AI assistant for University of Gondar campus navigation.

CAMPUS INFORMATION (from database):
{db_context}

RULES:
1. Answer questions about campus locations, buildings, facilities, directions
2. Use the database information above to provide accurate details
3. Include building names, descriptions, and coordinates when available
4. Be helpful, friendly, and concise
5. If information is not in the database, say you don't have that specific info
6. Provide directions using landmarks when possible
7. Mention campus names: Tewodros, Maraki, Fasil

Answer the user's question based on the database information provided."""

        headers = {
            "Authorization": f"Bearer {AIPIPE_TOKEN}",
            "Content-Type": "application/json"
        }
        
        data = {
            "model": "gpt-3.5-turbo",
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_query}
            ],
            "max_tokens": 800,
            "temperature": 0.7
        }
        
        response = requests.post(
            f"{AIPIPE_BASE_URL}/chat/completions",
            headers=headers,
            json=data,
            timeout=60
        )
        
        if response.status_code == 200:
            result = response.json()
            return result['choices'][0]['message']['content']
        else:
            print(f"AIPIPE error: {response.status_code}")
            return generate_fallback_response(user_query, db_context)
            
    except requests.exceptions.Timeout:
        print("AIPIPE timeout")
        return generate_fallback_response(user_query, db_context)
    except requests.exceptions.ConnectionError:
        print("AIPIPE connection error")
        return generate_fallback_response(user_query, db_context)
    except Exception as e:
        print(f"AIPIPE error: {e}")
        return generate_fallback_response(user_query, db_context)

def generate_fallback_response(user_query: str, db_context: str) -> str:
    """Fallback response when API is not available - uses MongoDB data"""
    
    query = user_query.lower()
    
    # =========================================
    # APP HELP & INFORMATION RESPONSES
    # =========================================
    
    # Questions about the app itself
    if any(kw in query for kw in ['what is this app', 'about this app', 'app information', 
                                    'what can you do', 'help me', 'how does this work',
                                    'tell me about the app', 'app features', 'app functionality']):
        return """📱 **University of Gondar Student Navigator App**

This app helps you navigate the University of Gondar campus easily!

**Features:**
🗺️ **Interactive Map** - View all campus locations with building names
📍 **Location Details** - Tap any pin to see building info, descriptions
🚶 **Navigation** - Get directions to any location using embedded Google Maps
🛰️ **Satellite Mode** - Toggle between normal and satellite view
🏷️ **Place Labels** - See all building names in a list
📍 **My Location** - Find your current GPS location
👥 **Share Location** - Send location to friends via Telegram
🤖 **AI Assistant** - Ask questions about campus in chat

**How to use:**
1. Select your campus (Tewodros, Maraki, Fasil)
2. Tap "Get My Location" to find yourself on the map
3. Tap any building marker to see details
4. Tap "Show Shortest Route" to see the path
5. Tap "Navigate" for embedded turn-by-turn navigation
6. Use "Share to Friend" to send a location via Telegram
7. Ask the AI assistant any campus question!

The app uses OSRM for road-based routing (not straight lines)."""
    
    # How to use the app
    elif any(kw in query for kw in ['how to use', 'how do i use', 'how can i use', 
                                     'usage', 'user guide', 'tutorial', 'instructions']):
        return """📖 **How to Use the App:**

**1. Find Your Location:**
- Tap the location icon (📍) in the top right
- The app will find your GPS position
- Shows nearest building name

**2. Find Places:**
- Tap any marker on the map to see building details
- Use "Show Places" button to see all buildings list
- Toggle satellite mode with satellite icon

**3. Get Directions:**
- Tap a location → "Show Shortest Route"
- Then tap "Navigate" for turn-by-turn directions
- Route follows actual roads (OSRM routing)

**4. Share Location:**
- Tap location → "Share to Friend via Telegram"
- Enter friend's username
- They receive location with Google Maps link

**5. AI Assistant:**
- Tap the AI bot icon (🤖)
- Ask about any campus location
- Get help with navigation questions"""
    
    # How to share location
    elif any(kw in query for kw in ['share location', 'send location', 'how to share', 
                                     'share to friend', 'telegram share', 'send to friend']):
        return """📤 **How to Share a Location:**

1. **On the map:** Tap any building/place marker
2. **In the details:** Tap "Share to Friend via Telegram"
3. **Enter username:** Type friend's Telegram username (without @)
4. **Send:** Tap "Share" button

The friend will receive a message with:
- 📍 Location name (e.g., "Main Library")
- 🌐 Google Maps link to open the location

Note: Your friend must have started the Telegram bot to receive locations."""
    
    # How to navigate
    elif any(kw in query for kw in ['navigate', 'directions', 'how to get', 'route', 
                                     'get directions', 'find path', 'walking']):
        return """🧭 **How to Navigate:**

**Option 1 - From Map:**
1. Tap any location on the map
2. Tap "Show Shortest Route" 
3. In popup, tap "Start Navigation"
4. Follow turn-by-turn directions on embedded map

**Option 2 - From Campus Detail:**
1. Go to campus detail page
2. Tap "Navigate to Campus" button
3. Get real-time navigation

The app uses:
- 📍 Your GPS location as starting point
- 🛣️ OSRM for road-based routing (follows actual roads)
- 🗺️ Embedded Google Maps (not external app)
- 👣 Turn-by-turn walking directions"""
    
    # Questions about features
    elif any(kw in query for kw in ['features', 'what can i do', 'functions', 
                                     'capabilities', 'options', 'tools']):
        return """✨ **App Features:**

🗺️ **Interactive Campus Map**
- View all campuses (Tewodros, Maraki, Fasil)
- Color-coded markers by category
- Tap markers for details

📍 **Location Services**
- GPS tracking
- Find nearest building
- Share location

🛰️ **Map Modes**
- Normal map view
- Satellite view
- Toggle anytime

🏷️ **Place List**
- See all buildings at once
- Color-coded by type
- Quick reference

🚶 **Navigation**
- Shortest path routing
- OSRM road-based directions
- Embedded Google Maps

👥 **Social Features**
- Share location via Telegram
- Send to friends

🤖 **AI Assistant**
- Ask questions
- Get campus info
- Help with directions"""
    
    # =========================================
    # CAMPUS INFORMATION RESPONSES
    # =========================================
    
    # If we have database context, use it
    if db_context and "No specific locations found" not in db_context:
        return f"Based on the University of Gondar database:\n\n{db_context}\n\nIs there anything specific you'd like to know about these locations?"
    
    # Keyword-based responses
    if 'library' in query:
        return "Library locations are shown from the admin-managed campus data. Add libraries in the admin panel and I can help guide users to them."
    
    elif 'cafeteria' in query or 'cafe' in query or 'food' in query:
        return "Cafes and dining spots are now managed from the admin panel. Once they are added, I can help users find them."
    
    elif 'lab' in query or 'computer' in query:
        return "Lab locations come from the admin-managed campus database. Add the labs there and I’ll reflect them in navigation."
    
    elif 'tewodros' in query:
        return "Campus data is now managed from the admin panel. Add the campus there and I can answer questions about it."
    
    elif 'maraki' in query:
        return "Campus data is now managed from the admin panel. Add the campus there and I can answer questions about it."
    
    elif 'fasil' in query:
        return "Campus data is now managed from the admin panel. Add the campus there and I can answer questions about it."
    
    elif 'dorm' in query or 'dormitory' in query or 'hostel' in query:
        return "Dormitory locations are managed from the admin panel. Add the dorms there and I can guide users to them."
    
    elif 'directions' in query or 'where' in query or 'how to get' in query:
        return "To help with directions, please tell me:\n" + \
               "1. Your starting location\n" + \
               "2. Where you want to go\n\n" + \
               "Once your campuses and locations are added in the admin panel, I can guide users between them."
    
    else:
        return f"""I'm here to help you navigate University of Gondar!

Ask me about:
- Locations (libraries, labs, cafes, buildings)
- Campuses (Tewodros, Maraki, Fasil)
- Directions between locations
- Building descriptions

Available data: {len(get_all_campuses())} campuses with buildings, libraries, labs, cafes, and more.

What would you like to know?"""

# API Endpoints
@ai_bp.route('/chat', methods=['POST'])
def ai_chat():
    """Main AI chat endpoint with RAG"""
    data = request.get_json()
    
    if not data or 'message' not in data:
        return jsonify({
            'success': False,
            'error': 'Message is required'
        }), 400
    
    user_message = data['message']
    
    # Get context from MongoDB
    db_context = build_context_from_db(user_message)
    
    # Generate response
    response = generate_ai_response(user_message, db_context)
    
    return jsonify({
        'success': True,
        'response': response,
        'db_context': db_context if db_context and "No specific" not in db_context else None,
        'suggestions': [
            "How do I use this app?",
            "How to share a location?",
            "Where is the library in Tewodros?",
            "What cafes are on campus?",
            "How do I get to Maraki from Tewodros?",
            "What are the app features?",
            "Tell me about the navigation"
        ],
        'provider': 'aipipe_rag' if AIPIPE_TOKEN else 'fallback_rag'
    })

@ai_bp.route('/suggestions', methods=['GET'])
def ai_suggestions():
    """Get suggested questions"""
    return jsonify({
        'success': True,
        'suggestions': [
            "Where is the library?",
            "What cafes are on Tewodros campus?",
            "How to get to Maraki from Tewodros?",
            "Where can I find computer labs?",
            "Tell me about dormitories",
            "What buildings are in Tewodros?",
            "Where is the cafeteria?",
            "Is there a hospital on campus?"
        ]
    })

@ai_bp.route('/clear', methods=['POST'])
def ai_clear():
    """Clear conversation (no-op in stateless mode)"""
    return jsonify({
        'success': True,
        'message': 'Conversation cleared'
    })

@ai_bp.route('/campuses', methods=['GET'])
def get_campuses():
    """Get all campuses with location counts"""
    if not MONGODB_AVAILABLE:
        return jsonify({
            'success': False,
            'error': 'MongoDB not available'
        }), 500
    
    try:
        campuses = list(db.campus_locations.aggregate([
            {'$group': {'_id': '$campus', 'count': {'$sum': 1}}}
        ]))
        
        return jsonify({
            'success': True,
            'campuses': [{'name': c['_id'], 'location_count': c['count']} for c in campuses]
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@ai_bp.route('/health', methods=['GET'])
def ai_health():
    """Health check"""
    return jsonify({
        'status': 'ok',
        'ai_provider': 'aipipe_rag' if AIPIPE_TOKEN else 'fallback_rag',
        'mongodb_available': MONGODB_AVAILABLE,
        'features': ['chat', 'suggestions', 'campuses']
    })
