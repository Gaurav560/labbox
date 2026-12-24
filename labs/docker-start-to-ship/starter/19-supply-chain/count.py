"""Count what Trivy found. Run: python3 count.py scan.json   (scan.json is Trivy's report with --format json)"""
import json
import sys

found = [v for part in json.load(open(sys.argv[1]))["Results"] for v in part.get("Vulnerabilities") or []]
names = [v["PkgName"] for v in found]
fixable = [v for v in found if v.get("FixedVersion")]

print(f"{len(found)} findings in {len(set(names))} packages. With a fix: {len(fixable)}")
for v in fixable:
    print(f"  {v['PkgName']} {v['InstalledVersion']}: {v['VulnerabilityID']}, fixed in {v['FixedVersion']}")
print("The packages with the most findings:")
for name in sorted(set(names), key=lambda n: (-names.count(n), n))[:6]:
    print(f"  {names.count(name):3} {name}")
