"""
Script to view campus and building data from MongoDB
Run with: python view_data.py
"""
from services.database import db

def main():
    print("=" * 60)
    print("VIEWING DATA FROM MONGODB")
    print("=" * 60)
    
    # Connect to database
    print("\n1. Connecting to MongoDB...")
    if not db.connect():
        print("ERROR: Could not connect to MongoDB!")
        return
    
    print("   Connected successfully!")
    
    # View Campuses
    print("\n" + "=" * 60)
    print("CAMPUSES (campuses collection)")
    print("=" * 60)
    campuses = db.get_all_campuses()
    
    if campuses:
        print(f"\nFound {len(campuses)} campuses:\n")
        for i, campus in enumerate(campuses, 1):
            print(f"{i}. Code: {campus.get('code', 'N/A')}")
            print(f"   Name: {campus.get('name', 'N/A')}")
            print(f"   Description: {campus.get('description', 'N/A')}")
            print(f"   Default Zoom: {campus.get('default_zoom', 'N/A')}")
            print(f"   Created: {campus.get('created_at', 'N/A')}")
            print()
    else:
        print("No campuses found in database.")
    
    # View Buildings
    print("\n" + "=" * 60)
    print("BUILDINGS (campus_locations collection)")
    print("=" * 60)
    buildings = db.get_all_locations()
    
    if buildings:
        print(f"\nFound {len(buildings)} buildings:\n")
        for i, building in enumerate(buildings, 1):
            print(f"{i}. Name: {building.get('name', 'N/A')}")
            print(f"   Category: {building.get('category', 'N/A')}")
            print(f"   Campus: {building.get('campus', 'N/A')}")
            print(f"   Coordinates: {building.get('coords', 'N/A')}")
            print(f"   Description: {building.get('description', 'N/A')}")
            print(f"   Active: {building.get('is_active', 'N/A')}")
            print(f"   Created: {building.get('created_at', 'N/A')}")
            print()
    else:
        print("No buildings found in database.")
    
    print("\n" + "=" * 60)
    print("DONE!")
    print("=" * 60)

if __name__ == "__main__":
    main()