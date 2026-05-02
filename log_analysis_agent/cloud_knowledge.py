# Cloud Knowledge Client
# This client connects to your proprietary cloud-hosted knowledge base

from __future__ import annotations

import os
from typing import Any

import requests
from .schemas import RetrievedContext


class CloudKnowledgeClient:
    """
    Client for proprietary cloud knowledge base API.
    Replace local file-based knowledge with cloud-hosted proprietary data.
    """
    
    def __init__(
        self,
        api_url: str | None = None,
        api_key: str | None = None
    ) -> None:
        self.api_url = api_url or os.getenv("CLOUD_KB_URL", "https://your-api.com")
        self.api_key = api_key or os.getenv("CLOUD_KB_API_KEY", "")
    
    def retrieve(
        self,
        api_name: str,
        failure_domain: str,
        k: int = 6
    ) -> list[RetrievedContext]:
        """Retrieve knowledge from cloud API."""
        try:
            response = requests.post(
                f"{self.api_url}/api/v1/knowledge/retrieve",
                json={
                    "api_name": api_name,
                    "failure_domain": failure_domain,
                    "k": k
                },
                headers={
                    "X-API-Key": self.api_key,
                    "Content-Type": "application/json"
                },
                timeout=30
            )
            response.raise_for_status()
            data = response.json()
            
            contexts = []
            for ctx in data.get("contexts", []):
                contexts.append(RetrievedContext(
                    source=ctx.get("source", ""),
                    title=ctx.get("title", ""),
                    content=ctx.get("content", ""),
                    metadata={"relevance_score": ctx.get("relevance_score", 0)}
                ))
            return contexts
            
        except requests.RequestException as e:
            # Fallback to local knowledge if cloud unavailable
            print(f"Cloud KB unavailable ({e}), using local fallback")
            return self._local_fallback(api_name, failure_domain, k)
    
    def _local_fallback(
        self,
        api_name: str,
        failure_domain: str,
        k: int
    ) -> list[RetrievedContext]:
        """Local fallback when cloud is unavailable."""
        # This would load from local files as a backup
        return []


def build_cloud_knowledge_client() -> CloudKnowledgeClient:
    """Build the cloud knowledge client."""
    return CloudKnowledgeClient()