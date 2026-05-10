"""
API Routes Module
Handles all REST API endpoints for the mobile app
"""
import os
from flask import jsonify, request
import logging
from datetime import datetime as dt
from services.database import convert_doc
from services.email_service import send_location_email

logger = logging.getLogger(__name__)

AMHARIC_NAMES = {
    'Tewodros Campus': 'ተወድሮስ ካምፓስ',
    'Maraki Campus': 'ማራኪ ካምፓስ',
    'Fasil Campus': 'ፋሲል ካምፓስ',
    'Main campus': 'ዋና ካምፓስ',
    'Arts, Business & Law': 'ጥበብና ቢዝነስና ህግ',
    'Medical campus': 'ሕክምና ካምፓስ',
    'Main campass': 'ዋና ካምፓስ',
    'sub campass': 'ንኡስ ካምፓስ',
    'building': 'ሕንፃዴታ',
    'library': 'ቤተ-መፃዴታ',
    'cafe': 'ካፌ',
    'dorm': 'የተማሪዎች መኖሪያ',
    'lab': 'ላብራቦባቶሪ',
    'administration': 'አስተዳደር',
    'President Office': 'ርዕለ-ጉዋጱ ፅህፋ',
    'Registrar': 'ርጀስትራር',
    'Main Registrar': 'ዋና ርጀስትራር',
    'Sador Building': 'ሳድር ሕንፃዴታ',
    'Main Store': 'ዋና መደር',
    'Informatics': 'ኢንፎርማቲክስ',
    'Main Cafeteria': 'ዋና ካፌቲሪያ',
    'Federal Dormitory': 'ፌዴራል ደጎ',
    'Prep Dormitory': 'ፕረፕ ደጎ',
}

def translate_to_amharic(text):
    if not text:
        return text
    return AMHARIC_NAMES.get(text, text)


def _pretty_campus_name(campus_code):
    campus_code = (campus_code or '').strip().lower()
    names = {
        'tewodros': 'Tewodros Campus',
        'maraki': 'Maraki Campus',
        'fasil': 'Fasil Campus',
        'teda': 'Teda Campus',
    }
    if campus_code in names:
        return names[campus_code]
    if campus_code.endswith(' campus'):
        return campus_code.title()
    return campus_code.replace('_', ' ').title() if campus_code else 'Unknown Campus'


def register_api_routes(app, db):
    """Register API routes with the Flask app."""
    
    @app.route('/api/health', methods=['GET'])
    def health_check():
        """Health check endpoint."""
        return jsonify({
            'status': 'healthy',
            'service': 'UOG Navigator API',
            'timestamp': dt.now().isoformat()
        })
    
    @app.route('/api/locations', methods=['GET'])
    def get_all_locations():
        """Get all locations."""
        try:
            lang = request.args.get('lang', 'en')
            campus_id = request.args.get('campus_id')
            if campus_id:
                locations = db.get_locations_by_campus(campus_id)
            else:
                locations = db.get_all_locations()
            
            # Get campuses from database
            campuses_db = db.get_all_campuses()
            campus_map = {}
            for c in campuses_db:
                campus_code = c.get('code') or c.get('campus_id') or str(c.get('_id', ''))
                lat = c.get('default_center_lat') or c.get('lat', 0)
                lng = c.get('default_center_lng') or c.get('lng', 0)
                
                name = c.get('name', '')
                description = c.get('description', '')
                if lang == 'am':
                    name = translate_to_amharic(name)
                    description = translate_to_amharic(description)
                
                campus_map[campus_code] = {
                    'id': campus_code,
                    'name': name,
                    'description': description,
                    'center': f"{lat},{lng}"
                }

            # If campuses are missing, infer them from the locations so the app can still render.
            if not campus_map and locations:
                inferred = {}
                for loc in locations:
                    campus_code = str(loc.get('campus', '')).strip()
                    if not campus_code:
                        continue
                    campus_key = campus_code.lower()
                    if campus_key not in inferred:
                        inferred[campus_key] = {
                            'id': campus_key,
                            'name': _pretty_campus_name(campus_key),
                            'description': 'Campus',
                            'center': f"{loc.get('lat', 0)},{loc.get('lng', 0)}",
                        }
                campus_map = inferred
            
            # Translate locations if Amharic
            if lang == 'am':
                for loc in locations:
                    loc['name'] = translate_to_amharic(loc.get('name', ''))
                    loc['description'] = translate_to_amharic(loc.get('description', ''))
                    loc['category'] = translate_to_amharic(loc.get('category', ''))
            
            return jsonify({
                'success': True,
                'locations': locations,
                'campuses': campus_map
            })
        except Exception as e:
            logger.error(f"Error getting locations: {e}")
            response = app.make_response(jsonify({'success': False, 'error': str(e)}))
            response.headers['Content-Type'] = 'application/json'
            return response, 500
    
    @app.route('/api/locations/<campus_id>', methods=['GET'])
    def get_locations_by_campus(campus_id):
        """Get locations for a specific campus."""
        try:
            locations = db.get_locations_by_campus(campus_id)
            return jsonify({
                'success': True,
                'campus_id': campus_id,
                'count': len(locations),
                'locations': locations
            })
        except Exception as e:
            logger.error(f"Error getting locations: {e}")
            return jsonify({'success': False, 'error': str(e)}), 500
    
    @app.route('/api/locations/category/<category>', methods=['GET'])
    def get_locations_by_category(category):
        """Get locations filtered by category."""
        try:
            locations = db.get_locations_by_category(category)
            return jsonify({
                'success': True,
                'category': category,
                'count': len(locations),
                'locations': locations
            })
        except Exception as e:
            logger.error(f"Error getting locations by category: {e}")
            return jsonify({'success': False, 'error': str(e)}), 500
    
    @app.route('/api/categories', methods=['GET'])
    def get_all_categories_api():
        """Get all categories."""
        try:
            categories = db.get_all_categories()
            return jsonify({
                'success': True,
                'categories': categories
            })
        except Exception as e:
            logger.error(f"Error getting categories: {e}")
            return jsonify({'success': False, 'error': str(e)}), 500
    
    @app.route('/api/campuses', methods=['GET'])
    def get_all_campuses_api():
        """Get all campuses."""
        try:
            campuses = db.get_all_campuses()
            return jsonify({
                'success': True,
                'campuses': campuses
            })
        except Exception as e:
            logger.error(f"Error getting campuses: {e}")
            return jsonify({'success': False, 'error': str(e)}), 500
    
    @app.route('/api/register-user', methods=['POST'])
    def register_user():
        """Register user in the system."""
        try:
            data = request.get_json()
            user_id = data.get('user_id')
            username = data.get('username', '')
            name = data.get('name', '')
            
            success = db.register_user(user_id, username, name)
            return jsonify({'success': success})
        except Exception as e:
            logger.error(f"Error registering user: {e}")
            return jsonify({'success': False, 'error': str(e)}), 500
    
    @app.route('/api/share-location', methods=['POST'])
    def share_location():
        """Share location via Telegram bot."""
        try:
            data = request.get_json()
            sender_id = data.get('sender_id')
            friend_username = data.get('friend_username')
            coords = data.get('coords')
            location_name = data.get('location_name', 'Shared Location')
            sender_name = data.get('sender_name', 'A friend')
            
            result = db.add_location_share(
                sender_id, friend_username, coords, location_name, sender_name
            )
            return jsonify({'success': result})
        except Exception as e:
            logger.error(f"Error sharing location: {e}")
            return jsonify({'success': False, 'error': str(e)}), 500
    
    @app.route('/api/instant-share', methods=['POST'])
    def instant_share():
        """Instant share location via Telegram bot."""
        try:
            data = request.get_json()
            sender_id = data.get('sender_id')
            friend_username = data.get('friend_username')
            coords = data.get('coords')
            location_name = data.get('location_name', 'Shared Location')
            sender_name = data.get('sender_name', 'A friend')
            
            # Parse coordinates
            lat, lng = 0, 0
            if coords and ',' in coords:
                parts = coords.split(',')
                try:
                    lat = float(parts[0])
                    lng = float(parts[1])
                except:
                    pass
            
            # Create share record
            result = db.create_location_share(
                sender_id=sender_id,
                sender_name=sender_name,
                friend_username=friend_username,
                coords=coords,
                location_name=location_name
            )
            
            if result:
                # Try to send via Telegram bot directly
                try:
                    from telegram import Bot
                    bot = Bot(token=os.getenv('TELEGRAM_BOT_TOKEN'))
                    
                    # Find friend by username
                    friend_user = db._db.users.find_one({
                        '$or': [
                            {'username': friend_username.lower()},
                            {'telegram_username': friend_username.lower()}
                        ]
                    })
                    
                    if friend_user and friend_user.get('chat_id'):
                        maps_url = f"📍 Location from {sender_name}\n\n"
                        maps_url += f"📌 {location_name}\n"
                        maps_url += f"🌐 https://www.google.com/maps?q={lat},{lng}"
                        
                        import asyncio
                        asyncio.run(bot.send_message(
                            chat_id=friend_user['chat_id'],
                            text=maps_url
                        ))
                except Exception as te:
                    logger.error(f"Telegram send error: {te}")
            
            return jsonify({'success': True, 'message': 'Location shared!'})
        except Exception as e:
            logger.error(f"Error instant share: {e}")
            return jsonify({'success': False, 'error': str(e)}), 500
    
    @app.route('/api/share-location-email', methods=['POST'])
    def share_location_email():
        """Share location via email."""
        try:
            data = request.get_json()
            sender_id = data.get('sender_id')
            recipient_email = data.get('recipient_email')
            coords = data.get('coords')
            location_name = data.get('location_name', 'Shared Location')
            sender_name = data.get('sender_name', 'A friend')
            
            if not recipient_email:
                return jsonify({'success': False, 'error': 'Recipient email required'}), 400
            
            # Validate email format (basic check)
            if '@' not in recipient_email or '.' not in recipient_email:
                return jsonify({'success': False, 'error': 'Invalid email format'}), 400
            
            # Parse coordinates
            lat, lng = 0, 0
            if coords and ',' in coords:
                parts = coords.split(',')
                try:
                    lat = float(parts[0])
                    lng = float(parts[1])
                except:
                    pass
            
            # Create maps URL
            maps_url = f"https://www.google.com/maps?q={lat},{lng}"
            
            # Send email
            email_sent = send_location_email(
                recipient_email=recipient_email,
                sender_name=sender_name,
                location_name=location_name,
                coords=coords,
                maps_url=maps_url
            )
            
            if email_sent:
                # Create share record
                db.create_location_share(
                    sender_id=sender_id,
                    sender_name=sender_name,
                    friend_username=recipient_email,
                    coords=coords,
                    location_name=location_name
                )
                return jsonify({'success': True, 'message': 'Location sent via email!'})
            else:
                return jsonify({'success': False, 'error': 'Failed to send email'}), 500
                
        except Exception as e:
            logger.error(f"Error sharing location via email: {e}")
            return jsonify({'success': False, 'error': str(e)}), 500
    
    @app.route('/api/location-request', methods=['GET'])
    def check_location_request():
        """Check if bot requested location."""
        try:
            user_id = request.args.get('user_id', '')
            requested = db.is_location_requested(user_id)
            return jsonify({'requested': requested})
        except Exception as e:
            logger.error(f"Error checking location request: {e}")
            return jsonify({'requested': False, 'error': str(e)}), 500
    
    @app.route('/api/submit-location', methods=['POST'])
    def submit_location():
        """Submit location after bot requested it."""
        try:
            data = request.get_json()
            user_id = data.get('user_id')
            coords = data.get('coords')
            location_name = data.get('location_name', 'Current Location')
            
            result = db.submit_user_location(user_id, coords, location_name)
            return jsonify({'success': result})
        except Exception as e:
            logger.error(f"Error submitting location: {e}")
            return jsonify({'success': False, 'error': str(e)}), 500
    
    @app.route('/api/update-location', methods=['POST'])
    def update_user_location():
        """Update user's current location on server."""
        try:
            data = request.get_json()
            user_id = data.get('user_id')
            coords = data.get('coords')
            username = data.get('username')
            
            result = db.update_user_location(user_id, coords, username)
            return jsonify({'success': result})
        except Exception as e:
            logger.error(f"Error updating location: {e}")
            return jsonify({'success': False, 'error': str(e)}), 500
    
    @app.route('/api/get-user-location', methods=['GET'])
    def get_user_location():
        """Get user's current location for Telegram bot sharing."""
        try:
            username = request.args.get('username', '').lower()
            
            if not username:
                return jsonify({'location': None, 'error': 'No username provided'}), 400
            
            # Try to get user's location from database
            user = db._db.users.find_one({
                '$or': [
                    {'username': username},
                    {'telegram_username': username}
                ]
            })
            
            if user and user.get('current_location'):
                return jsonify({
                    'location': user['current_location'],
                    'username': username
                })
            
            return jsonify({'location': None, 'error': 'No location found. User must open the app and tap "Get My Location" first.'})
        except Exception as e:
            logger.error(f"Error getting user location: {e}")
            return jsonify({'location': None, 'error': str(e)}), 500
    
    @app.route('/api/users', methods=['GET'])
    def get_all_users():
        """Get all registered users."""
        try:
            users = db.get_all_users()
            return jsonify({
                'success': True,
                'users': users
            })
        except Exception as e:
            logger.error(f"Error getting users: {e}")
            return jsonify({'success': False, 'error': str(e)}), 500
    
    @app.route('/api/route', methods=['GET'])
    def get_route():
        """Get route using OSRM routing engine."""
        try:
            start_lng = request.args.get('start_lng', type=float)
            start_lat = request.args.get('start_lat', type=float)
            end_lng = request.args.get('end_lng', type=float)
            end_lat = request.args.get('end_lat', type=float)
            
            if not all([start_lng, start_lat, end_lng, end_lat]):
                return jsonify({'success': False, 'error': 'Missing coordinates'}), 400
            
            # Import and use OSRM service
            from services.routing_service import osrm_service
            
            route = osrm_service.get_route(
                start_lng=start_lng,
                start_lat=start_lat,
                end_lng=end_lng,
                end_lat=end_lat,
                profile='foot'
            )
            
            if route:
                return jsonify({
                    'success': True,
                    'route': route
                })
            else:
                return jsonify({'success': False, 'error': 'Could not calculate route'}), 500
                
        except Exception as e:
            logger.error(f"Error getting route: {e}")
            return jsonify({'success': False, 'error': str(e)}), 500
    
    # =========================================================================
    # CUSTOM PATH API ROUTES
    # =========================================================================
    
    @app.route('/api/paths', methods=['GET'])
    def get_all_paths_api():
        """Get all custom paths."""
        try:
            paths = db.get_all_paths()
            # Convert ObjectId to string
            for path in paths:
                path['_id'] = str(path.get('_id', ''))
            return jsonify({
                'success': True,
                'paths': paths
            })
        except Exception as e:
            logger.error(f"Error getting paths: {e}")
            return jsonify({'success': False, 'error': str(e)}), 500
    
    @app.route('/api/path/<from_location>/<to_location>', methods=['GET'])
    def get_path_between_api(from_location, to_location):
        """Get direct or connected path between two locations."""
        try:
            from_location = from_location.replace('_', ' ')
            to_location = to_location.replace('_', ' ')
            
            graph_path = db.find_graph_route_by_locations(from_location, to_location)
            saved_path = db.find_connected_path(from_location, to_location)

            path = None
            if graph_path and saved_path:
                graph_points = len(graph_path.get('coordinates', []))
                saved_points = len(saved_path.get('coordinates', []))
                graph_steps = len(graph_path.get('steps', []))
                saved_steps = len(saved_path.get('steps', []))

                # Prefer the graph route when it contains richer edge geometry/details.
                if (graph_points, graph_steps) >= (saved_points, saved_steps):
                    path = graph_path
                else:
                    path = saved_path
            else:
                path = graph_path or saved_path
            
            if path:
                return jsonify({
                    'success': True,
                    'path': convert_doc(path)
                })
            else:
                return jsonify({
                    'success': False,
                    'error': 'Path not found'
                }), 404
        except Exception as e:
            logger.error(f"Error getting path: {e}")
            return jsonify({'success': False, 'error': str(e)}), 500

    @app.route('/api/graph-route', methods=['GET'])
    def get_graph_route():
        """Get a graph-based route from current coordinates to a destination location."""
        try:
            start_lat = request.args.get('start_lat', type=float)
            start_lng = request.args.get('start_lng', type=float)
            destination_name = request.args.get('destination_name', '').strip()
            campus_id = request.args.get('campus_id', '').strip() or None

            if start_lat is None or start_lng is None or not destination_name:
                return jsonify({
                    'success': False,
                    'error': 'Missing start coordinates or destination name'
                }), 400

            graph_path = db.find_graph_route(
                start_lat=start_lat,
                start_lng=start_lng,
                destination_name=destination_name,
                campus=campus_id,
            )

            if not graph_path:
                return jsonify({
                    'success': False,
                    'error': 'Graph route not found'
                }), 404

            return jsonify({
                'success': True,
                'path': convert_doc(graph_path)
            })
        except Exception as e:
            logger.error(f"Error getting graph route: {e}")
            return jsonify({'success': False, 'error': str(e)}), 500
    
    @app.route('/api/paths', methods=['POST'])
    def add_path_api():
        """Add a new path."""
        try:
            data = request.get_json()
            
            from_location = data.get('from_location')
            to_location = data.get('to_location')
            path_name = data.get('path_name')
            coordinates = data.get('coordinates', [])
            steps = data.get('steps', [])
            path_type = data.get('path_type', 'paved_path')
            total_distance = data.get('total_distance', 0)
            estimated_time = data.get('estimated_time', 0)
            is_accessible = data.get('is_accessible', True)
            is_shortcut = data.get('is_shortcut', False)
            
            if not all([from_location, to_location, path_name, coordinates]):
                return jsonify({
                    'success': False,
                    'error': 'Missing required fields'
                }), 400
            
            result = db.add_path(
                from_location=from_location,
                to_location=to_location,
                path_name=path_name,
                coordinates=coordinates,
                steps=steps,
                path_type=path_type,
                total_distance=total_distance,
                estimated_time=estimated_time,
                is_accessible=is_accessible,
                is_shortcut=is_shortcut
            )
            
            if result:
                return jsonify({
                    'success': True,
                    'message': 'Path added successfully'
                })
            else:
                return jsonify({
                    'success': False,
                    'error': 'Failed to add path'
                }), 500
        except Exception as e:
            logger.error(f"Error adding path: {e}")
            return jsonify({'success': False, 'error': str(e)}), 500
    
    @app.route('/api/paths/<path_id>', methods=['DELETE'])
    def delete_path_api(path_id):
        """Delete a path."""
        try:
            result = db.delete_path(path_id)
            
            if result:
                return jsonify({
                    'success': True,
                    'message': 'Path deleted successfully'
                })
            else:
                return jsonify({
                    'success': False,
                    'error': 'Failed to delete path'
                }), 500
        except Exception as e:
            logger.error(f"Error deleting path: {e}")
            return jsonify({'success': False, 'error': str(e)}), 500
    
    @app.route('/api/custom-route', methods=['GET'])
    def get_custom_route():
        """Get route using custom paths first, then fall back to OSRM."""
        try:
            start_lng = request.args.get('start_lng', type=float)
            start_lat = request.args.get('start_lat', type=float)
            end_lng = request.args.get('end_lng', type=float)
            end_lat = request.args.get('end_lat', type=float)
            from_location = request.args.get('from', '')
            to_location = request.args.get('to', '')
            
            if not all([start_lng, start_lat, end_lng, end_lat]):
                return jsonify({'success': False, 'error': 'Missing coordinates'}), 400
            
            # First try to get a direct or connected custom path from database
            custom_path = None
            if from_location and to_location:
                custom_path = db.find_connected_path(from_location, to_location)
            
            if custom_path:
                # Return custom path data
                return jsonify({
                    'success': True,
                    'route': {
                        'geometry': custom_path.get('coordinates', []),
                        'distance': custom_path.get('total_distance', 0),
                        'duration': custom_path.get('estimated_time', 0) * 60,
                        'steps': custom_path.get('steps', []),
                        'is_custom': True,
                        'segment_count': custom_path.get('segment_count', 1)
                    }
                })
            
            # Fall back to OSRM
            from services.routing_service import osrm_service
            
            route = osrm_service.get_route(
                start_lng=start_lng,
                start_lat=start_lat,
                end_lng=end_lng,
                end_lat=end_lat,
                profile='foot'
            )
            
            if route:
                return jsonify({
                    'success': True,
                    'route': route
                })
            else:
                return jsonify({'success': False, 'error': 'Could not calculate route'}), 500
                
        except Exception as e:
            logger.error(f"Error getting route: {e}")
            return jsonify({'success': False, 'error': str(e)}), 500
    
    logger.info("API routes registered successfully")
