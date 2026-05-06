import requests
import json

base_url = "http://localhost:8000"

# 1. Register a test user
credentials = {"username": "ocr_tester_3", "password": "password123"}
r1 = requests.post(f"{base_url}/register", data=credentials)
print("Register:", r1.text)

# 2. Login to get token
login_data = {"username": "ocr_tester_3", "password": "password123"}
response = requests.post(f"{base_url}/login", data=login_data)
token = response.json().get("access_token")
print("Token:", token)

# 3. Upload image for detection
headers = {"Authorization": f"Bearer {token}"}
files = {"file": open("test_car.jpg", "rb")}

response = requests.post(f"{base_url}/detect", headers=headers, files=files)
print("Detect Status:", response.status_code)
print("Detect Response:", response.text)

# 4. Check history
response = requests.get(f"{base_url}/history", headers=headers)
print("History Response:", json.dumps(response.json(), indent=2))
