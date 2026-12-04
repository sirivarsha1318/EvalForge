import json, math
from storage import connection,query
from executor import solve,ExpressionError
def exact(a,b):
    if type(a) is not type(b): return False
    if isinstance(a,list): return len(a)==len(b) and all(exact(x,y) for x,y in zip(a,b))
    if isinstance(a,dict): return a.keys()==b.keys() and all(exact(a[k],b[k]) for k in a)
    return a==b
def evaluate(cases,kind,payload):
    details=[]
    for c in cases:
        reason="mismatch"; passed=False
        try:
            if kind=="expression":
                actual=solve(payload["source"],c.get("inputs",{}))
            elif c["key"] not in payload:
                details.append(dict(key=c["key"],passed=False,reason="missing",weight=c["weight"]));continue
            else: actual=payload[c["key"]]
            expected=c["expected"]
            if c["mode"]=="numeric":
                passed=type(actual) in (int,float) and math.isfinite(actual) and abs(actual-expected)<=c["tolerance"]
            else: passed=exact(expected,actual)
            if passed: reason="matched"
        except (ExpressionError,OverflowError) as e: reason=str(e)
        details.append(dict(key=c["key"],passed=passed,reason=reason,weight=c["weight"]))
    return round(100*sum(d["weight"] for d in details if d["passed"])/sum(d["weight"] for d in details),2),details

def process(job_id):
    with connection() as c:
        row=query(c,"SELECT j.*,b.cases FROM jobs j JOIN benchmarks b ON j.benchmark_id=b.id WHERE j.id=?",(job_id,)).fetchone()
        if row is None or row["status"] in ("completed","failed"): return
        claimed=query(c,"UPDATE jobs SET status='running' WHERE id=? AND status='queued'",(job_id,)).rowcount
        if not claimed: return
    try:
        score,details=evaluate(json.loads(row["cases"]),row["kind"],json.loads(row["payload"]))
        with connection() as c: query(c,"UPDATE jobs SET status='completed',score=?,details=? WHERE id=?",(score,json.dumps(details),job_id))
    except Exception:
        with connection() as c: query(c,"UPDATE jobs SET status='failed',error=? WHERE id=?",("Evaluation failed",job_id))
        raise
