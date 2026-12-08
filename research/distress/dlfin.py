import json, sys, os
sys.path.insert(0, "/home/user/psx-news-pipeline")
from pipeline.sources import khi
D = sys.argv[1]
syms = sorted(json.load(open(sys.argv[2])))
done = 0
for s in syms:
    p = os.path.join(D, f"{s}.json")
    if os.path.exists(p):
        continue
    try:
        f = khi.financials(s)
    except Exception as e:
        f = None
    json.dump(f or {}, open(p, "w"))
    done += 1
    if done % 50 == 0:
        print(done, flush=True)
print("done", done, flush=True)
