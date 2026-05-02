# Cloud Knowledge Base API Server
# Host this on your cloud infrastructure (Render, Railway, Fly.io, etc.)

from fastapi import FastAPI, HTTPException, Depends, status
from fastapi.security import APIKeyHeader
from pydantic import BaseModel
from typing import Optional, List
import json
import os
from pathlib import Path
import uuid
from datetime import datetime

from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parent
load_dotenv(ROOT_DIR / ".env")

app = FastAPI(title="IXIA Knowledge Base API", version="1.0.0")

# Security - API key authentication
API_KEY_HEADER = APIKeyHeader(name="X-API-Key")

API_KEY = os.getenv("CLOUD_KB_API_KEY")
if not API_KEY:
    raise RuntimeError("CLOUD_KB_API_KEY must be set in .env or the environment")

# Knowledge base data (in production, load from database)
KB_DIR = ROOT_DIR / "knowledge_base"

knowledge_base = {}

# In-memory storage for memory/feedback (use database in production)
memory_store: List[dict] = []


def load_knowledge_base():
    """Load knowledge base from files or database."""
    global knowledge_base
    
    # Load JSON files
    for kb_file in KB_DIR.glob("*.json"):
        with open(kb_file, "r") as f:
            data = json.load(f)
            knowledge_base[kb_file.stem] = data
    
    # Load ixia.py as documentation
    ixia_path = KB_DIR / "ixia.py"
    if ixia_path.exists():
        content = ixia_path.read_text(encoding="utf-8")
        knowledge_base["ixia_api"] = {
            "cases": [{
                "id": "ixia_api_docs",
                "title": "IXIA Python API Reference",
                "failure_domain": "all",
                "api_name": "ixia.py",
                "symptoms": [],
                "likely_causes": [],
                "required_checks": [],
                "content": content[:10000]  # First 10k chars for context
            }]
        }


def verify_api_key(api_key: str = Depends(API_KEY_HEADER)):
    """Verify API key for authentication."""
    if api_key != API_KEY:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid API key"
        )


class KnowledgeQuery(BaseModel):
    api_name: str
    failure_domain: str
    k: int = 6


class ContextEntry(BaseModel):
    title: str
    source: str
    content: str
    relevance_score: float


@app.on_event("startup")
async def startup_event():
    load_knowledge_base()


@app.get("/")
def root():
    return {
        "service": "IXIA Knowledge Base API",
        "version": "1.0.0",
        "endpoints": {
            "health": "/health",
            "domains": "GET /api/v1/knowledge/domains (requires X-API-Key header)",
            "retrieve": "POST /api/v1/knowledge/retrieve (requires X-API-Key header)"
        }
    }


@app.get("/health")
def health_check():
    return {"status": "healthy", "version": "1.0.0"}


@app.post("/api/v1/knowledge/retrieve", dependencies=[Depends(verify_api_key)])
def retrieve_knowledge(query: KnowledgeQuery):
    """
    Retrieve relevant knowledge base entries for an API failure.
    This is your proprietary domain knowledge.
    """
    results = []
    
    # Search through knowledge base files
    for kb_name, kb_data in knowledge_base.items():
        # Handle different JSON structures
        if "cases" in kb_data:
            entries = kb_data.get("cases", [])
        elif "workflow" in kb_data:
            # Special handling for correct_workflow.json
            entries = [{
                "api_name": "workflow",
                "failure_domain": "workflow",
                "title": "Correct Workflow Sequence",
                "content": json.dumps(kb_data.get("workflow", {}), indent=2)
            }]
        else:
            entries = []
        
        for entry in entries:
            # Simple keyword matching (in production, use vector search)
            api_match = query.api_name.lower() in entry.get("api_name", "").lower()
            domain_match = query.failure_domain.lower() in entry.get("failure_domain", "").lower()
            
            # Also match workflow queries
            if "workflow" in query.failure_domain.lower():
                api_match = True
            
            if api_match or domain_match:
                # Build content from available fields
                if "content" in entry:
                    content = entry.get("content", "")
                else:
                    content = f"Title: {entry.get('title', '')}\n"
                    content += f"Symptoms: {', '.join(entry.get('symptoms', []))}\n"
                    content += f"Likely Causes: {', '.join(entry.get('likely_causes', []))}\n"
                    content += f"Required Checks: {', '.join(entry.get('required_checks', []))}"
                
                results.append(ContextEntry(
                    title=entry.get("title", ""),
                    source=kb_name,
                    content=content,
                    relevance_score=1.0 if api_match else 0.7
                ))
    
    # Sort by relevance and return top k
    results.sort(key=lambda x: x.relevance_score, reverse=True)
    return {"contexts": results[:query.k]}


@app.get("/api/v1/knowledge/domains", dependencies=[Depends(verify_api_key)])
def list_domains():
    """List available failure domains."""
    return {
        "domains": list(knowledge_base.keys()),
        "description": {
            "traffic_failures": "IXIA traffic API failures (apply, start, etc.)",
            "protocol_failures": "Protocol configuration failures",
            "generic_failures": "General IXIA errors",
            "correct_workflow": "Valid workflow sequences"
        }
    }


# Memory/Feedback API endpoints
class MemoryEntry(BaseModel):
    issue_fingerprint: str
    api_name: str
    failure_domain: str
    verdict: str
    root_cause: str
    evidence: List[str] = []
    resolution: List[str] = []
    corrected: bool = False


class MemoryQuery(BaseModel):
    query: str
    k: int = 3


@app.post("/api/v1/memory/add", dependencies=[Depends(verify_api_key)])
def add_memory_entry(entry: MemoryEntry):
    """Add a memory entry to cloud storage."""
    entry_id = str(uuid.uuid4())
    entry_data = entry.model_dump()
    entry_data["id"] = entry_id
    entry_data["created_at"] = datetime.utcnow().isoformat()
    memory_store.append(entry_data)
    return {"entry_id": entry_id, "status": "added"}


@app.post("/api/v1/memory/search", dependencies=[Depends(verify_api_key)])
def search_memory(query: MemoryQuery):
    """Search memory entries."""
    results = []
    query_lower = query.query.lower()
    
    for entry in memory_store:
        # Simple keyword search
        if (query_lower in entry.get("api_name", "").lower() or
            query_lower in entry.get("root_cause", "").lower()):
            results.append(entry.get("root_cause", ""))
    
    return {"results": results[:query.k]}


@app.get("/api/v1/memory/recent", dependencies=[Depends(verify_api_key)])
def get_recent_memory(limit: int = 10):
    """Get recent memory entries."""
    recent = memory_store[-limit:] if memory_store else []
    return {"entries": recent}


# Run with: uvicorn cloud_knowledge_server:app --host 0.0.0.0 --port $PORT
