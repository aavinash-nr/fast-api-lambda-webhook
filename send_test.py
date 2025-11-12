#!/usr/bin/env python3
"""
Simple test script to send requests to your webhook
Usage: 
  python send_test.py [webhook_id] [base_url]
  
Examples:
  python send_test.py abc123                                    # Local testing
  python send_test.py abc123 https://xxx.execute-api.region.amazonaws.com  # Lambda testing
"""

import requests
import json
import sys
from datetime import datetime

# Get webhook ID and base URL from command line or prompt
if len(sys.argv) > 1:
    webhook_id = sys.argv[1]
    BASE_URL = sys.argv[2] if len(sys.argv) > 2 else "http://localhost:8000"
else:
    print("\n🎯 Webhook Test Script")
    print("=" * 50)
    print("\n📋 Copy your webhook ID from the browser URL")
    print("   Example: If URL is http://localhost:8000/webhook/abc-123")
    print("   Then enter: abc-123")
    print()
    webhook_id = input("Enter your webhook ID: ").strip()
    
    print("\n🌐 Enter base URL (press Enter for localhost:8000)")
    print("   Examples:")
    print("   - http://localhost:8000")
    print("   - https://xxx.execute-api.us-east-1.amazonaws.com")
    print()
    url_input = input("Base URL (default: http://localhost:8000): ").strip()
    BASE_URL = url_input if url_input else "http://localhost:8000"

# Remove trailing slash if present
BASE_URL = BASE_URL.rstrip('/')
webhook_url = f"{BASE_URL}/webhook/{webhook_id}"

print(f"\n🚀 Sending test requests to: {webhook_url}")
print("=" * 50)

# Test 1: Simple POST with JSON
print("\n📤 Test 1: POST with JSON payload")
try:
    response = requests.post(
        webhook_url,
        json={
            "message": "Hello from Python!",
            "timestamp": datetime.now().isoformat(),
            "test_number": 1,
            "data": {
                "nested": "value",
                "array": [1, 2, 3]
            }
        },
        headers={
            "Content-Type": "application/json",
            "X-Custom-Header": "TestValue"
        }
    )
    print(f"✅ Status: {response.status_code}")
    print(f"   Response: {response.json()}")
except Exception as e:
    print(f"❌ Error: {e}")

# Test 2: POST with form data
print("\n📤 Test 2: POST with form data")
try:
    response = requests.post(
        webhook_url,
        data={
            "name": "John Doe",
            "email": "john@example.com",
            "message": "Testing form submission",
            "age": "30"
        }
    )
    print(f"✅ Status: {response.status_code}")
    print(f"   Response: {response.json()}")
except Exception as e:
    print(f"❌ Error: {e}")

# Test 3: GET with query parameters
print("\n📤 Test 3: GET with query parameters")
try:
    response = requests.get(
        webhook_url,
        params={
            "search": "webhook",
            "page": 1,
            "limit": 10,
            "filter": "active"
        }
    )
    print(f"✅ Status: {response.status_code}")
    print(f"   Response: {response.json()}")
except Exception as e:
    print(f"❌ Error: {e}")

# Test 4: PUT request
print("\n📤 Test 4: PUT request (update)")
try:
    response = requests.put(
        f"{webhook_url}/users/123",
        json={
            "name": "Updated User",
            "status": "active",
            "updated_at": datetime.now().isoformat()
        }
    )
    print(f"✅ Status: {response.status_code}")
    print(f"   Response: {response.json()}")
except Exception as e:
    print(f"❌ Error: {e}")

# Test 5: DELETE request
print("\n📤 Test 5: DELETE request")
try:
    response = requests.delete(f"{webhook_url}/items/456")
    print(f"✅ Status: {response.status_code}")
    print(f"   Response: {response.json()}")
except Exception as e:
    print(f"❌ Error: {e}")

# Test 6: POST with custom headers (simulate API webhook)
print("\n📤 Test 6: Simulated Stripe webhook")
try:
    response = requests.post(
        webhook_url,
        json={
            "id": "evt_1234567890",
            "type": "payment_intent.succeeded",
            "data": {
                "object": {
                    "id": "pi_1234567890",
                    "amount": 2000,
                    "currency": "usd",
                    "status": "succeeded",
                    "customer": "cus_ABC123"
                }
            },
            "created": int(datetime.now().timestamp())
        },
        headers={
            "Content-Type": "application/json",
            "Stripe-Signature": "t=1234567890,v1=fake_signature_for_testing",
            "User-Agent": "Stripe/1.0"
        }
    )
    print(f"✅ Status: {response.status_code}")
    print(f"   Response: {response.json()}")
except Exception as e:
    print(f"❌ Error: {e}")

# Summary
print("\n" + "=" * 50)
print("✅ All tests completed!")
print(f"\n🌐 Check your browser: {BASE_URL}")
print(f"📋 Webhook URL: {webhook_url}")
print(f"\n💡 You should see 6 new requests in the UI")
print("=" * 50)
