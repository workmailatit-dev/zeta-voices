"""Checks the key without showing it. Prints yes/no facts only."""
import json, os, re, urllib.request, urllib.error
k = os.environ["CARTESIA_API_KEY"]
s = k.strip()
print("CHECK spaces or line breaks around it:", k != s)
print("CHECK starts with sk_car_:", s.startswith("sk_car_"))
print("CHECK is an admin key:", s.startswith("sk_car_admin_"))
print("CHECK has characters that do not belong:", bool(re.search(r"[^A-Za-z0-9_-]", s)))
for name, h in (("Bearer", {"Authorization": "Bearer " + s}), ("X-API-Key", {"X-API-Key": s})):
    for v in ("2026-08-14", "2026-03-01"):
        try:
            r = urllib.request.urlopen(urllib.request.Request("https://api.cartesia.ai/voices?limit=1", headers={**h, "Cartesia-Version": v}), timeout=30)
            print("CHECK", name, v, r.status)
        except urllib.error.HTTPError as e:
            print("CHECK", name, v, e.code)
        except Exception as e:
            print("CHECK", name, v, type(e).__name__)
