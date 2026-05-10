#!/usr/bin/env python3
"""
MongoDB Data Migration Script
Migrates data from local MongoDB to Atlas cluster
"""

import os
import sys
from pathlib import Path
from pymongo import MongoClient
from pymongo.errors import ConnectionFailure, ServerSelectionTimeoutError
from dotenv import load_dotenv
import time

def load_config():
    """Load environment configuration"""
    # Load .env from backend root
    env_path = Path(__file__).parent / '.env'
    load_dotenv(env_path)

    return {
        'atlas_uri': os.getenv('MONGO_URI'),
        'local_uri': 'mongodb://localhost:27017',
        'db_name': os.getenv('MONGO_DB', 'uog_navigator')
    }

def test_connection(uri, name):
    """Test MongoDB connection"""
    try:
        client = MongoClient(uri, serverSelectionTimeoutMS=10000)
        db = client.admin
        # Ping the server
        db.command('ping')
        print(f"✓ {name} connection successful")
        return client
    except Exception as e:
        print(f"✗ {name} connection failed: {e}")
        return None

def migrate_collection(local_db, atlas_db, collection_name):
    """Migrate a single collection"""
    try:
        local_collection = local_db[collection_name]
        atlas_collection = atlas_db[collection_name]

        # Get all documents
        documents = list(local_collection.find({}))
        doc_count = len(documents)

        if doc_count == 0:
            print(f"  - {collection_name}: No documents to migrate")
            return

        # Clear existing data in Atlas
        atlas_collection.delete_many({})

        # Insert documents to Atlas
        if documents:
            result = atlas_collection.insert_many(documents)
            print(f"  ✓ {collection_name}: Migrated {len(result.inserted_ids)} documents")

    except Exception as e:
        print(f"  ✗ {collection_name}: Migration failed - {e}")

def main():
    print("=" * 60)
    print("UOG Navigator - MongoDB Data Migration")
    print("=" * 60)

    # Load configuration
    config = load_config()
    print(f"Database: {config['db_name']}")
    print(f"Local URI: {config['local_uri']}")
    print(f"Atlas URI: {config['atlas_uri'][:50]}...")

    # Test connections
    print("\nTesting connections...")
    local_client = test_connection(config['local_uri'], "Local MongoDB")
    atlas_client = test_connection(config['atlas_uri'], "Atlas MongoDB")

    if not local_client or not atlas_client:
        print("\n❌ Cannot proceed with migration - connection issues")
        return

    # Get databases
    local_db = local_client[config['db_name']]
    atlas_db = atlas_client[config['db_name']]

    # Get collections to migrate
    collections = local_db.list_collection_names()
    print(f"\nFound {len(collections)} collections to migrate: {collections}")

    # Migrate each collection
    print("\nMigrating data...")
    for collection in collections:
        migrate_collection(local_db, atlas_db, collection)

    # Close connections
    local_client.close()
    atlas_client.close()

    print("\n" + "=" * 60)
    print("Migration completed!")
    print("You can now use Atlas as your primary database.")
    print("=" * 60)

if __name__ == "__main__":
    main()