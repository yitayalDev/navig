"""
Secure Configuration Module for UOG Student Navigation Bot
Handles environment variables and sensitive configuration securely.
"""
import os
from pathlib import Path
from typing import Optional, List
from dotenv import load_dotenv

# Load environment variables from .env file
env_path = Path(__file__).parent.parent / '.env'
load_dotenv(env_path)


class Config:
    """Configuration class for the bot."""
    
    # Telegram Bot Configuration
    TELEGRAM_BOT_TOKEN: Optional[str] = os.getenv('TELEGRAM_BOT_TOKEN')
    
    # Security
    ADMIN_USER_IDS: str = os.getenv('ADMIN_USER_IDS', '')
    ADMIN_IDS_LIST: List[int] = [
        int(uid.strip()) for uid in ADMIN_USER_IDS.split(',') if uid.strip()
    ] if ADMIN_USER_IDS else []
    
    # API Keys (for future use)
    MAPS_API_KEY: Optional[str] = os.getenv('MAPS_API_KEY')
    
    # SDMR Server for shortest path routing
    # Default: OSRM public server
    # Can be set to a custom SDMR server URL
    SDMR_SERVER: Optional[str] = os.getenv('SDMR_SERVER', 'http://router.project-osrm.org')
    
    # Flask Server URL (for webhook mode)
    FLASK_SERVER_URL: Optional[str] = os.getenv('FLASK_SERVER_URL')
    
    # MongoDB Configuration
    # Check multiple environment variable names for compatibility
    _mongo_uri = os.getenv('MONGODB_URI') or os.getenv('MONGO_URI') or os.getenv('MONGODB_URL')
    
    # Only use localhost fallback in development, not production
    is_production = os.getenv('RENDER') or os.getenv('PORT')
    if not _mongo_uri and not is_production:
        _mongo_uri = 'mongodb://localhost:27017/uog_navigator'
    
    MONGODB_URI: Optional[str] = _mongo_uri
    
    # Get DB name from env var OR extract from URI
    _mongo_db = os.getenv('MONGODB_DB_NAME') or os.getenv('MONGO_DB') or os.getenv('MONGODB_DATABASE')
    if not _mongo_db:
        # Try to extract database name from URI
        if _mongo_uri and '/' in _mongo_uri:
            # Format: mongodb+srv://user:pass@host/dbname?params
            _mongo_db = _mongo_uri.split('/')[-1].split('?')[0] or 'uog_navigator'
        elif not is_production:
            _mongo_db = 'uog_navigator'
        else:
            _mongo_db = 'uog_navigator'  # Default for production
    
    MONGODB_DB_NAME: Optional[str] = _mongo_db
    
    @classmethod
    def validate(cls) -> bool:
        """Validate required configuration."""
        # Telegram bot is optional now - just warn, don't fail
        if not cls.TELEGRAM_BOT_TOKEN:
            print("WARNING: TELEGRAM_BOT_TOKEN not set - Telegram bot will be disabled")
        return True
    
    @classmethod
    def get_bot_token(cls) -> Optional[str]:
        """Get bot token (may be None if not configured)."""
        return cls.TELEGRAM_BOT_TOKEN


# University of Gondar Campus Locations Data
class CampusData:
    """Static data for University of Gondar campuses."""
    CAMPUSES = {}
    LOCATIONS = []
    
    @classmethod
    def get_locations_by_category(cls, category: str) -> list:
        """Get all locations of a specific category."""
        return [loc for loc in cls.LOCATIONS if loc['category'] == category]
    
    @classmethod
    def get_locations_by_campus(cls, campus: str) -> list:
        """Get all locations in a specific campus."""
        return [loc for loc in cls.LOCATIONS if loc['campus'] == campus]
    
    @classmethod
    def get_all_categories(cls) -> list:
        """Get all unique categories."""
        return list(set(loc['category'] for loc in cls.LOCATIONS))
    
    @classmethod
    def find_nearest_location(cls, coords: str, category: str = None) -> dict:
        """Find nearest location to given coordinates."""
        # Simple implementation - can be enhanced with actual distance calculation
        locations = cls.LOCATIONS
        if category:
            locations = cls.get_locations_by_category(category)
        return locations[0] if locations else None


# Export config instance
config = Config()
