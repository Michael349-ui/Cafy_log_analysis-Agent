from __future__ import annotations

import hashlib
import os
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

from .knowledge import KnowledgeManager
from .cloud_knowledge import CloudKnowledgeClient
from .cloud_memory import CloudMemoryStore
from .memory import MemoryStore
from .parser import summarize_log
from .providers import build_mcp_client
from .retrieval_tools import RetrievalToolkit
from .schemas import MemoryEntry, RCAResponse


class LogAnalysisAgent:
    def __init__(self, root: Path | None = None) -> None:
        self.root = root or Path(__file__).resolve().parent.parent
        load_dotenv(self.root / ".env")
        self.mcp_client = build_mcp_client()
        
        # Use cloud knowledge base if configured, otherwise local
        cloud_kb_url = os.getenv("CLOUD_KB_URL")
        if cloud_kb_url:
            self.knowledge = CloudKnowledgeClient()
            self.memory = CloudMemoryStore()
        else:
            self.knowledge = KnowledgeManager(root=self.root)
            self.memory = MemoryStore(root=self.root)
        self.rtk = RetrievalToolkit(root=self.root, memory=self.memory)

        # System prompt for Codex MCP context
        self.system_prompt = """You are an IXIA RCA agent built with Codex MCP.
Rules:
1. Identify the failing IXIA API from log flow, prioritizing the last IXIA [START] before the error.
2. Use workflow context to detect missing API order such as start_protocols before traffic.
3. Use only the retrieved ixia.py API context for code-level claims.
4. If a parameter problem is likely, ask only for the exact missing parameters.
5. Prefer concise evidence lines quoted from the log.
6. Produce a decisive verdict when evidence supports it."""

    def _fingerprint(self, log_text: str, api_name: str) -> str:
        return hashlib.sha256(f"{api_name}::{log_text}".encode("utf-8")).hexdigest()[:20]

    def analyze(self, log_text: str, include_context: bool = False) -> dict[str, Any]:
        summary = summarize_log(log_text)
        rtk_facts = self.rtk.build_facts(summary, log_text)
        contexts = []
        memory_hits = []
        if include_context:
            contexts = self.knowledge.retrieve(
                api_name=summary.primary_failure_api,
                failure_domain=summary.failure_domain,
                k=3,
            )
            memory_hits = self.memory.search(
                query=f"{summary.primary_failure_api} {summary.failure_domain} {' '.join(summary.errors[:2])}",
                k=3,
            )

        # Build context for MCP tool call
        context = {
            "log_summary": summary.model_dump(),
            "rtk_facts": rtk_facts,
            "knowledge": "",
            "memory": "",
            "log_text": log_text,
        }

        # Use MCP client instead of LLM
        response = self.mcp_client.analyze_with_tools(
            prompt=self.system_prompt,
            context=context
        )

        fingerprint = self._fingerprint(log_text, response.primary_failure_api)
        self.memory.add_entry(
            MemoryEntry(
                issue_fingerprint=fingerprint,
                api_name=response.primary_failure_api,
                failure_domain=response.failure_domain,
                verdict=response.verdict,
                root_cause=response.root_cause,
                evidence=response.evidence[:5],
                resolution=response.recommended_next_steps[:5],
                corrected=False,
            )
        )

        payload: dict[str, Any] = {
            "issue_fingerprint": fingerprint,
            "log_summary": summary.model_dump(),
            "analysis": response.model_dump(),
        }
        if include_context:
            payload["rtk_facts"] = rtk_facts
            payload["retrieved_context"] = [ctx.model_dump() for ctx in contexts]
            payload["memory_hits"] = memory_hits
        return payload
