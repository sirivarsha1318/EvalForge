import os
from celery import Celery
from service import process
celery=Celery("evalforge",broker=os.environ["REDIS_URL"])
celery.conf.update(task_serializer="json",accept_content=["json"],task_ignore_result=True,worker_prefetch_multiplier=1,task_soft_time_limit=15,task_time_limit=20)
@celery.task(name="evalforge.evaluate")
def evaluate_job(job_id): process(job_id)
