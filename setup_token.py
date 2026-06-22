"""
Quick helper: Copy your full enctoken and paste below, then run this file.
This will test the connection and save the token to kite_config.json.
"""
import requests
import json
import os
import sys

# =============================================
# PASTE YOUR FULL ENCTOKEN HERE (between the quotes)
# =============================================
ENCTOKEN = input("Paste your full enctoken here and press Enter: ").strip()

if not ENCTOKEN:
    print("No token provided. Exiting.")
    sys.exit(1)

# Save to config
config_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "kite_config.json")
with open(config_path, "w") as f:
    json.dump({"enctoken": ENCTOKEN, "note": "Token expires daily. Re-run setup_token.py to update."}, f, indent=2)
print(f"Token saved to {config_path}")

# Test the connection
print("\nTesting connection...")

# The kite.zerodha.com/oms endpoints use enctoken as a cookie
session = requests.Session()
session.cookies.set("enctoken", ENCTOKEN, domain=".zerodha.com")
session.headers.update({
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/137.0.0.0 Safari/537.36",
    "Accept": "application/json, text/plain, */*",
    "X-Kite-Version": "3",
})

# Test 1: Get user profile
print("\n1. Testing user profile...")
resp = session.get("https://kite.zerodha.com/oms/user/profile/full")
print(f"   Status: {resp.status_code}")
if resp.status_code == 200:
    data = resp.json()
    print(f"   User: {data.get('data', {}).get('user_name', 'N/A')}")
    print(f"   SUCCESS - Token is valid!")
else:
    print(f"   Response: {resp.text[:200]}")
    
    # Try with Authorization header instead
    print("\n   Trying with Authorization header...")
    session2 = requests.Session()
    session2.headers.update({
        "Authorization": f"enctoken {ENCTOKEN}",
        "User-Agent": "Mozilla/5.0",
        "X-Kite-Version": "3",
    })
    resp2 = session2.get("https://kite.zerodha.com/oms/user/profile/full")
    print(f"   Status: {resp2.status_code}")
    print(f"   Response: {resp2.text[:200]}")

# Test 2: Get historical data for Reliance (well-known token)
print("\n2. Testing historical data for Reliance...")
reliance_token = 738561  # Reliance Industries
url = f"https://kite.zerodha.com/oms/instruments/historical/{reliance_token}/day?from=2026-06-01&to=2026-06-22&oi=1"
resp3 = session.get(url)
print(f"   Status: {resp3.status_code}")
print(f"   Response: {resp3.text[:300]}")
