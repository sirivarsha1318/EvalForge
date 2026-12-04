import os,json,math,base64,binascii,secrets
from datetime import datetime,timezone
from pathlib import Path
from typing import Any,Literal
from fastapi import FastAPI,HTTPException,Request
from fastapi.responses import FileResponse,PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel,Field,model_validator
from storage import connection,query,init
from service import process
from contextlib import asynccontextmanager
@asynccontextmanager
async def lifespan(app):
    init()
    yield
app=FastAPI(title="EvalForge Advanced",version="2.0",lifespan=lifespan)
@app.middleware("http")
async def protect_demo(request: Request, call_next):
    password=os.getenv("EVALFORGE_DEMO_PASSWORD","")
    username=os.getenv("EVALFORGE_DEMO_USER","reviewer")
    if os.getenv("EVALFORGE_REQUIRE_AUTH")=="1" and len(password)<16:
        return PlainTextResponse("Demo authentication must be configured",status_code=503)
    if password:
        valid=False
        try:
            scheme, encoded=request.headers.get("authorization","").split(" ",1)
            supplied=base64.b64decode(encoded,validate=True).decode("utf-8")
            valid=scheme.lower()=="basic" and secrets.compare_digest(supplied.encode(),(username+":"+password).encode())
        except (ValueError,UnicodeError,binascii.Error): pass
        if not valid:
            return PlainTextResponse("Authentication required",status_code=401,headers={"WWW-Authenticate":'Basic realm="EvalForge", charset="UTF-8"'})
    response=await call_next(request)
    response.headers["X-Content-Type-Options"]="nosniff"
    response.headers["Referrer-Policy"]="no-referrer"
    if password: response.headers["Cache-Control"]="no-store"
    return response

class Case(BaseModel):
    key:str=Field(min_length=1,max_length=100)
    expected:Any
    weight:int=Field(default=1,ge=1,le=100)
    mode:Literal["exact","numeric"]="exact"
    tolerance:float=Field(default=0,ge=0,le=1e9)
    inputs:dict[str,Any]=Field(default_factory=dict,max_length=30)
    @model_validator(mode="after")
    def validate(self):
        if self.mode=="numeric" and (type(self.expected) not in (int,float) or not math.isfinite(self.expected)): raise ValueError("Numeric mode requires finite expected value")
        json.dumps(self.model_dump(),allow_nan=False)
        return self
class Benchmark(BaseModel):
    title:str=Field(min_length=1,max_length=100)
    cases:list[Case]=Field(min_length=1,max_length=100)
    @model_validator(mode="after")
    def validate(self):
        if len({x.key for x in self.cases})!=len(self.cases): raise ValueError("Duplicate case keys")
        return self
class Job(BaseModel):
    benchmark_id:int
    name:str=Field(min_length=1,max_length=100)
    kind:Literal["json","expression"]="json"
    answers:dict[str,Any]=Field(default_factory=dict,max_length=1000)
    source:str=Field(default="",max_length=2000)
    @model_validator(mode="after")
    def validate(self):
        if self.kind=="expression" and not self.source.strip(): raise ValueError("Expression required")
        json.dumps(self.answers,allow_nan=False)
        return self
def now(): return datetime.now(timezone.utc).isoformat()
@app.get("/api/health")
def health():
    with connection() as c: query(c,"SELECT 1")
    return {"status":"ok","queue":"celery" if os.getenv("REDIS_URL") else "inline"}
@app.get("/api/benchmarks")
def benchmarks():
    with connection() as c:
        return [{"id":r["id"],"title":r["title"],"keys":[x["key"] for x in json.loads(r["cases"])]} for r in query(c,"SELECT * FROM benchmarks ORDER BY id DESC")]
@app.post("/api/benchmarks",status_code=201)
def create(b:Benchmark):
    cases=json.dumps([x.model_dump() for x in b.cases])
    if len(cases)>200000: raise HTTPException(413,"Benchmark too large")
    with connection() as c:
        r=query(c,"INSERT INTO benchmarks(title,cases,created) VALUES(?,?,?) RETURNING id",(b.title,cases,now())).fetchone()
    return {"id":r["id"]}
@app.post("/api/jobs",status_code=202)
def submit(j:Job):
    payload=json.dumps(j.answers if j.kind=="json" else {"source":j.source})
    if len(payload)>200000: raise HTTPException(413,"Submission too large")
    with connection() as c:
        if not query(c,"SELECT id FROM benchmarks WHERE id=?",(j.benchmark_id,)).fetchone(): raise HTTPException(404,"Benchmark not found")
        r=query(c,"INSERT INTO jobs(benchmark_id,name,kind,payload,status,created) VALUES(?,?,?,?,?,?) RETURNING id",(j.benchmark_id,j.name,j.kind,payload,"queued",now())).fetchone()
    i=r["id"]
    try:
        if os.getenv("REDIS_URL"):
            from worker import evaluate_job
            evaluate_job.delay(i)
        else: process(i)
    except Exception:
        with connection() as c: query(c,"UPDATE jobs SET status='failed',error=? WHERE id=? AND status='queued'",("Queue unavailable",i))
        raise HTTPException(503,"Evaluation unavailable")
    return {"id":i}
def public(r):
    return {k:r[k] for k in ("id","benchmark_id","name","kind","status","score","error","created")} | {"details":json.loads(r["details"]) if r["details"] else []}
@app.get("/api/jobs")
def jobs():
    with connection() as c: return [public(r) for r in query(c,"SELECT * FROM jobs ORDER BY id DESC LIMIT 500")]
@app.get("/api/jobs/{id}")
def job(id:int):
    with connection() as c:
        r=query(c,"SELECT * FROM jobs WHERE id=?",(id,)).fetchone()
        if not r: raise HTTPException(404,"Job not found")
        return public(r)
dist=Path(__file__).parent/"frontend/dist"
if dist.exists():
    app.mount("/assets",StaticFiles(directory=dist/"assets"),name="assets")
    @app.get("/")
    def home(): return FileResponse(dist/"index.html")
