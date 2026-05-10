"""
MongoDB Database Module for UOG Student Navigator
Handles all database operations for users, locations, and sharing.
"""
from pymongo import MongoClient
from pymongo.errors import ConnectionFailure, ServerSelectionTimeoutError
from datetime import datetime, timedelta
import heapq
from typing import Optional, List, Dict, Any
from bson import ObjectId
import logging
import math

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from utils.config import config

logger = logging.getLogger(__name__)


def convert_doc(doc):
    """Convert MongoDB document to JSON-serializable format"""
    if doc is None:
        return None
    
    # Handle lists
    if isinstance(doc, list):
        return [convert_doc(d) for d in doc]
    
    # Handle dictionaries
    if isinstance(doc, dict):
        result = {}
        for key, value in doc.items():
            # Check for MongoDB ObjectId
            if isinstance(value, ObjectId):
                result[key] = str(value)
            elif isinstance(value, dict):
                result[key] = convert_doc(value)
            elif isinstance(value, list):
                result[key] = convert_doc(value)
            else:
                result[key] = value
        return result
    
    return doc


class Database:
    """MongoDB database handler for UOG Navigator."""
    
    _instance = None
    _client = None
    _db = None
    
    def __new__(cls):
        """Singleton pattern for database connection."""
        if cls._instance is None:
            cls._instance = super(Database, cls).__new__(cls)
        return cls._instance
    
    def connect(self) -> bool:
        """
        Connect to MongoDB database.
        Returns True if connection successful, False otherwise.
        """
        try:
            # Debug: Print the MongoDB URI being used (masking password)
            mongo_uri = config.MONGODB_URI
            if mongo_uri and '@' in mongo_uri:
                # Mask password in URI
                parts = mongo_uri.split('@')
                credentials = parts[0].split('://')
                if len(credentials) > 1:
                    user_pass = credentials[1].split(':')
                    if len(user_pass) > 1:
                        masked = f"{credentials[0]}://{user_pass[0]}:****@{parts[1]}"
                    else:
                        masked = mongo_uri
                else:
                    masked = mongo_uri
            else:
                masked = mongo_uri
            logger.info(f"Connecting to MongoDB: {masked}")
            
            # Connect to MongoDB with TLS support
            self._client = MongoClient(
                config.MONGODB_URI,
                serverSelectionTimeoutMS=10000,  # 10 second timeout
                connectTimeoutMS=10000,
                tls=True,
                tlsAllowInvalidCertificates=False
            )
            
            # Get database - ensure DB name is valid
            db_name = config.MONGODB_DB_NAME or 'uog_navigator'
            self._db = self._client[db_name]
            
            # Test connection
            self._client.server_info()
            
            logger.info(f"✓ Connected to MongoDB: {config.MONGODB_DB_NAME}")
            return True
            
        except ServerSelectionTimeoutError as e:
            logger.error(f"MongoDB connection timeout: {e}")
            return False
        except ConnectionFailure as e:
            logger.error(f"MongoDB connection failed: {e}")
            return False
        except Exception as e:
            logger.error(f"MongoDB error: {e}")
            return False
    
    def is_connected(self) -> bool:
        """Check if database is connected."""
        if self._client is None:
            return False
        try:
            self._client.server_info()
            return True
        except:
            return False
    
    def get_db(self):
        """Get database instance."""
        return self._db
    
    # =========================================================================
    # USER OPERATIONS
    # =========================================================================
    
    def add_user(self, user_id: int, username: str, name: str, chat_id: int = None) -> bool:
        """
        Add or update a user in the database.
        """
        try:
            # Check if user exists
            existing = self._db.users.find_one({'user_id': user_id})
            
            user_data = {
                'user_id': user_id,
                'username': username.lower() if username else None,
                'name': name,
                'chat_id': chat_id,
                'updated_at': datetime.utcnow()
            }
            
            if existing:
                # Update existing user
                self._db.users.update_one(
                    {'user_id': user_id},
                    {'$set': user_data}
                )
            else:
                # Insert new user
                user_data['created_at'] = datetime.utcnow()
                self._db.users.insert_one(user_data)
            return True
        except Exception as e:
            logger.error(f"Error adding user: {e}")
            return False
    
    def get_user(self, user_id: int = None, username: str = None) -> Optional[Dict]:
        """Get user by user_id or username."""
        try:
            query = {}
            if user_id:
                query['user_id'] = user_id
            elif username:
                query['username'] = username.lower()
            else:
                return None
            
            return self._db.users.find_one(query)
        except Exception as e:
            logger.error(f"Error getting user: {e}")
            return None
    
    def get_all_users(self) -> List[Dict]:
        """Get all registered users."""
        try:
            # Ensure connected
            if not hasattr(self, '_db') or self._db is None:
                self.connect()
            if self._db is None:
                return []
            return list(self._db.users.find({}))
        except Exception as e:
            logger.error(f"Error getting users: {e}")
            return []
    
    def update_user_chat_id(self, user_id: int, chat_id: int) -> bool:
        """Update user's Telegram chat ID."""
        try:
            self._db.users.update_one(
                {'user_id': user_id},
                {'$set': {'chat_id': chat_id, 'updated_at': datetime.utcnow()}}
            )
            return True
        except Exception as e:
            logger.error(f"Error updating chat_id: {e}")
            return False
    
    def update_user_location(self, user_id: int, coords: str, username: str = None) -> bool:
        """Update user's current GPS location."""
        try:
            # Update by user_id
            self._db.users.update_one(
                {'user_id': user_id},
                {'$set': {'last_location': coords, 'current_location': coords, 'location_updated_at': datetime.utcnow()}}
            )
            
            # Also update by username if provided
            if username:
                self._db.users.update_one(
                    {'username': username.lower()},
                    {'$set': {'last_location': coords, 'current_location': coords, 'location_updated_at': datetime.utcnow()}},
                    upsert=True
                )
            
            return True
        except Exception as e:
            logger.error(f"Error updating user location: {e}")
            return False
    
    # =========================================================================
    # LOCATION SHARING OPERATIONS
    # =========================================================================
    
    def create_location_share(self, sender_id: int, sender_name: str, 
                              friend_username: str, coords: str, 
                              location_name: str = "Shared Location") -> Optional[str]:
        """
        Create a new location share record.
        Returns the share_id if successful.
        """
        try:
            share_data = {
                'sender_id': sender_id,
                'sender_name': sender_name,
                'friend_username': friend_username.lower(),
                'coords': coords,
                'location_name': location_name,
                'status': 'pending',  # pending, delivered, read
                'created_at': datetime.utcnow()
            }
            
            result = self._db.shares.insert_one(share_data)
            return str(result.inserted_id)
        except Exception as e:
            logger.error(f"Error creating share: {e}")
            return None
    
    def get_pending_shares(self, username: str) -> List[Dict]:
        """Get all pending shares for a user."""
        try:
            return list(self._db.shares.find({
                'friend_username': username.lower(),
                'status': 'pending'
            }).sort('created_at', -1))
        except Exception as e:
            logger.error(f"Error getting shares: {e}")
            return []
    
    def mark_share_delivered(self, share_id: str) -> bool:
        """Mark a share as delivered."""
        try:
            self._db.shares.update_one(
                {'_id': self._get_object_id(share_id)},
                {'$set': {'status': 'delivered', 'delivered_at': datetime.utcnow()}}
            )
            return True
        except Exception as e:
            logger.error(f"Error marking share delivered: {e}")
            return False
    
    def mark_share_read(self, share_id: str) -> bool:
        """Mark a share as read."""
        try:
            self._db.shares.update_one(
                {'_id': self._get_object_id(share_id)},
                {'$set': {'status': 'read', 'read_at': datetime.utcnow()}}
            )
            return True
        except Exception as e:
            logger.error(f"Error marking share read: {e}")
            return False
    
    def get_share_history(self, user_id: int = None, username: str = None, 
                          limit: int = 50) -> List[Dict]:
        """Get location share history."""
        try:
            query = {}
            if user_id:
                query['$or'] = [
                    {'sender_id': user_id},
                    {'friend_username': username.lower() if username else None}
                ]
            
            shares = self._db.shares.find(query).sort('created_at', -1).limit(limit)
            return list(shares)
        except Exception as e:
            logger.error(f"Error getting share history: {e}")
            return []
    
    # =========================================================================
    # CAMPUS LOCATIONS OPERATIONS
    # =========================================================================
    
    def get_campus_locations(self, campus_id: str = None, category: str = None) -> List[Dict]:
        """Get campus locations with optional filters."""
        try:
            query = {}
            if campus_id:
                query['campus'] = campus_id
            if category:
                query['category'] = category
            
            locations = list(self._db.campus_locations.find(query))
            return convert_doc(locations)
        except Exception as e:
            logger.error(f"Error getting locations: {e}")
            return []
    
    def get_all_locations(self) -> List[Dict]:
        """Get all locations (alias for get_campus_locations)."""
        return self.get_campus_locations()
    
    def get_locations_count(self) -> int:
        """Get total number of locations."""
        try:
            return self._db.campus_locations.count_documents({})
        except Exception as e:
            logger.error(f"Error getting locations count: {e}")
            return 0
    
    def add_campus_location(self, location_data: Dict) -> bool:
        """Add a new campus location."""
        try:
            campus_value = location_data.get('campus', '')
            location_data['campus'] = self._normalize_campus_code(campus_value)
            lat, lng = self._parse_coords(str(location_data.get('coords', '')))
            if lat or lng:
                location_data['lat'] = lat
                location_data['lng'] = lng
            location_data['created_at'] = datetime.utcnow()
            self._db.campus_locations.insert_one(location_data)
            return True
        except Exception as e:
            logger.error(f"Error adding location: {e}")
            return False

    def clear_campus_data(self) -> bool:
        """Remove all campus, location, and related routing data."""
        try:
            self._db.campus_locations.delete_many({})
            self._db.campuses.delete_many({})
            self._db.graph_nodes.delete_many({})
            self._db.graph_edges.delete_many({})
            self._db.paths.delete_many({})
            logger.info("Cleared all campus data from MongoDB")
            return True
        except Exception as e:
            logger.error(f"Error clearing campus data: {e}")
            return False
    
    # =========================================================================
    # BUILDING OPERATIONS (Admin CRUD)
    # =========================================================================
    
    def get_all_buildings(self, page: int = 1, per_page: int = 20, 
                          category: str = None, campus: str = None, 
                          search: str = None) -> tuple:
        """Get all buildings with pagination and filters."""
        try:
            query = {}
            
            if category:
                query['category'] = category
            if campus:
                query['campus'] = campus
            if search:
                query['name'] = {'$regex': search, '$options': 'i'}
            
            total = self._db.campus_locations.count_documents(query)
            buildings = list(
                self._db.campus_locations.find(query)
                .sort('created_at', -1)
                .skip((page - 1) * per_page)
                .limit(per_page)
            )
            
            return buildings, total
        except Exception as e:
            logger.error(f"Error getting buildings: {e}")
            return [], 0
    
    def get_building_by_id(self, building_id: str) -> Optional[Dict]:
        """Get a building by its ID."""
        try:
            from bson.objectid import ObjectId
            return self._db.campus_locations.find_one({'_id': ObjectId(building_id)})
        except Exception as e:
            logger.error(f"Error getting building: {e}")
            return None
    
    def add_building(self, name: str, category: str, campus: str, 
                     coords: str, description: str = '', 
                     is_active: bool = True,
                     entry_node_id: str = '') -> Optional[str]:
        """Add a new building."""
        try:
            # Check if database is connected
            if not self.is_connected():
                logger.error("Database not connected")
                print("DEBUG: Database not connected!")
                return None
            
            print(f"DEBUG DB: Adding building to MongoDB - name: {name}, category: {category}, campus: {campus}")

            campus_code = self._normalize_campus_code(campus)
            lat, lng = self._parse_coords(coords)
            
            building_data = {
                'name': name,
                'category': category,
                'campus': campus_code,
                'coords': coords,
                'lat': lat,
                'lng': lng,
                'description': description,
                'is_active': is_active,
                'entry_node_id': entry_node_id or '',
                'created_at': datetime.utcnow(),
                'updated_at': datetime.utcnow()
            }
            
            print(f"DEBUG DB: Building data: {building_data}")
            result = self._db.campus_locations.insert_one(building_data)
            print(f"DEBUG DB: Insert result: {result.inserted_id}")
            inserted = self._db.campus_locations.find_one({'_id': result.inserted_id})
            if not inserted:
                logger.error("Inserted building could not be verified in campus_locations")
                return None
            
            logger.info(f"Building added successfully: {name}")
            return str(result.inserted_id)
        except Exception as e:
            logger.error(f"Error adding building: {e}")
            print(f"DEBUG DB: Error adding building: {e}")
            return None
    
    def update_building(self, building_id: str, name: str, category: str, 
                        campus: str, coords: str, description: str = '',
                        is_active: bool = True,
                        entry_node_id: str = '') -> bool:
        """Update an existing building."""
        try:
            from bson.objectid import ObjectId

            campus_code = self._normalize_campus_code(campus)
            lat, lng = self._parse_coords(coords)
            
            update_data = {
                'name': name,
                'category': category,
                'campus': campus_code,
                'coords': coords,
                'lat': lat,
                'lng': lng,
                'description': description,
                'is_active': is_active,
                'entry_node_id': entry_node_id or '',
                'updated_at': datetime.utcnow()
            }
            
            result = self._db.campus_locations.update_one(
                {'_id': ObjectId(building_id)},
                {'$set': update_data}
            )
            return result.modified_count > 0
        except Exception as e:
            logger.error(f"Error updating building: {e}")
            return False
    
    def delete_building(self, building_id: str) -> bool:
        """Delete a building."""
        try:
            from bson.objectid import ObjectId
            result = self._db.campus_locations.delete_one({'_id': ObjectId(building_id)})
            return result.deleted_count > 0
        except Exception as e:
            logger.error(f"Error deleting building: {e}")
            return False
    
    def get_building_count_by_category(self) -> List[Dict]:
        """Get building count grouped by category."""
        try:
            pipeline = [
                {'$group': {'_id': '$category', 'count': {'$sum': 1}}},
                {'$sort': {'count': -1}}
            ]
            return list(self._db.campus_locations.aggregate(pipeline))
        except Exception as e:
            logger.error(f"Error getting category counts: {e}")
            return []
    
    def get_building_count_by_campus(self) -> List[Dict]:
        """Get building count grouped by campus."""
        try:
            pipeline = [
                {'$group': {'_id': '$campus', 'count': {'$sum': 1}}},
                {'$sort': {'count': -1}}
            ]
            return list(self._db.campus_locations.aggregate(pipeline))
        except Exception as e:
            logger.error(f"Error getting campus counts: {e}")
            return []
    
    def get_all_campuses(self) -> List[Dict]:
        """Get all campuses from the campuses collection."""
        try:
            return list(self._db.campuses.find({}))
        except Exception as e:
            logger.error(f"Error getting campuses: {e}")
            return []
    
    def add_campus(self, name: str, code: str = '', description: str = '', default_center_lat: float = 55.8738, default_center_lng: float = -4.4136, default_zoom: int = 15) -> bool:
        """Add a new campus."""
        try:
            print(f"DEBUG: add_campus called with name={name}, code={code}")
            print(f"DEBUG: DB connection status: {self.is_connected()}")
            print(f"DEBUG: DB object: {self._db}")
            
            # Check if database is connected
            if not self.is_connected():
                logger.error("Database not connected")
                print("DEBUG: Database not connected!")
                return False
            
            # Check if campus already exists
            existing = self._db.campuses.find_one({'code': code})
            print(f"DEBUG: Existing campus check: {existing}")
            if existing:
                logger.warning(f"Campus already exists: {code}")
                return False
            
            # Add the new campus
            campus_data = {
                'code': code,
                'name': name,
                'description': description,
                'default_center_lat': default_center_lat,
                'default_center_lng': default_center_lng,
                'default_zoom': default_zoom,
                'created_at': datetime.utcnow()
            }
            print(f"DEBUG: Inserting campus data: {campus_data}")
            
            result = self._db.campuses.insert_one(campus_data)
            print(f"DEBUG: Insert result: {result.inserted_id}")
            
            logger.info(f"Added new campus: {code}")
            return True
        except Exception as e:
            logger.error(f"Error adding campus: {e}")
            print(f"DEBUG: Error adding campus: {e}")
            return False
    
    def delete_campus(self, code: str) -> bool:
        """Delete a campus."""
        try:
            result = self._db.campuses.delete_one({'code': code})
            return result.deleted_count > 0
        except Exception as e:
            logger.error(f"Error deleting campus: {e}")
            return False
    
    def get_recent_buildings(self, limit: int = 10) -> List[Dict]:
        """Get recently added buildings."""
        try:
            return list(
                self._db.campus_locations.find()
                .sort('created_at', -1)
                .limit(limit)
            )
        except Exception as e:
            logger.error(f"Error getting recent buildings: {e}")
            return []

    def normalize_campus_location_codes(self) -> int:
        """Normalize campus values in campus_locations to canonical campus codes."""
        try:
            aliases = {
                'tewodros': 'tewodros',
                'tewodros campus': 'tewodros',
                '1111': 'tewodros',
                'maraki': 'maraki',
                'maraki campus': 'maraki',
                '333': 'maraki',
                'fasil': 'fasil',
                'fasil campus': 'fasil',
                '222': 'fasil',
                'teda': 'teda',
                'teda campus': 'teda',
                '444': 'teda',
            }
            updated = 0
            for doc in self._db.campus_locations.find({}, {'campus': 1}):
                current = str(doc.get('campus', '')).strip().lower()
                normalized = aliases.get(current)
                if normalized and normalized != doc.get('campus'):
                    self._db.campus_locations.update_one(
                        {'_id': doc['_id']},
                        {'$set': {'campus': normalized, 'updated_at': datetime.utcnow()}},
                    )
                    updated += 1
            if updated:
                logger.info("Normalized %s campus location records", updated)
            return updated
        except Exception as e:
            logger.error(f"Error normalizing campus locations: {e}")
            return 0

    # =========================================================================
    # GRAPH NODE / EDGE METHODS
    # =========================================================================

    def get_graph_nodes(self, campus: str = None) -> List[Dict]:
        """Get graph nodes, optionally filtered by campus."""
        try:
            query = {}
            if campus:
                query['campus'] = {'$in': self._campus_aliases(campus)}
            return list(self._db.graph_nodes.find(query).sort('name', 1))
        except Exception as e:
            logger.error(f"Error getting graph nodes: {e}")
            return []

    def get_graph_node_by_id(self, node_id: str) -> Optional[Dict]:
        """Get a graph node by id."""
        try:
            return self._db.graph_nodes.find_one({'_id': self._get_object_id(node_id)})
        except Exception as e:
            logger.error(f"Error getting graph node: {e}")
            return None

    def add_graph_node(self, name: str, campus: str, lat: float, lng: float,
                       node_type: str = 'junction', is_active: bool = True) -> Optional[str]:
        """Add a graph node."""
        try:
            result = self._db.graph_nodes.insert_one({
                'name': name,
                'campus': campus,
                'lat': lat,
                'lng': lng,
                'coords': f'{lat},{lng}',
                'node_type': node_type,
                'is_active': is_active,
                'created_at': datetime.utcnow(),
                'updated_at': datetime.utcnow(),
            })
            return str(result.inserted_id)
        except Exception as e:
            logger.error(f"Error adding graph node: {e}")
            return None

    def update_graph_node(self, node_id: str, **kwargs) -> bool:
        """Update a graph node."""
        try:
            update_data = dict(kwargs)
            if 'lat' in update_data and 'lng' in update_data:
                update_data['coords'] = f"{update_data['lat']},{update_data['lng']}"
            update_data['updated_at'] = datetime.utcnow()
            result = self._db.graph_nodes.update_one(
                {'_id': self._get_object_id(node_id)},
                {'$set': update_data},
            )
            return result.modified_count > 0
        except Exception as e:
            logger.error(f"Error updating graph node: {e}")
            return False

    def delete_graph_node(self, node_id: str) -> bool:
        """Delete a graph node and detach related references."""
        try:
            result = self._db.graph_nodes.delete_one({'_id': self._get_object_id(node_id)})
            if result.deleted_count <= 0:
                return False

            self._db.graph_edges.delete_many({
                '$or': [{'from_node_id': node_id}, {'to_node_id': node_id}]
            })
            self._db.campus_locations.update_many(
                {'entry_node_id': node_id},
                {'$set': {'entry_node_id': '', 'updated_at': datetime.utcnow()}},
            )
            return True
        except Exception as e:
            logger.error(f"Error deleting graph node: {e}")
            return False

    def get_graph_edges(self, campus: str = None) -> List[Dict]:
        """Get graph edges, optionally filtered by campus."""
        try:
            query = {}
            if campus:
                query['campus'] = {'$in': self._campus_aliases(campus)}
            return list(self._db.graph_edges.find(query).sort('name', 1))
        except Exception as e:
            logger.error(f"Error getting graph edges: {e}")
            return []

    def get_graph_edge_by_id(self, edge_id: str) -> Optional[Dict]:
        """Get a graph edge by id."""
        try:
            return self._db.graph_edges.find_one({'_id': self._get_object_id(edge_id)})
        except Exception as e:
            logger.error(f"Error getting graph edge: {e}")
            return None

    def add_graph_edge(self, from_node_id: str, to_node_id: str, coordinates: list,
                       steps: list, campus: str = '', name: str = '',
                       path_type: str = 'paved_path', total_distance: int = 0,
                       estimated_time: int = 0, is_accessible: bool = True,
                       is_bidirectional: bool = True, is_shortcut: bool = False) -> Optional[str]:
        """Add a graph edge between two nodes."""
        try:
            if total_distance == 0 and len(coordinates) > 1:
                total_distance = int(self._calculate_polyline_distance(coordinates))
            if estimated_time == 0 and total_distance > 0:
                estimated_time = max(1, int(round(total_distance / 80.0)))

            edge_data = {
                'name': name or f'{from_node_id} -> {to_node_id}',
                'campus': campus,
                'from_node_id': from_node_id,
                'to_node_id': to_node_id,
                'coordinates': coordinates,
                'steps': steps,
                'path_type': path_type,
                'total_distance': total_distance,
                'estimated_time': estimated_time,
                'is_accessible': is_accessible,
                'is_bidirectional': is_bidirectional,
                'is_shortcut': is_shortcut,
                'created_at': datetime.utcnow(),
                'updated_at': datetime.utcnow(),
            }
            result = self._db.graph_edges.insert_one(edge_data)
            inserted_id = str(result.inserted_id)
            inserted_edge = self._db.graph_edges.find_one({'_id': result.inserted_id})
            if not inserted_edge:
                logger.error(
                    "Graph edge insert did not persist in collection 'graph_edges': %s",
                    edge_data.get('name', inserted_id),
                )
                return None

            logger.info(
                "Graph edge stored in collection 'graph_edges': %s (%s -> %s), id=%s",
                inserted_edge.get('name', ''),
                inserted_edge.get('from_node_id', ''),
                inserted_edge.get('to_node_id', ''),
                inserted_id,
            )
            return inserted_id
        except Exception as e:
            logger.error(f"Error adding graph edge: {e}")
            return None

    def update_graph_edge(self, edge_id: str, **kwargs) -> bool:
        """Update a graph edge."""
        try:
            update_data = dict(kwargs)
            update_data['updated_at'] = datetime.utcnow()
            result = self._db.graph_edges.update_one(
                {'_id': self._get_object_id(edge_id)},
                {'$set': update_data},
            )
            return result.modified_count > 0
        except Exception as e:
            logger.error(f"Error updating graph edge: {e}")
            return False

    def delete_graph_edge(self, edge_id: str) -> bool:
        """Delete a graph edge."""
        try:
            object_id = self._get_object_id(edge_id)
            if not object_id:
                logger.warning("Delete graph edge called with invalid edge_id: %s", edge_id)
                return False

            existing_edge = self._db.graph_edges.find_one({'_id': object_id})
            if not existing_edge:
                logger.warning(
                    "Graph edge not found in collection 'graph_edges' for delete: %s",
                    edge_id,
                )
                return False

            result = self._db.graph_edges.delete_one({'_id': object_id})
            if result.deleted_count <= 0:
                logger.error(
                    "Graph edge delete did not remove document from collection 'graph_edges': %s",
                    edge_id,
                )
                return False

            still_exists = self._db.graph_edges.find_one({'_id': object_id})
            if still_exists:
                logger.error(
                    "Graph edge still exists after delete in collection 'graph_edges': %s",
                    edge_id,
                )
                return False

            logger.info(
                "Graph edge deleted from collection 'graph_edges': %s, id=%s",
                existing_edge.get('name', ''),
                edge_id,
            )
            return True
        except Exception as e:
            logger.error(f"Error deleting graph edge: {e}")
            return False

    def _parse_coords(self, coords: str) -> tuple:
        """Parse a coords string into a lat/lng tuple."""
        try:
            if coords and ',' in coords:
                parts = coords.split(',')
                return float(parts[0].strip()), float(parts[1].strip())
        except Exception:
            pass
        return 0.0, 0.0

    def _campus_aliases(self, campus: str) -> List[str]:
        """Return equivalent campus identifiers used across backend/frontend."""
        if not campus:
            return []

        campus_value = str(campus).strip()
        alias_groups = {
            '1111': {'1111', 'tewodros', 'tewodros campus'},
            'tewodros': {'1111', 'tewodros', 'tewodros campus'},
            'tewodros campus': {'1111', 'tewodros', 'tewodros campus'},
            '222': {'222', 'fasil', 'fasil campus'},
            'fasil': {'222', 'fasil', 'fasil campus'},
            'fasil campus': {'222', 'fasil', 'fasil campus'},
            '333': {'333', 'maraki', 'maraki campus'},
            'maraki': {'333', 'maraki', 'maraki campus'},
            'maraki campus': {'333', 'maraki', 'maraki campus'},
            '444': {'444', 'teda', 'teda campus'},
            'teda': {'444', 'teda', 'teda campus'},
            'teda campus': {'444', 'teda', 'teda campus'},
        }
        aliases = alias_groups.get(campus_value.lower(), {campus_value})
        return sorted(aliases)

    def _normalize_campus_code(self, campus: str) -> str:
        """Convert campus names or aliases to a canonical campus code."""
        if not campus:
            return ''
        campus_value = str(campus).strip().lower()
        canonical = {
            'tewodros': '1111',
            'tewodros campus': '1111',
            '1111': '1111',
            'maraki': '333',
            'maraki campus': '333',
            '333': '333',
            'fasil': '222',
            'fasil campus': '222',
            '222': '222',
            'teda': '444',
            'teda campus': '444',
            '444': '444',
        }
        return canonical.get(campus_value, campus_value)

    def _node_point(self, node: Optional[Dict]) -> Optional[List[float]]:
        """Extract a node coordinate as [lat, lng]."""
        if not node:
            return None
        try:
            return [float(node.get('lat', 0)), float(node.get('lng', 0))]
        except (TypeError, ValueError):
            return None

    def _calculate_distance_meters(self, lat1: float, lng1: float, lat2: float, lng2: float) -> float:
        """Calculate distance between two lat/lng points in meters."""
        earth_radius = 6371000.0
        d_lat = math.radians(lat2 - lat1)
        d_lng = math.radians(lng2 - lng1)
        a = (
            math.sin(d_lat / 2) ** 2
            + math.cos(math.radians(lat1))
            * math.cos(math.radians(lat2))
            * math.sin(d_lng / 2) ** 2
        )
        c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
        return earth_radius * c

    def _calculate_polyline_distance(self, coordinates: List[list]) -> float:
        """Calculate the total distance of a polyline."""
        total_distance = 0.0
        for index in range(1, len(coordinates)):
            lat1, lng1 = coordinates[index - 1]
            lat2, lng2 = coordinates[index]
            total_distance += self._calculate_distance_meters(lat1, lng1, lat2, lng2)
        return total_distance

    def _find_location_by_name(self, location_name: str, campus: str = None) -> Optional[Dict]:
        """Find a location by name, optionally filtered by campus."""
        try:
            normalized_name = self._normalize_location_name(location_name)
            if not normalized_name:
                return None

            query = {'name': normalized_name}
            if campus:
                query['campus'] = {'$in': self._campus_aliases(campus)}
            location = self._db.campus_locations.find_one(query)
            if location:
                return location

            insensitive_query = {
                'name': {
                    '$regex': f'^{normalized_name}$',
                    '$options': 'i',
                }
            }
            if campus:
                insensitive_query['campus'] = {'$in': self._campus_aliases(campus)}

            location = self._db.campus_locations.find_one(insensitive_query)
            if location:
                return location

            return self._db.campus_locations.find_one({
                'name': {
                    '$regex': f'^{normalized_name}$',
                    '$options': 'i',
                }
            })
        except Exception as e:
            logger.error(f"Error finding location by name: {e}")
            return None

    def _normalize_location_name(self, location_name: str) -> str:
        """Normalize a user or URL supplied location name for matching."""
        if not location_name:
            return ''
        return ' '.join(str(location_name).replace('_', ' ').split())

    def _find_nearest_graph_node(self, lat: float, lng: float, campus: str) -> Optional[Dict]:
        """Find the nearest graph node to a coordinate."""
        try:
            nodes = self.get_graph_nodes(campus=campus)
            nearest_node = None
            min_distance = float('inf')
            for node in nodes:
                if not node.get('is_active', True):
                    continue
                distance = self._calculate_distance_meters(
                    lat,
                    lng,
                    float(node.get('lat', 0)),
                    float(node.get('lng', 0)),
                )
                if distance < min_distance:
                    min_distance = distance
                    nearest_node = node
            return nearest_node
        except Exception as e:
            logger.error(f"Error finding nearest graph node: {e}")
            return None
    
    def get_all_categories(self) -> List[str]:
        """Get all unique categories from both custom categories and existing locations."""
        try:
            # Get categories from custom categories collection
            custom_categories = list(self._db.categories.find({}, {'name': 1, '_id': 0}))
            custom_cat_names = [c['name'] for c in custom_categories]
            
            # Get categories from campus_locations
            location_categories = self._db.campus_locations.distinct('category')
            
            # Combine and return unique sorted categories
            all_categories = sorted(set(custom_cat_names + list(location_categories)))
            return all_categories
        except Exception as e:
            logger.error(f"Error getting categories: {e}")
            return []
    
    def add_category(self, name: str, description: str = '', icon: str = '📍', color: str = '#3498db') -> bool:
        """Add a new category."""
        try:
            # Check if category already exists
            existing = self._db.categories.find_one({'name': name})
            if existing:
                logger.warning(f"Category already exists: {name}")
                return False
            
            # Add the new category
            self._db.categories.insert_one({
                'name': name,
                'description': description,
                'icon': icon,
                'color': color,
                'created_at': datetime.utcnow()
            })
            logger.info(f"Added new category: {name}")
            return True
        except Exception as e:
            logger.error(f"Error adding category: {e}")
            return False
    
    def delete_category(self, name: str) -> bool:
        """Delete a category."""
        try:
            result = self._db.categories.delete_one({'name': name})
            return result.deleted_count > 0
        except Exception as e:
            logger.error(f"Error deleting category: {e}")
            return False
    
    def search_locations(self, query: str) -> List[Dict]:
        """Search locations by name."""
        try:
            return list(self._db.campus_locations.find({
                'name': {'$regex': query, '$options': 'i'}
            }))
        except Exception as e:
            logger.error(f"Error searching locations: {e}")
            return []
    
    def initialize_default_locations(self) -> bool:
        """
        Backward-compatible reset hook.
        The app now starts empty and is managed entirely from the admin panel.
        """
        try:
            return self.clear_campus_data()
        except Exception as e:
            logger.error(f"Error initializing locations: {e}")
            return False
    
    # =========================================================================
    # ADMIN USER METHODS
    # =========================================================================
    
    def create_admin_user(self, username: str, password: str) -> bool:
        """Create a new admin user with hashed password."""
        try:
            from flask_bcrypt import Bcrypt
            bcrypt = Bcrypt()
            hashed_password = bcrypt.generate_password_hash(password).decode('utf-8')
            
            user = {
                'username': username,
                'password': hashed_password,
                'created_at': datetime.utcnow()
            }
            
            self._db.admin_users.insert_one(user)
            logger.info(f"Created admin user: {username}")
            return True
        except Exception as e:
            logger.error(f"Error creating admin user: {e}")
            return False
    
    def get_admin_user(self, username: str) -> Optional[Dict]:
        """Get admin user by username."""
        try:
            return self._db.admin_users.find_one({'username': username})
        except Exception as e:
            logger.error(f"Error getting admin user: {e}")
            return None
    
    def verify_password(self, username: str, password: str) -> bool:
        """Verify admin user password."""
        try:
            from flask_bcrypt import Bcrypt
            bcrypt = Bcrypt()
            
            user = self.get_admin_user(username)
            if not user:
                return False
            
            return bcrypt.check_password_hash(user['password'], password)
        except Exception as e:
            logger.error(f"Error verifying password: {e}")
            return False
    
    def initialize_default_admin(self, username: str = 'admin123', password: str = '123') -> bool:
        """Initialize default admin user if not exists."""
        try:
            existing_user = self.get_admin_user(username)
            if existing_user:
                logger.info(f"Admin user '{username}' already exists")
                return True
            
            return self.create_admin_user(username, password)
        except Exception as e:
            logger.error(f"Error initializing default admin: {e}")
            return False
    
    def update_admin_password(self, username: str, new_password: str) -> bool:
        """Update admin user password."""
        try:
            from flask_bcrypt import Bcrypt
            bcrypt = Bcrypt()

            user = self.get_admin_user(username)
            if not user:
                return False

            hashed_password = bcrypt.generate_password_hash(new_password).decode('utf-8')
            self._db.admin_users.update_one(
                {'username': username},
                {'$set': {'password': hashed_password}}
            )
            return True
        except Exception as e:
            logger.error(f"Error updating admin password: {e}")
            return False

    # =========================================================================
    # USER LOCATION REQUEST METHODS (for Telegram bot)
    # =========================================================================

    def is_location_requested(self, user_id: str) -> bool:
        """
        Check if a location request is pending for a user.

        Args:
            user_id: User ID to check

        Returns:
            True if location request is pending, False otherwise
        """
        try:
            # Check if there's a pending location request for this user
            request = self._db.location_requests.find_one({
                'user_id': user_id,
                'status': 'pending'
            })
            return request is not None
        except Exception as e:
            logger.error(f"Error checking location request: {e}")
            return False

    def submit_user_location(self, user_id: str, coords: str, location_name: str) -> bool:
        """
        Submit user location in response to a location request.

        Args:
            user_id: User ID
            coords: Coordinates string (lat,lng)
            location_name: Location name

        Returns:
            True if successful, False otherwise
        """
        try:
            # Update user location
            self._db.users.update_one(
                {'user_id': user_id},
                {
                    '$set': {
                        'current_location': {
                            'coords': coords,
                            'location_name': location_name,
                            'timestamp': datetime.utcnow()
                        }
                    }
                },
                upsert=True
            )

            # Mark location request as completed
            self._db.location_requests.update_one(
                {'user_id': user_id, 'status': 'pending'},
                {
                    '$set': {
                        'status': 'completed',
                        'completed_at': datetime.utcnow(),
                        'location_data': {
                            'coords': coords,
                            'location_name': location_name
                        }
                    }
                }
            )

            logger.info(f"Location submitted for user: {user_id}")
            return True
        except Exception as e:
            logger.error(f"Error submitting user location: {e}")
            return False

    def update_user_location(self, user_id: str, coords: str, username: str) -> bool:
        """
        Update user's current location.

        Args:
            user_id: User ID
            coords: Coordinates string
            username: Username

        Returns:
            True if successful, False otherwise
        """
        try:
            # Parse coordinates
            lat, lng = 0, 0
            if coords and ',' in coords:
                parts = coords.split(',')
                try:
                    lat = float(parts[0])
                    lng = float(parts[1])
                except:
                    pass

            # Update or insert user location
            self._db.users.update_one(
                {'user_id': user_id},
                {
                    '$set': {
                        'username': username,
                        'current_location': {
                            'coords': coords,
                            'lat': lat,
                            'lng': lng,
                            'timestamp': datetime.utcnow()
                        },
                        'updated_at': datetime.utcnow()
                    }
                },
                upsert=True
            )

            logger.info(f"Location updated for user: {user_id}")
            return True
        except Exception as e:
            logger.error(f"Error updating user location: {e}")
            return False
        """Update admin user password."""
        try:
            from flask_bcrypt import Bcrypt
            bcrypt = Bcrypt()
            hashed_password = bcrypt.generate_password_hash(new_password).decode('utf-8')
            
            result = self._db.admin_users.update_one(
                {'username': username},
                {'$set': {'password': hashed_password}}
            )
            return result.modified_count > 0
        except Exception as e:
            logger.error(f"Error updating admin password: {e}")
            return False
    
    def create_sms_verification(self, username: str, phone: str, code: str) -> bool:
        """Create or update SMS verification code for admin user."""
        try:
            # Delete any existing codes for this username
            self._db.sms_verifications.delete_many({'username': username})
            
            # Create new verification record
            verification = {
                'username': username,
                'phone': phone,
                'code': code,
                'attempts': 0,
                'created_at': datetime.utcnow(),
                'expires_at': datetime.utcnow() + timedelta(minutes=10)
            }
            
            self._db.sms_verifications.insert_one(verification)
            logger.info(f"Created SMS verification for {username}")
            return True
        except Exception as e:
            logger.error(f"Error creating SMS verification: {e}")
            return False
    
    def verify_sms_code(self, username: str, code: str) -> bool:
        """Verify SMS code for admin user."""
        try:
            verification = self._db.sms_verifications.find_one({
                'username': username,
                'code': code
            })
            
            if not verification:
                return False
            
            # Check if expired
            if datetime.utcnow() > verification['expires_at']:
                self._db.sms_verifications.delete_one({'username': username})
                return False
            
            # Check attempts
            if verification['attempts'] >= 3:
                self._db.sms_verifications.delete_one({'username': username})
                return False
            
            # Delete the code after successful verification
            self._db.sms_verifications.delete_one({'username': username})
            return True
        except Exception as e:
            logger.error(f"Error verifying SMS code: {e}")
            return False
    
    def increment_sms_attempts(self, username: str) -> int:
        """Increment failed attempt counter for SMS verification."""
        try:
            result = self._db.sms_verifications.update_one(
                {'username': username},
                {'$inc': {'attempts': 1}}
            )
            verification = self._db.sms_verifications.find_one({'username': username})
            return verification['attempts'] if verification else 0
        except Exception as e:
            logger.error(f"Error incrementing SMS attempts: {e}")
            return 0

    def _reverse_graph_steps(self, steps: List[Dict]) -> List[Dict]:
        """Reverse step order and swap simple left/right instructions."""
        reversed_steps = []
        for step in reversed(steps):
            reversed_step = dict(step)
            instruction = reversed_step.get('instruction', '')
            if isinstance(instruction, str):
                lowered = instruction.lower()
                if 'left' in lowered:
                    reversed_step['instruction'] = instruction.replace('left', 'RIGHT').replace('Left', 'RIGHT').replace('RIGHT', 'right')
                elif 'right' in lowered:
                    reversed_step['instruction'] = instruction.replace('right', 'LEFT').replace('Right', 'LEFT').replace('LEFT', 'left')
                elif 'turn' in lowered:
                    reversed_step['instruction'] = 'Turn around'

            start_point = reversed_step.get('start_point')
            end_point = reversed_step.get('end_point')
            if start_point is not None and end_point is not None:
                reversed_step['start_point'] = end_point
                reversed_step['end_point'] = start_point
            reversed_steps.append(reversed_step)

        return reversed_steps

    def _build_directed_graph_edge(self, edge: Dict, from_node_id: str, to_node_id: str) -> Dict:
        """Build an edge oriented from from_node_id to to_node_id."""
        from_node = self.get_graph_node_by_id(from_node_id)
        to_node = self.get_graph_node_by_id(to_node_id)
        from_point = self._node_point(from_node)
        to_point = self._node_point(to_node)

        if edge.get('from_node_id') == from_node_id and edge.get('to_node_id') == to_node_id:
            coordinates = [list(coord) for coord in edge.get('coordinates', [])]
            if from_point:
                if coordinates:
                    coordinates[0] = from_point
                else:
                    coordinates.append(from_point)
            if to_point:
                if coordinates:
                    coordinates[-1] = to_point
                else:
                    coordinates.append(to_point)
            return {
                '_id': edge.get('_id'),
                'from_node_id': from_node_id,
                'to_node_id': to_node_id,
                'name': edge.get('name', ''),
                'campus': edge.get('campus', ''),
                'coordinates': coordinates,
                'steps': [dict(step) for step in edge.get('steps', [])],
                'path_type': edge.get('path_type', 'paved_path'),
                'total_distance': edge.get('total_distance', 0),
                'estimated_time': edge.get('estimated_time', 0),
                'is_accessible': edge.get('is_accessible', True),
                'is_bidirectional': edge.get('is_bidirectional', True),
                'is_shortcut': edge.get('is_shortcut', False),
            }

        coordinates = [list(coord) for coord in reversed(edge.get('coordinates', []))]
        if from_point:
            if coordinates:
                coordinates[0] = from_point
            else:
                coordinates.append(from_point)
        if to_point:
            if coordinates:
                coordinates[-1] = to_point
            else:
                coordinates.append(to_point)

        return {
            '_id': edge.get('_id'),
            'from_node_id': from_node_id,
            'to_node_id': to_node_id,
            'name': edge.get('name', ''),
            'campus': edge.get('campus', ''),
            'coordinates': coordinates,
            'steps': self._reverse_graph_steps(edge.get('steps', [])),
            'path_type': edge.get('path_type', 'paved_path'),
            'total_distance': edge.get('total_distance', 0),
            'estimated_time': edge.get('estimated_time', 0),
            'is_accessible': edge.get('is_accessible', True),
            'is_bidirectional': edge.get('is_bidirectional', True),
            'is_shortcut': edge.get('is_shortcut', False),
        }

    def _merge_graph_segments(self, segments: List[Dict], start_location: Dict,
                              end_location: Dict, start_node: Dict,
                              destination_node: Dict) -> Dict:
        """Merge graph edge segments into a route payload."""
        geometry = []
        steps = []
        total_distance = 0
        total_time = 0
        edge_names = []

        for segment in segments:
            self._append_segment_geometry(geometry, segment.get('coordinates', []))
            steps.extend([dict(step) for step in segment.get('steps', [])])
            total_distance += segment.get('total_distance', 0) or 0
            total_time += segment.get('estimated_time', 0) or 0
            if segment.get('name'):
                edge_names.append(segment['name'])

        start_lat, start_lng = self._parse_coords(start_location.get('coords', ''))
        start_node_point = self._node_point(start_node)
        if start_node_point and (start_lat or start_lng):
            connector_distance = self._calculate_distance_meters(
                start_lat,
                start_lng,
                start_node_point[0],
                start_node_point[1],
            )
            if connector_distance > 1:
                geometry = [[start_lat, start_lng]] + geometry
                total_distance += connector_distance
                total_time += max(1, int(round(connector_distance / 80.0)))
            elif not geometry:
                geometry = [[start_lat, start_lng], start_node_point]

        end_lat, end_lng = self._parse_coords(end_location.get('coords', ''))
        destination_node_point = self._node_point(destination_node)
        if destination_node_point and (end_lat or end_lng):
            connector_distance = self._calculate_distance_meters(
                destination_node_point[0],
                destination_node_point[1],
                end_lat,
                end_lng,
            )
            if connector_distance > 1:
                self._append_segment_geometry(geometry, [destination_node_point, [end_lat, end_lng]])
                total_distance += connector_distance
                total_time += max(1, int(round(connector_distance / 80.0)))
            elif not geometry:
                geometry = [destination_node_point, [end_lat, end_lng]]

        return {
            'from_location': start_location.get('name', start_node.get('name', 'Current Location')),
            'to_location': end_location.get('name', destination_node.get('name', 'Destination')),
            'path_name': ' -> '.join(edge_names) if edge_names else f"{start_location.get('name', 'Current Location')} to {end_location.get('name', 'Destination')}",
            'coordinates': geometry,
            'steps': steps,
            'path_type': 'graph_path',
            'total_distance': total_distance,
            'estimated_time': total_time,
            'is_accessible': all(segment.get('is_accessible', True) for segment in segments),
            'is_shortcut': any(segment.get('is_shortcut', False) for segment in segments),
            'segment_count': len(segments),
            'segments': segments,
            'start_node_id': str(start_node.get('_id', '')),
            'destination_node_id': str(destination_node.get('_id', '')),
        }

    def _find_graph_route_between_nodes(self, start_node: Dict, destination_node: Dict) -> Optional[List[Dict]]:
        """Find the lowest-cost route between two graph nodes."""
        start_node_id = str(start_node.get('_id', ''))
        destination_node_id = str(destination_node.get('_id', ''))
        campus_value = start_node.get('campus') or destination_node.get('campus')

        if not start_node_id or not destination_node_id or not campus_value:
            return None

        all_edges = self.get_graph_edges(campus=campus_value)
        if not all_edges:
            return None

        adjacency = {}
        for edge in all_edges:
            if not edge.get('from_node_id') or not edge.get('to_node_id'):
                continue

            forward = self._build_directed_graph_edge(
                edge,
                edge.get('from_node_id', ''),
                edge.get('to_node_id', ''),
            )
            adjacency.setdefault(forward['from_node_id'], []).append((forward['to_node_id'], forward))

            if edge.get('is_bidirectional', True):
                backward = self._build_directed_graph_edge(
                    edge,
                    edge.get('to_node_id', ''),
                    edge.get('from_node_id', ''),
                )
                adjacency.setdefault(backward['from_node_id'], []).append((backward['to_node_id'], backward))

        if start_node_id not in adjacency:
            return None

        heap = [(0, 0, start_node_id)]
        best_costs = {start_node_id: (0, 0)}
        previous = {start_node_id: None}

        while heap:
            total_distance, total_time, current_node_id = heapq.heappop(heap)
            best_distance, best_time = best_costs.get(current_node_id, (float('inf'), float('inf')))

            if (total_distance, total_time) > (best_distance, best_time):
                continue

            if current_node_id == destination_node_id:
                segments = []
                trace_node_id = destination_node_id
                while previous.get(trace_node_id) is not None:
                    parent_node_id, segment = previous[trace_node_id]
                    segments.append(segment)
                    trace_node_id = parent_node_id
                segments.reverse()
                return segments

            for next_node_id, segment in adjacency.get(current_node_id, []):
                segment_distance = segment.get('total_distance', 0) or 0
                segment_time = segment.get('estimated_time', 0) or 0
                next_cost = (total_distance + segment_distance, total_time + segment_time)
                known_cost = best_costs.get(next_node_id)

                if known_cost is not None and next_cost >= known_cost:
                    continue

                best_costs[next_node_id] = next_cost
                previous[next_node_id] = (current_node_id, segment)
                heapq.heappush(heap, (next_cost[0], next_cost[1], next_node_id))

        return None

    def find_graph_route_by_locations(self, from_location_name: str, to_location_name: str,
                                      campus: str = None) -> Optional[Dict]:
        """Find a route between two named locations using graph edges."""
        try:
            from_location = self._find_location_by_name(from_location_name, campus=campus)
            to_location = self._find_location_by_name(to_location_name, campus=campus)
            if not from_location or not to_location:
                return None

            campus_value = (
                from_location.get('campus')
                or to_location.get('campus')
                or campus
            )
            if not campus_value:
                return None

            start_node_id = from_location.get('entry_node_id', '')
            start_node = self.get_graph_node_by_id(start_node_id) if start_node_id else None
            if not start_node:
                from_lat, from_lng = self._parse_coords(from_location.get('coords', ''))
                start_node = self._find_nearest_graph_node(from_lat, from_lng, campus_value)
                if not start_node:
                    return None

            destination_node_id = to_location.get('entry_node_id', '')
            destination_node = self.get_graph_node_by_id(destination_node_id) if destination_node_id else None
            if not destination_node:
                to_lat, to_lng = self._parse_coords(to_location.get('coords', ''))
                destination_node = self._find_nearest_graph_node(to_lat, to_lng, campus_value)
                if not destination_node:
                    return None

            if str(start_node.get('_id', '')) == str(destination_node.get('_id', '')):
                from_lat, from_lng = self._parse_coords(from_location.get('coords', ''))
                to_lat, to_lng = self._parse_coords(to_location.get('coords', ''))
                return {
                    'from_location': from_location.get('name', from_location_name),
                    'to_location': to_location.get('name', to_location_name),
                    'path_name': f"{from_location.get('name', from_location_name)} to {to_location.get('name', to_location_name)}",
                    'coordinates': [[from_lat, from_lng], [to_lat, to_lng]],
                    'steps': [],
                    'path_type': 'graph_path',
                    'total_distance': self._calculate_distance_meters(from_lat, from_lng, to_lat, to_lng),
                    'estimated_time': max(1, int(round(self._calculate_distance_meters(from_lat, from_lng, to_lat, to_lng) / 80.0))),
                    'is_accessible': True,
                    'is_shortcut': False,
                    'segment_count': 0,
                    'segments': [],
                    'start_node_id': str(start_node.get('_id', '')),
                    'destination_node_id': str(destination_node.get('_id', '')),
                }

            segments = self._find_graph_route_between_nodes(start_node, destination_node)
            if not segments:
                return None

            return self._merge_graph_segments(
                segments,
                start_location=from_location,
                end_location=to_location,
                start_node=start_node,
                destination_node=destination_node,
            )
        except Exception as e:
            logger.error(f"Error finding graph route by locations: {e}")
            return None

    def find_graph_route(self, start_lat: float, start_lng: float,
                         destination_name: str, campus: str = None) -> Optional[Dict]:
        """Find the shortest route on the graph network."""
        try:
            destination = self._find_location_by_name(destination_name, campus=campus)
            if not destination:
                return None

            campus_value = destination.get('campus') or campus
            if not campus_value:
                return None

            destination_node_id = destination.get('entry_node_id', '')
            destination_node = self.get_graph_node_by_id(destination_node_id) if destination_node_id else None
            if not destination_node:
                dest_lat, dest_lng = self._parse_coords(destination.get('coords', ''))
                destination_node = self._find_nearest_graph_node(dest_lat, dest_lng, campus_value)
                if not destination_node:
                    return None
                destination_node_id = str(destination_node.get('_id'))

            start_node = self._find_nearest_graph_node(start_lat, start_lng, campus_value)
            if not start_node:
                return None

            start_node_id = str(start_node.get('_id'))
            if not start_node_id or not destination_node_id:
                return None

            if start_node_id == destination_node_id:
                return {
                    'from_location': start_node.get('name', 'Current Location'),
                    'to_location': destination.get('name', 'Destination'),
                    'path_name': f"{start_node.get('name', 'Current Location')} to {destination.get('name', 'Destination')}",
                    'coordinates': [[start_lat, start_lng], [float(destination_node.get('lat', 0)), float(destination_node.get('lng', 0))]],
                    'steps': [],
                    'path_type': 'graph_path',
                    'total_distance': 0,
                    'estimated_time': 0,
                    'is_accessible': True,
                    'is_shortcut': False,
                    'segment_count': 0,
                    'segments': [],
                    'start_node_id': start_node_id,
                    'destination_node_id': destination_node_id,
                }

            segments = self._find_graph_route_between_nodes(start_node, destination_node)
            if not segments:
                return None

            start_location = {
                'name': start_node.get('name', 'Current Location'),
                'coords': f'{start_lat},{start_lng}',
            }
            return self._merge_graph_segments(
                segments,
                start_location=start_location,
                end_location=destination,
                start_node=start_node,
                destination_node=destination_node,
            )
        except Exception as e:
            logger.error(f"Error finding graph route: {e}")
            return None
    
    # =========================================================================
    # =========================================================================
    # PATH MANAGEMENT METHODS
    # =========================================================================
    
    def add_path(self, from_location: str, to_location: str, path_name: str, 
              coordinates: list, steps: list, path_type: str = 'paved_path',
              total_distance: int = 0, estimated_time: int = 0,
              is_accessible: bool = True, is_shortcut: bool = False) -> bool:
        """
        Add a new path between two locations.
        
        Args:
            from_location: Name/ID of starting location
            to_location: Name/ID of destination
            path_name: Name for this path
            coordinates: List of [lat, lng] pairs
            steps: List of step dictionaries with instructions
            path_type: Type of path (paved_path, shortcut, accessible)
            total_distance: Total distance in meters
            estimated_time: Estimated time in minutes
            is_accessible: Wheelchair accessible
            is_shortcut: Is this a shortcut route
            
        Returns:
            True if successful, False otherwise
        """
        try:
            from datetime import datetime
            path_data = {
                'from_location': from_location,
                'to_location': to_location,
                'path_name': path_name,
                'coordinates': coordinates,
                'steps': steps,
                'path_type': path_type,
                'total_distance': total_distance,
                'estimated_time': estimated_time,
                'is_accessible': is_accessible,
                'is_shortcut': is_shortcut,
                'created_at': datetime.utcnow(),
                'updated_at': datetime.utcnow()
            }
            
            self._db.campus_paths.insert_one(path_data)
            logger.info(f"Added path: {path_name} ({from_location} -> {to_location})")
            return True
        except Exception as e:
            logger.error(f"Error adding path: {e}")
            return False
    
    def get_all_paths(self) -> list:
        """Get all paths from database."""
        try:
            return list(self._db.campus_paths.find({}))
        except Exception as e:
            logger.error(f"Error getting paths: {e}")
            return []
    
    def get_path_by_id(self, path_id: str) -> Optional[Dict]:
        """Get a specific path by ID."""
        try:
            return self._db.campus_paths.find_one({'_id': self._get_object_id(path_id)})
        except Exception as e:
            logger.error(f"Error getting path: {e}")
            return None
    
    def get_path_between(self, from_location: str, to_location: str) -> Optional[Dict]:
        """
        Get path between two locations.
        
        Args:
            from_location: Starting location name/ID
            to_location: Destination location name/ID
            
        Returns:
            Path data if found, None otherwise
        """
        try:
            # Try to find exact match
            path = self._db.campus_paths.find_one({
                'from_location': from_location,
                'to_location': to_location
            })
            
            if path:
                return path
            
            # Try reverse direction
            path = self._db.campus_paths.find_one({
                'from_location': to_location,
                'to_location': from_location
            })
            
            if path:
                # Reverse coordinates and steps for return path
                reversed_coords = list(reversed(path.get('coordinates', [])))
                reversed_steps = list(reversed(path.get('steps', [])))
                
                # Update instructions for reverse direction
                for step in reversed_steps:
                    instruction = step.get('instruction', '')
                    if 'left' in instruction.lower():
                        step['instruction'] = instruction.replace('left', 'RIGHT')
                    elif 'right' in instruction.lower():
                        step['instruction'] = instruction.replace('right', 'LEFT')
                    elif 'Turn' in instruction:
                        step['instruction'] = f"Turn around"
                
                return {
                    '_id': path.get('_id'),
                    'from_location': from_location,
                    'to_location': to_location,
                    'path_name': path.get('path_name', ''),
                    'coordinates': reversed_coords,
                    'steps': reversed_steps,
                    'path_type': path.get('path_type', 'paved_path'),
                    'total_distance': path.get('total_distance', 0),
                    'estimated_time': path.get('estimated_time', 0),
                    'is_accessible': path.get('is_accessible', True),
                    'is_shortcut': path.get('is_shortcut', False)
                }
            
            return None
        except Exception as e:
            logger.error(f"Error getting path between locations: {e}")
            return None

    def _build_directed_path(self, path: Dict, from_location: str, to_location: str) -> Dict:
        """Build a path oriented from from_location to to_location."""
        if path.get('from_location') == from_location and path.get('to_location') == to_location:
            return {
                '_id': path.get('_id'),
                'from_location': from_location,
                'to_location': to_location,
                'path_name': path.get('path_name', ''),
                'coordinates': [list(coord) for coord in path.get('coordinates', [])],
                'steps': [dict(step) if isinstance(step, dict) else {'instruction': str(step)} for step in path.get('steps', [])],
                'path_type': path.get('path_type', 'paved_path'),
                'total_distance': path.get('total_distance', 0),
                'estimated_time': path.get('estimated_time', 0),
                'is_accessible': path.get('is_accessible', True),
                'is_shortcut': path.get('is_shortcut', False)
            }

        reversed_steps = []
        for step in reversed(path.get('steps', [])):
            if isinstance(step, dict):
                reversed_step = dict(step)
                instruction = reversed_step.get('instruction', '')
            else:
                reversed_step = {'instruction': str(step)}
                instruction = str(step)
            if isinstance(instruction, str):
                lowered = instruction.lower()
                if 'left' in lowered:
                    reversed_step['instruction'] = instruction.replace('left', 'RIGHT').replace('Left', 'RIGHT').replace('RIGHT', 'right')
                elif 'right' in lowered:
                    reversed_step['instruction'] = instruction.replace('right', 'LEFT').replace('Right', 'LEFT').replace('LEFT', 'left')
                elif 'turn' in lowered:
                    reversed_step['instruction'] = 'Turn around'
            reversed_steps.append(reversed_step)

        return {
            '_id': path.get('_id'),
            'from_location': from_location,
            'to_location': to_location,
            'path_name': path.get('path_name', ''),
            'coordinates': [list(coord) for coord in reversed(path.get('coordinates', []))],
            'steps': reversed_steps,
            'path_type': path.get('path_type', 'paved_path'),
            'total_distance': path.get('total_distance', 0),
            'estimated_time': path.get('estimated_time', 0),
            'is_accessible': path.get('is_accessible', True),
            'is_shortcut': path.get('is_shortcut', False)
        }

    def _append_segment_geometry(self, merged_geometry: List[list], segment_geometry: List[list]) -> None:
        """Append segment geometry while avoiding duplicate join points."""
        if not segment_geometry:
            return

        if not merged_geometry:
            merged_geometry.extend([list(coord) for coord in segment_geometry])
            return

        next_points = [list(coord) for coord in segment_geometry]
        if merged_geometry[-1] == next_points[0]:
            next_points = next_points[1:]
        merged_geometry.extend(next_points)

    def _merge_path_segments(self, segments: List[Dict]) -> Dict:
        """Merge multiple path segments into a single route payload."""
        geometry = []
        steps = []
        total_distance = 0
        total_time = 0
        path_names = []
        path_types = []
        is_accessible = True
        is_shortcut = False

        for segment in segments:
            self._append_segment_geometry(geometry, segment.get('coordinates', []))
            steps.extend([dict(step) for step in segment.get('steps', [])])
            total_distance += segment.get('total_distance', 0) or 0
            total_time += segment.get('estimated_time', 0) or 0
            if segment.get('path_name'):
                path_names.append(segment['path_name'])
            if segment.get('path_type'):
                path_types.append(segment['path_type'])
            is_accessible = is_accessible and segment.get('is_accessible', True)
            is_shortcut = is_shortcut or segment.get('is_shortcut', False)

        first_segment = segments[0]
        last_segment = segments[-1]

        return {
            'from_location': first_segment.get('from_location'),
            'to_location': last_segment.get('to_location'),
            'path_name': ' -> '.join(path_names) if path_names else f"{first_segment.get('from_location')} to {last_segment.get('to_location')}",
            'coordinates': geometry,
            'steps': steps,
            'path_type': path_types[0] if len(set(path_types)) == 1 and path_types else 'connected_path',
            'total_distance': total_distance,
            'estimated_time': total_time,
            'is_accessible': is_accessible,
            'is_shortcut': is_shortcut,
            'segment_count': len(segments),
            'segments': []  # Don't include segments to avoid circular references
        }

    def find_connected_path(self, from_location: str, to_location: str) -> Optional[Dict]:
        """
        Find the shortest connected route across multiple saved path segments.

        Returns:
            A merged path dictionary if a connected route is found, None otherwise.
        """
        try:
            if not from_location or not to_location:
                return None

            direct_path = self.get_path_between(from_location, to_location)
            if direct_path:
                direct_path['segment_count'] = 1
                direct_path['segments'] = []  # Don't include self-referencing segments
                return direct_path

            all_paths = self.get_all_paths()
            if not all_paths:
                return None

            adjacency = {}
            for path in all_paths:
                source = path.get('from_location')
                destination = path.get('to_location')
                if not source or not destination:
                    continue

                forward = self._build_directed_path(path, source, destination)
                backward = self._build_directed_path(path, destination, source)
                adjacency.setdefault(source, []).append((destination, forward))
                adjacency.setdefault(destination, []).append((source, backward))

            if from_location not in adjacency or to_location not in adjacency:
                return None

            heap = [(0, 0, from_location, [])]
            best_costs = {from_location: (0, 0)}

            while heap:
                total_distance, total_time, current_location, segments = heapq.heappop(heap)
                best_distance, best_time = best_costs.get(current_location, (float('inf'), float('inf')))

                if (total_distance, total_time) > (best_distance, best_time):
                    continue

                if current_location == to_location:
                    return self._merge_path_segments(segments)

                for next_location, segment in adjacency.get(current_location, []):
                    segment_distance = segment.get('total_distance', 0) or 0
                    segment_time = segment.get('estimated_time', 0) or 0
                    next_cost = (total_distance + segment_distance, total_time + segment_time)
                    known_cost = best_costs.get(next_location)

                    if known_cost is not None and next_cost >= known_cost:
                        continue

                    best_costs[next_location] = next_cost
                    heapq.heappush(
                        heap,
                        (next_cost[0], next_cost[1], next_location, segments + [segment])
                    )

            return None
        except Exception as e:
            logger.error(f"Error finding connected path: {e}")
            return None
    
    def update_path(self, path_id: str, **kwargs) -> bool:
        """
        Update a path with new data.
        
        Args:
            path_id: ID of path to update
            **kwargs: Fields to update
            
        Returns:
            True if successful, False otherwise
        """
        try:
            from datetime import datetime
            kwargs['updated_at'] = datetime.utcnow()
            
            result = self._db.campus_paths.update_one(
                {'_id': self._get_object_id(path_id)},
                {'$set': kwargs}
            )
            
            return result.modified_count > 0
        except Exception as e:
            logger.error(f"Error updating path: {e}")
            return False
    
    def delete_path(self, path_id: str) -> bool:
        """
        Delete a path from database.
        
        Args:
            path_id: ID of path to delete
            
        Returns:
            True if successful, False otherwise
        """
        try:
            result = self._db.campus_paths.delete_one({'_id': self._get_object_id(path_id)})
            logger.info(f"Deleted path: {path_id}")
            return result.deleted_count > 0
        except Exception as e:
            logger.error(f"Error deleting path: {e}")
            return False
    
    def get_paths_from_location(self, from_location: str) -> list:
        """
        Get all paths starting from a specific location.
        
        Args:
            from_location: Starting location name/ID
            
        Returns:
            List of paths
        """
        try:
            return list(self._db.campus_paths.find({'from_location': from_location}))
        except Exception as e:
            logger.error(f"Error getting paths from location: {e}")
            return []
    
    # HELPER METHODS
    # =========================================================================
    
    def _get_object_id(self, id_str: str):
        """Convert string to MongoDB ObjectId."""
        from bson.objectid import ObjectId
        try:
            return ObjectId(id_str)
        except:
            return None
    
    def close(self):
        """Close database connection."""
        if self._client:
            self._client.close()
            logger.info("MongoDB connection closed")


# Create global database instance
db = Database()
