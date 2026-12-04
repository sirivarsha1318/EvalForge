"""Run against Docker Compose to verify the complete queued evaluation path."""
import json,time,urllib.request
base="http://127.0.0.1:8000"
def request(path,body=None):
    data=None if body is None else json.dumps(body).encode()
    with urllib.request.urlopen(urllib.request.Request(base+path,data=data,headers={"Content-Type":"application/json"}),timeout=5) as r:
        return json.load(r)
for attempt in range(60):
    try:
        assert request("/api/health")["queue"]=="celery"
        break
    except Exception: time.sleep(2)
else: raise SystemExit("API not ready")
b=request("/api/benchmarks",{"title":"Integration smoke","cases":[{"key":"square","expected":49,"inputs":{"x":7}}]})
j=request("/api/jobs",{"benchmark_id":b["id"],"name":"smoke","kind":"expression","source":"x*x"})
for attempt in range(60):
    status=request("/api/jobs/"+str(j["id"]))
    if status["status"]=="completed":
        assert status["score"]==100,status
        print("PostgreSQL + Redis + Celery integration passed")
        break
    if status["status"]=="failed": raise SystemExit(status)
    time.sleep(1)
else: raise SystemExit("Job timed out")
with urllib.request.urlopen(base+"/") as r:
    assert b'root' in r.read()
print("React build served")
