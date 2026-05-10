#!/usr/bin/env python3
import urllib.request
import sys

try:
    response = urllib.request.urlopen('http://localhost:5000/admin/login')
    print(f"Status Code: {response.getcode()}")
    if response.getcode() == 200:
        print("SUCCESS: Admin login page loaded!")
        # Read first 200 chars to verify it's HTML
        content = response.read(200).decode('utf-8', errors='ignore')
        if '<!DOCTYPE html>' in content or '<html' in content:
            print("Content appears to be HTML")
        else:
            print("Warning: Content doesn't look like HTML")
    else:
        print(f"ERROR: Unexpected status code {response.getcode()}")
except Exception as e:
    print(f"ERROR: {e}")
    sys.exit(1)