from __future__ import annotations

import ast
import json
from pathlib import Path
from typing import Any

from .schemas import RetrievedContext

# Simplified knowledge manager without LangChain embeddings
# Uses keyword-based search instead of vector embeddings


class KnowledgeManager:
    def __init__(self, root: Path | None = None) -> None:
        self.root = root or Path(__file__).resolve().parent.parent
        self.kb_dir = self.root / "knowledge_base"
        self.index_dir = self.root / ".agent_data" / "indices"
        self.index_dir.mkdir(parents=True, exist_ok=True)

    def _load_json_kb(self, filename: str) -> list[dict]:
        """Load JSON knowledge base files."""
        kb_path = self.kb_dir / filename
        if not kb_path.exists():
            return []
        try:
            payload = json.loads(kb_path.read_text(encoding="utf-8"))
            if isinstance(payload, dict) and "cases" in payload:
                return payload["cases"]
            return []
        except Exception:
            return []

    def retrieve(self, api_name: str, failure_domain: str, k: int = 6) -> list[RetrievedContext]:
        """Retrieve relevant knowledge using keyword matching."""
        contexts: list[RetrievedContext] = []
        
        # Load workflow context
        workflow_path = self.kb_dir / "correct_workflow.json"
        if workflow_path.exists():
            try:
                content = workflow_path.read_text(encoding="utf-8")
                contexts.append(RetrievedContext(
                    source=str(workflow_path),
                    title="Correct Workflow",
                    content=content[:3000],
                    metadata={"doc_type": "workflow"}
                ))
            except Exception:
                pass
        
        # Load domain-specific failures
        domain_files = {
            "protocol": "protocol_failures.json",
            "traffic": "traffic_failures.json",
            "generic": "generic_failures.json",
        }
        
        if failure_domain in domain_files:
            cases = self._load_json_kb(domain_files[failure_domain])
            for case in cases[:3]:
                contexts.append(RetrievedContext(
                    source=domain_files[failure_domain],
                    title=case.get("title", ""),
                    content=json.dumps(case, indent=2)[:2000],
                    metadata={"doc_type": "failure_case", "case_id": case.get("id", "")}
                ))
        
        # Load ixia.py API context if API name is known
        if api_name and api_name != "unknown":
            ixia_path = self.kb_dir / "ixia.py"
            if ixia_path.exists():
                try:
                    source = ixia_path.read_text(encoding="utf-8")
                    # Simple search for API method
                    if f"def {api_name}" in source:
                        # Find the method definition and surrounding context
                        lines = source.splitlines()
                        for i, line in enumerate(lines):
                            if f"def {api_name}" in line:
                                # Get surrounding context (50 lines before and after)
                                start = max(0, i - 20)
                                end = min(len(lines), i + 80)
                                api_content = "\n".join(lines[start:end])
                                contexts.append(RetrievedContext(
                                    source=str(ixia_path),
                                    title=f"IXIA.{api_name} API",
                                    content=api_content[:3000],
                                    metadata={"doc_type": "ixia_api", "api_name": api_name}
                                ))
                                break
                except Exception:
                    pass
        
        return contexts[:k]