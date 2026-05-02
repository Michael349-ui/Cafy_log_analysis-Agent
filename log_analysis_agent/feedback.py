from __future__ import annotations

import json
import uuid
from pathlib import Path

from .memory import MemoryStore
from .schemas import MemoryEntry


class FeedbackStore:
    def __init__(self, root: Path | None = None) -> None:
        self.root = root or Path(__file__).resolve().parent.parent
        self.feedback_dir = self.root / ".agent_data" / "feedback"
        self.feedback_dir.mkdir(parents=True, exist_ok=True)
        self.feedback_file = self.feedback_dir / "feedback_records.jsonl"
        self.memory = MemoryStore(root=self.root)

    def record_feedback(self, payload: dict) -> str:
        feedback_id = str(uuid.uuid4())
        correction_payload = payload.get("corrected_response") or payload
        record = {
            "feedback_id": feedback_id,
            "feedback_type": "correction",
            **payload,
        }

        corrected_answer = correction_payload
        if corrected_answer:
            supersedes = payload.get("supersedes") or payload.get("supersedes_issue_fingerprint")
            if isinstance(supersedes, str):
                supersedes = [supersedes]
            supersedes = supersedes or []
            issue_fingerprint = payload.get("issue_fingerprint") or (supersedes[0] if supersedes else feedback_id)
            memory_entry = MemoryEntry(
                issue_fingerprint=issue_fingerprint,
                api_name=corrected_answer.get("primary_failure_api", "unknown"),
                failure_domain=corrected_answer.get("failure_domain", "generic"),
                verdict=corrected_answer.get("verdict", "inconclusive"),
                root_cause=corrected_answer.get("root_cause", ""),
                evidence=corrected_answer.get("evidence", []),
                resolution=corrected_answer.get("resolution", corrected_answer.get("recommended_next_steps", [])),
                corrected=True,
                supersedes=supersedes,
            )
            removed_count = self.memory.replace_with_correction(memory_entry)
            record["removed_stale_memory_entries"] = removed_count

        with self.feedback_file.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(record) + "\n")

        return feedback_id
