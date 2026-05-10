import requests

try:
    response = requests.get('http://localhost:5000/admin/login', timeout=5)
    print(f'Status: {response.status_code}')
    if response.status_code == 200:
        print('Login page loaded successfully!')
        print('Response preview:', response.text[:200])
    else:
        print(f'Error response: {response.text[:500]}...')
except Exception as e:
    print(f'Error: {e}')