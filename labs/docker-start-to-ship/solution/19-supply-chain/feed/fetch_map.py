"""Build-time step: download the GPS provider's route map, which needs the feed token (simulated here).

Usage: python fetch_map.py TOKEN_FILE. Writes route-map.json, and never the token itself."""
import json
import sys
from pathlib import Path

token = Path(sys.argv[1]).read_text().strip() if len(sys.argv) > 1 and Path(sys.argv[1]).exists() else ""
if not token:
    sys.exit("fetch_map: no feed token: the provider refuses to send the route map")
routes = json.loads(Path("routes.json").read_text())["routes"]
Path("route-map.json").write_text(json.dumps({"provider": "GPS provider", "routes": [r["route"] for r in routes]}))
print(f"fetch_map: route map for {len(routes)} routes downloaded")
