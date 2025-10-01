import requests
import time
import json

# Base URL
BASE_URL = "http://localhost:8000"


def test_submit_email():
    """Test email submission"""
    email_data = {
        "from": "customer@example.com",
        "to": "support@company.com",
        "subject": "Need help with my order #12345",
        "body": "I ordered a product last week but haven't received it yet. Can you help me track my order?",
    }

    # Submit email
    response = requests.post(f"{BASE_URL}/api/email", json=email_data)
    print(f"Submit Response: {response.status_code}")

    if response.status_code == 200:
        result = response.json()
        print(f"Task ID: {result['task_id']}")
        print(f"Status: {result['status']}")

        # Poll for results
        task_id = result["task_id"]

        for i in range(10):
            time.sleep(2)
            status_response = requests.get(f"{BASE_URL}/api/task/{task_id}")

            if status_response.status_code == 200:
                status_data = status_response.json()
                print(f"\nPoll {i+1}:")
                print(f"  Status: {status_data['status']}")
                print(f"  Results: {json.dumps(status_data['results'], indent=2)}")

                if status_data["status"] == "completed":
                    print("\nTask completed successfully!")
                    break


if __name__ == "__main__":
    # Check health
    health = requests.get(f"{BASE_URL}/api/health")
    print(f"Health Check: {health.json()}")

    # Test email submission
    test_submit_email()
