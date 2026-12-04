import os, sqlite3
from pathlib import Path
from contextlib import contextmanager
@contextmanager
def connection():
    url=os.getenv("DATABASE_URL")
    if url:
        import psycopg
        from psycopg.rows import dict_row
        conn=psycopg.connect(url,row_factory=dict_row)
    else:
        path=Path(os.getenv("EVALFORGE_DB","data/evalforge.sqlite3"))
        path.parent.mkdir(parents=True,exist_ok=True)
        conn=sqlite3.connect(path,timeout=15)
        conn.row_factory=sqlite3.Row
        conn.execute("PRAGMA foreign_keys=ON")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally: conn.close()
def query(c,sql,args=()):
    return c.execute(sql.replace("?", "%s") if os.getenv("DATABASE_URL") else sql,args)
def init():
    identity="BIGSERIAL" if os.getenv("DATABASE_URL") else "INTEGER"
    with connection() as c:
        query(c,f"CREATE TABLE IF NOT EXISTS benchmarks(id {identity} PRIMARY KEY,title TEXT NOT NULL,cases TEXT NOT NULL,created TEXT NOT NULL)")
        query(c,f"CREATE TABLE IF NOT EXISTS jobs(id {identity} PRIMARY KEY,benchmark_id BIGINT NOT NULL REFERENCES benchmarks(id),name TEXT NOT NULL,kind TEXT NOT NULL,payload TEXT NOT NULL,status TEXT NOT NULL,score REAL,details TEXT,error TEXT,created TEXT NOT NULL)")
        query(c,"CREATE INDEX IF NOT EXISTS jobs_benchmark ON jobs(benchmark_id)")
