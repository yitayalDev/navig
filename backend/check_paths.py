from services.database import Database

db = Database()
paths = db.get_all_paths()
print(f'Total paths in database: {len(paths)}')
for path in paths[:5]:  # Show first 5
    print(f'Path: {path.get("from_location")} -> {path.get("to_location")}')