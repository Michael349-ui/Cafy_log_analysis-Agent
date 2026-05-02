# Cloud Memory Store
# Stores agent data (feedback, memory) in cloud database

from __future__ import annotations

import os
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

import requests
from .schemas import MemoryEntry


class CloudMemoryStore:
    """
    Cloud-based memory store for agent feedback and learning.
    Replace local .agent_data/ with cloud database.
    """
    
    def __init__(
        self,
        api_url: str | None = None,
        api_key: str | None = None
    ) -> None:
        self.api_url = api_url or os.getenv("CLOUD_KB_URL", "https://your-api.com")
        self.api_key = api_key or os.getenv("CLOUD_KB_API_KEY", "")
        self.local_fallback = None  # Fallback to local if cloud unavailable
    
    def _get_headers(self) -> dict:
        return {
            "X-API-Key": self.api_key,
            "Content-Type": "application/json"
        }
    
    def add_entry(self, entry: MemoryEntry) -> str:
        """Add a memory entry to cloud storage."""
        try:
            response = requests.post(
                f"{self.api_url}/api/v1/memory/add",
                json=entry.model_dump(),
                headers=self._get_headers(),
                timeout=10
            )
            response.raise_for_status()
            return response.json().get("entry_id", str(uuid.uuid4()))
        except requests.RequestException as e:
            print(f"Cloud memory unavailable ({e})")
            return str(uuid.uuid4())
    
    def search(self, query: str, k: int = 3) -> list[str]:
        """Search memory in cloud."""
        try:
            response = requests.post(
                f"{self.api_url}/api/v1/memory/search",
                json={"query": query, "k": k},
                headers=self._get_headers(),
                timeout=10
            )
            response.raise_for_status()
            return response.json().get("results", [])
        except requests.RequestException as e:
            print(f"Cloud memory unavailable ({e})")
            return []
    
    def get_recent(self, limit: int = 10) -> list[MemoryEntry]:
        """Get recent memory entries."""
        try:
            response = requests.get(
                f"{self.api_url}/api/v1/memory/recent?limit={limit}",
                headers=self._get_headers(),
                timeout=10
            )
            response.raise_for_status()
            data = response.json()
            return [MemoryEntry(**entry) for entry in data.get("entries", [])]
        except requests.RequestException as e:
            print(f"Cloud memory unavailable ({e})")
            return []


def build_cloud_memory_store() -> CloudMemoryStore:
    """Build the cloud memory store."""
    return CloudMemoryStore()