"""A worked example: ask the gateway which models it has. This is a GET, which only asks; a model call is a POST.

  python models.py
"""
import os

import httpx

url = os.environ["OPENAI_BASE_URL"] + "/models"
key = os.environ["OPENAI_API_KEY"]

response = httpx.get(url, headers={"Authorization": "Bearer " + key}, timeout=60)
response.raise_for_status()
data = response.json()

print("status code:", response.status_code)
print("keys of the reply:", list(data))
print("first model:", data["data"][0]["id"])
