import json, os, sys, threading, time, urllib.request, urllib.error
B = "http://127.0.0.1:28080"
def post(path, body, token=None):
    h = {"Content-Type": "application/json"}
    if token: h["Authorization"] = f"Bearer {token}"
    r = urllib.request.Request(B + path, json.dumps(body).encode(), h, method="POST")
    try:
        with urllib.request.urlopen(r, timeout=20) as x: return x.status, json.loads(x.read() or b"null")
    except urllib.error.HTTPError as e: return e.code, None
res = []
for i in range(int(sys.argv[1])):
    s, t = post("/api/auth/login/", {"username": os.environ["U"], "password": os.environ["P"]})
    if s != 200: print("login", s); time.sleep(61); continue
    out = {}
    th1 = threading.Thread(target=lambda: out.__setitem__("logout", post("/api/auth/logout/", {"refresh": t["refresh"]}, t["access"])[0]))
    th2 = threading.Thread(target=lambda: (time.sleep(float(sys.argv[2])), out.__setitem__("reuse", post("/api/auth/refresh/", {"refresh": t["refresh"]})[0])))
    th1.start(); th2.start(); th1.join(); th2.join()
    later = post("/api/auth/refresh/", {"refresh": t["refresh"]})[0]
    res.append((out["logout"], out["reuse"], later)); print(i + 1, out, "later", later, flush=True)
    time.sleep(6.5)
print("reuse 200 sayısı:", sum(1 for r in res if r[1] == 200), "/", len(res), "| sonradan 200:", sum(1 for r in res if r[2] == 200))
