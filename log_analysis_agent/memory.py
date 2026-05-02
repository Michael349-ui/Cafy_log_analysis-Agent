from __future__ import annotations

import json
from pathlib import Path

from .schemas import MemoryEntry


class MemoryStore:
    """Simplified memory store without FAISS embeddings - uses keyword matching."""
    
    def __init__(self, root: Path | None = None) -> None:
        self.root = root or Path(__file__).resolve().parent.parent
        self.memory_dir = self.root / ".agent_data" / "memory"
        self.memory_dir.mkdir(parents=True, exist_ok=True)
        self.memory_file = self.memory_dir / "memory_entries.jsonl"

    def _read_entries(self) -> list[MemoryEntry]:
        if not self.memory_file.exists():
            return []
        entries: list[MemoryEntry] = []
        for line in self.memory_file.read_text(encoding="utf-8").splitlines():
            if line.strip():
                entries.append(MemoryEntry.model_validate_json(line))
        return entries

    def add_entry(self, entry: MemoryEntry) -> None:
        with self.memory_file.open("a", encoding="utf-8") as handle:
            handle.write(entry.model_dump_json() + "\n")

    def replace_with_correction(self, correction: MemoryEntry) -> int:
        """Remove stale entries for this issue, then append the corrected memory."""
        entries = self._read_entries()
        superseded = set(correction.supersedes)
        if correction.issue_fingerprint:
            superseded.add(correction.issue_fingerprint)

        retained: list[MemoryEntry] = []
        removed = 0
        for entry in entries:
            same_fingerprint = entry.issue_fingerprint in superseded
            same_issue_without_id = (
                not correction.supersedes
                and not entry.corrected
                and entry.api_name == correction.api_name
                and entry.failure_domain == correction.failure_domain
            )
            if same_fingerprint or same_issue_without_id:
                removed += 1
                continue
            retained.append(entry)

        self.memory_file.write_text(
            "".join(entry.model_dump_json() + "\n" for entry in retained),
            encoding="utf-8",
        )
        self.add_entry(correction)
        return removed

    def search(self, query: str, k: int = 3) -> list[str]:
        """Search memory using keyword matching."""
        entries = self._read_entries()
        query_terms = {term for term in query.lower().split() if term}
        scored: list[tuple[int, MemoryEntry]] = []

        for entry in entries:
            haystack = " ".join(
                [
                    entry.api_name,
                    entry.failure_domain,
                    entry.verdict,
                    entry.root_cause,
                    " ".join(entry.evidence),
                    " ".join(entry.resolution),
                ]
            ).lower()
            overlap = sum(1 for term in query_terms if term in haystack)
            scored.append((overlap, entry))

        scored.sort(key=lambda item: item[0], reverse=True)
        return [
            json.dumps(
                {
                    "memory_type": "correction" if entry.corrected else "analysis",
                    "issue_fingerprint": entry.issue_fingerprint,
                    "api_name": entry.api_name,
                    "failure_domain": entry.failure_domain,
                    "verdict": entry.verdict,
                    "root_cause": entry.root_cause,
                    "evidence": entry.evidence[:2],
                    "resolution": entry.resolution[:2],
                    "corrected": entry.corrected,
                }
            )
            for _, entry in scored[:k]
        ]
