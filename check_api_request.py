# check_api_request.py
import time
import requests

URL = "http://127.0.0.1:8000/query"
payload = {"query": "What is 2+2?"}

for i in range(3):
    try:
        print(f"Attempt {i+1}: POST {URL}")
        r = requests.post(URL, json=payload, timeout=20)
        print("Status:", r.status_code)
        print("JSON:", r.json())
        break
    except requests.exceptions.ConnectionError as e:
        print("ConnectionError:", e)
        print("Is the FastAPI server running on 127.0.0.1:8000?")
        time.sleep(2)
    except requests.exceptions.Timeout:
        print("Timed out waiting for response.")
        time.sleep(2)
