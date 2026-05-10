import requests
import json

# Add a path between Post Office and T9 Computer Lab
path_data = {
    "from_location": "Post Office",
    "to_location": "T9 Computer Lab",
    "path_name": "Post Office to T9 Computer Lab",
    "coordinates": [
        [12.58889, 37.44122],  # Post Office
        [12.58826, 37.44157]   # T9 Computer Lab
    ],
    "steps": [
        {"instruction": "Walk from Post Office towards the computer lab", "distance": 25},
        {"instruction": "Continue to T9 Computer Lab", "distance": 24}
    ],
    "path_type": "paved_path",
    "total_distance": 49,
    "estimated_time": 60,
    "is_accessible": True,
    "is_shortcut": False
}

url = "http://localhost:5000/api/paths"
headers = {"Content-Type": "application/json"}

response = requests.post(url, data=json.dumps(path_data), headers=headers)

print(f"Status Code: {response.status_code}")
print(f"Response: {response.json()}")