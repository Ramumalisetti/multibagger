import requests
import json
import os

config_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "kite_config.json")
with open(config_path, "r") as f:
    config = json.load(f)

enctoken = config["enctoken"]

session = requests.Session()
session.headers.update({
    "Authorization": f"enctoken {enctoken}",
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/137.0.0.0 Safari/537.36",
})

print("Testing user profile...")
resp = session.get("https://kite.zerodha.com/oms/user/profile/full")
print(f"Status: {resp.status_code}")
if resp.status_code == 200:
    print("Success: Valid token!")
else:
    print(f"Response: {resp.text[:300]}")

print("\nTesting historical data for WABAG...")
wabag_token = 5168129
url = f"https://kite.zerodha.com/oms/instruments/historical/{wabag_token}/day?from=2025-06-22&to=2026-06-22&oi=1"
resp = session.get(url)
print(f"Status: {resp.status_code}")
if resp.status_code == 200:
    data = resp.json()
    candles = data.get("data", {}).get("candles", [])
    print(f"Success: Fetched {len(candles)} candles.")
else:
    print(f"Response: {resp.text[:300]}")
