import requests
import json

# Update the existing path with proper steps format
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

# First get the path ID
get_response = requests.get("http://localhost:5000/api/paths")
if get_response.status_code == 200:
    paths = get_response.json().get('paths', [])
    if paths:
        path_id = paths[0]['_id']
        url = f"http://localhost:5000/api/paths/{path_id}"
        headers = {"Content-Type": "application/json"}
        response = requests.put(url, data=json.dumps(path_data), headers=headers)
        print(f"Status Code: {response.status_code}")
        print(f"Response: {response.json()}")
    else:
        print("No paths found")
else:
    print(f"Failed to get paths: {get_response.status_code}")