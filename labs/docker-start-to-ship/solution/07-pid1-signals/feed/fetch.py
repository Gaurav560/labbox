"""One fetch of the buses' positions (simulated: a real one would call the GPS provider's API)."""
import json
import random
import time

time.sleep(0.2)  # the network
print(json.dumps({"bus": f"VCB-{random.randint(100, 999)}", "route": random.choice("147"), "t": time.time()}))
