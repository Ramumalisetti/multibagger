import requests
import json
import os
import urllib.parse

config_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "kite_config.json")
with open(config_path, "r") as f:
    config = json.load(f)

enctoken = config["enctoken"]

wabag_token = 5168129

# Test with exact headers matching the screenshot
session = requests.Session()

# Try different methods

# Method A: Cookie-based with exact browser headers
print("=== Method A: Cookie-based auth ===")
session_a = requests.Session()
session_a.cookies.set("enctoken", enctoken, domain=".zerodha.com")
session_a.headers.update({
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/137.0.0.0 Safari/537.36",
    "Accept": "application/json, text/plain, */*",
    "Accept-Encoding": "gzip, deflate, br, zstd",
    "Accept-Language": "en-US,en;q=0.9,te;q=0.8",
})

# Test with /oms/instruments/historical/ endpoint
url_a = f"https://kite.zerodha.com/oms/instruments/historical/{wabag_token}/day?from=2025-06-22&to=2026-06-22"
resp_a = session_a.get(url_a)
print(f"Historical Status: {resp_a.status_code}")
print(f"Response: {resp_a.text[:300]}")

# Method B: Authorization header with exact screenshot format
print("\n=== Method B: Auth header exactly as screenshot ===")
session_b = requests.Session()
session_b.headers.update({
    "Authorization": f"enctoken {enctoken}",
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/137.0.0.0 Safari/537.36",
    "Accept": "*/*",
    "Accept-Encoding": "gzip, deflate, br, zstd",
    "Accept-Language": "en-US,en;q=0.9,te;q=0.8",
})

# The screenshot shows /oms/instruments/events/ endpoint
url_b = f"https://kite.zerodha.com/oms/instruments/historical/{wabag_token}/day?from=2025-06-22&to=2026-06-22"
resp_b = session_b.get(url_b)
print(f"Historical Status: {resp_b.status_code}")
print(f"Response: {resp_b.text[:300]}")

# Also try the /oms/instruments/events/ endpoint from screenshot
url_events = f"https://kite.zerodha.com/oms/instruments/events/{wabag_token}?from=2025-04-03&to=2026-06-22"
resp_e = session_b.get(url_events)
print(f"\nEvents Status: {resp_e.status_code}")
print(f"Events Response: {resp_e.text[:300]}")

# Method C: Try encoding the + in the token
print("\n=== Method C: URL-encode the enctoken ===")
encoded_token = urllib.parse.quote(enctoken, safe='')
session_c = requests.Session()
session_c.cookies.set("enctoken", encoded_token, domain=".zerodha.com")
session_c.headers.update({
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)",
    "Accept": "*/*",
})
resp_c = session_c.get(url_a)
print(f"Status: {resp_c.status_code}")
print(f"Response: {resp_c.text[:300]}")
