"""Bounded local workload; reports observed end-to-end completion latency."""
import argparse, concurrent.futures, json, time, statistics, urllib.request, urllib.parse, os, base64
p=argparse.ArgumentParser()
p.add_argument("--jobs",type=int,default=20,choices=range(1,101),metavar="1..100")
p.add_argument("--concurrency",type=int,default=4,choices=range(1,9),metavar="1..8")
p.add_argument("--base",default="http://127.0.0.1:8000")
args=p.parse_args()
base=args.base.rstrip("/")
if urllib.parse.urlparse(base).hostname not in ("localhost","127.0.0.1","::1"): p.error("Only local instances may be benchmarked")
headers={"Content-Type":"application/json"}
if os.getenv("EVALFORGE_DEMO_PASSWORD"):
    token=os.getenv("EVALFORGE_DEMO_USER","reviewer")+":"+os.environ["EVALFORGE_DEMO_PASSWORD"]
    headers["Authorization"]="Basic "+base64.b64encode(token.encode()).decode()
def req(path,body=None):
    data=None if body is None else json.dumps(body).encode()
    with urllib.request.urlopen(urllib.request.Request(base+path,data=data,headers=headers),timeout=5) as r: return json.load(r)
b=req("/api/benchmarks",{"title":"Performance run "+time.strftime("%Y-%m-%d %H:%M:%S"),"cases":[{"key":f"case{i}","expected":i*i,"inputs":{"x":i}} for i in range(10)]})
def run(i):
    start=time.perf_counter()
    try:
        j=req("/api/jobs",{"benchmark_id":b["id"],"name":f"Performance-{i:03}","kind":"expression","source":"x*x"})
        while time.perf_counter()-start<30:
            r=req(f"/api/jobs/{j['id']}")
            if r["status"] in ("completed","failed"): return {"success":r["status"]=="completed" and r["score"]==100,"seconds":time.perf_counter()-start}
            time.sleep(.1)
    except Exception as e: return {"success":False,"error":str(e)}
    return {"success":False,"error":"timeout"}
start=time.perf_counter()
with concurrent.futures.ThreadPoolExecutor(max_workers=args.concurrency) as pool: results=list(pool.map(run,range(args.jobs)))
elapsed=time.perf_counter()-start
times=sorted(r["seconds"] for r in results if r["success"])
report={"jobs":args.jobs,"concurrency":args.concurrency,"successful":len(times),"failed":args.jobs-len(times),"wall_seconds":round(elapsed,3),"successful_jobs_per_second":round(len(times)/elapsed,3),"mean_success_latency_ms":round(statistics.mean(times)*1000,2) if times else None,"p95_success_latency_ms":round(times[max(0,__import__('math').ceil(.95*len(times))-1)]*1000,2) if times else None,"results":results}
print(json.dumps(report,indent=2))
if len(times)!=args.jobs: raise SystemExit(1)
