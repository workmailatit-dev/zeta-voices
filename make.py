"""Make voice clips from lines.json with Cartesia. Usage: make.py test | all | key,key"""
import json, os, sys, time, urllib.error
from concurrent.futures import ThreadPoolExecutor
from cartesia_tts import synth

want = (sys.argv[1] if len(sys.argv) > 1 else "test").strip()
L = json.load(open("lines.json"))
if want == "test":
    L = L[:1]
elif want != "all":
    keys = {k.strip() for k in want.split(",")}
    L = [x for x in L if x["key"] in keys]
if not L:
    sys.exit("no matching lines")

def one(x):
    d = f"out/{x['key']}"; os.makedirs(d, exist_ok=True)
    p = f"{d}/{x['i']:02d}"
    err = ""
    for n in range(3):
        try:
            r = synth(x["text"], x["voice"], p + ".mp3", p + ".json", speed=x.get("speed"), emotion=x.get("emotion"))
            return {"key": x["key"], "i": x["i"], "ok": True, **r}
        except urllib.error.HTTPError as e:
            err = f"HTTP {e.code}"
            if e.code in (400, 401, 402, 403):
                break
        except Exception as e:
            err = type(e).__name__
        time.sleep(3 * (n + 1))
    return {"key": x["key"], "i": x["i"], "ok": False, "err": err}

with ThreadPoolExecutor(3) as ex:
    rep = list(ex.map(one, L))
os.makedirs("out", exist_ok=True)
json.dump(rep, open("out/report.json", "w"), indent=1)
bad = [r for r in rep if not r["ok"]]
print(f"{len(rep) - len(bad)} of {len(rep)} clips made")
for r in bad:
    print("failed", r["key"], r["i"], r["err"])
sys.exit(1 if bad else 0)
