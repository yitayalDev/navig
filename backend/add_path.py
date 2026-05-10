import requests
import json

# Add a path between Post Office and T15 Library
path_data = {
    "from_location": "Post Office",
    "to_location": "T15 Library",
    "path_name": "Post Office to T15 Library",
    "coordinates": [
        [12.58889, 37.44122],  # Post Office
        [12.58775, 37.44134]   # T15 Library
    ],
    "steps": [
        {"instruction": "Walk from Post Office towards the library", "distance": 53},
        {"instruction": "Continue straight to T15 Library", "distance": 53}
    ],
    "path_type": "paved_path",
    "total_distance": 106,
    "estimated_time": 60,
    "is_accessible": True,
    "is_shortcut": False
}

url = "http://localhost:5000/api/paths"
headers = {"Content-Type": "application/json"}

response = requests.post(url, data=json.dumps(path_data), headers=headers)

print(f"Status Code: {response.status_code}")
print(f"Response: {response.json()}")