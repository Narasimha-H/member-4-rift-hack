import os
import uuid
import json
import asyncio
from typing import Optional
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, HttpUrl
from fastapi.middleware.cors import CORSMiddleware
from core import executor

HERE = os.path.dirname(__file__)
RESULTS_PATH = os.path.abspath(os.path.join(HERE, "..", "results.json"))

app = FastAPI(title="Autonomous DevOps Agent")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# In-memory job store (also persisted to results.json)
_jobs = {}
_jobs_lock = asyncio.Lock()

class RunRequest(BaseModel):
    repository: HttpUrl
    team_name: str
    leader_name: str
    retry_limit: Optional[int] = 5


def _persist_results():
    try:
        with open(RESULTS_PATH, "w", encoding="utf-8") as f:
            json.dump(list(_jobs.values()), f, indent=2)
    except Exception:
        pass


@app.post("/run-agent")
async def run_agent(req: RunRequest):
    job_id = str(uuid.uuid4())

    job = {
        "job_id": job_id,
        "status": "RUNNING",
        "repository": req.repository,
        "branch": "",
        "total_failures": 0,
        "fixes_applied": 0,
        "ci_status": "PENDING",
        "iterations": 0,
        "retry_limit": req.retry_limit,
        "score": 0,
        "fixes": [],
        "timeline": [],
    }

    async with _jobs_lock:
        _jobs[job_id] = job
        _persist_results()

    # fire-and-forget executor
    asyncio.create_task(executor.run_job(job_id, dict(req)))

    return {"job_id": job_id, "status": "RUNNING"}


@app.get("/status/{job_id}")
async def get_status(job_id: str):
    async with _jobs_lock:
        job = _jobs.get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="job_id not found")
    return job


# Allow the executor to update job store
async def update_job(job_id: str, patch: dict):
    async with _jobs_lock:
        j = _jobs.get(job_id)
        if not j:
            return
        j.update(patch)
        _persist_results()


# expose helper for core modules
executor._register_update_callback(update_job)
