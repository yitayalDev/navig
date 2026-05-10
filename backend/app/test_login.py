import sys
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from server import create_app

app = create_app()

with app.test_client() as client:
    response = client.get('/admin/login')
    print(f'Status: {response.status_code}')
    if response.status_code == 200:
        print('Login page loaded successfully!')
    else:
        print(f'Error: {response.get_data(as_text=True)}')