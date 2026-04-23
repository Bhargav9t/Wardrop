import requests
import time
from zeroconf import Zeroconf, ServiceBrowser

# 1. Test Endpoints
base_url = "http://127.0.0.1:8000"

print("--- Testing Endpoints ---")
try:
    # Get initial (should be empty)
    res = requests.get(f"{base_url}/clipboard")
    print("GET initial:", res.json())
    
    # Post some data
    res = requests.post(f"{base_url}/clipboard", json={"content": "Hello, End-to-End Encryption!"})
    print("POST data:", res.json())
    
    # Get updated
    res = requests.get(f"{base_url}/clipboard")
    print("GET updated:", res.json())
    
except Exception as e:
    print("Endpoint test failed:", e)

# 2. Test Zeroconf Broadcast
print("\n--- Testing Zeroconf ---")
class MyListener:
    def remove_service(self, zeroconf, type, name):
        print("Service %s removed" % (name,))

    def add_service(self, zeroconf, type, name):
        info = zeroconf.get_service_info(type, name)
        print("Service %s added, service info: %s" % (name, info))

    def update_service(self, zeroconf, type, name):
        pass

zeroconf = Zeroconf()
listener = MyListener()
browser = ServiceBrowser(zeroconf, "_http._tcp.local.", listener)

print("Browsing for 3 seconds...")
time.sleep(3)
zeroconf.close()
