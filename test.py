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

    response = requests.post(f"{BASE_URL}/api/email", json=email_data)
    print(f"Submit Response: {response.status_code}")

    if response.status_code == 200:
        result = response.json()
        task_id = result["task_id"]
        print(f"Task ID: {task_id}")

        for i in range(10):
            time.sleep(2)
            status_response = requests.get(f"{BASE_URL}/api/task/{task_id}")

            if status_response.status_code == 200:
                status_data = status_response.json()
                results = status_data.get("results", {})

                print(f"\nPoll {i+1}: Status = {status_data['status']}")
                print(f"Services completed: {list(results.keys())}")

                # Show each service result separately
                for service, service_result in results.items():
                    print(f"\n{service.upper()} Result:")
                    print(json.dumps(service_result, indent=2))

                if status_data["status"] == "completed":
                    print("\n✓ All services completed successfully!")
                    break


if __name__ == "__main__":
    # Check health
    health = requests.get(f"{BASE_URL}/api/health")
    print(f"Health Check: {health.json()}")

    # Test email submission
    test_submit_email()
