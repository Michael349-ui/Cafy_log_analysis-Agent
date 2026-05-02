from __future__ import annotations

import ast
import json
import re
from pathlib import Path
from typing import Any

from .memory import MemoryStore
from .schemas import LogSummary


class RetrievalToolkit:
    """Compact local retrieval tools for RCA facts.

    The analyzer needs facts, not large source chunks. These helpers return
    small structured payloads so prompts stay focused and cheap.
    """

    def __init__(self, root: Path | None = None, memory: MemoryStore | None = None) -> None:
        self.root = root or Path(__file__).resolve().parent.parent
        self.kb_dir = self.root / "knowledge_base"
        self.memory = memory or MemoryStore(root=self.root)

    def build_facts(self, summary: LogSummary, log_text: str) -> dict[str, Any]:
        error_signature = self.get_error_signature(summary.errors)
        return {
            "api_name": summary.primary_failure_api,
            "failure_domain": summary.failure_domain,
            "flow_apis": summary.flow_apis,
            "missing_workflow_steps": self.get_missing_workflow_steps(summary.flow_apis),
            "error_signature": error_signature,
            "workflow_step": self.get_workflow_step(summary.primary_failure_api),
            "api_signature": self.get_api_signature(summary.primary_failure_api),
            "failure_cases": self.get_failure_cases(
                summary.primary_failure_api,
                summary.failure_domain,
                error_signature,
            ),
            "memory_corrections": self.get_memory_corrections(
                summary.primary_failure_api,
                summary.failure_domain,
                error_signature,
            ),
            "log_signals": self.get_log_signals(log_text),
        }

    def get_workflow_step(self, api_name: str) -> dict[str, str]:
        workflow_path = self.kb_dir / "correct_workflow.json"
        if not workflow_path.exists():
            return {}
        try:
            payload = json.loads(workflow_path.read_text(encoding="utf-8"))
        except Exception:
            return {}

        workflow = payload.get("workflow", {})
        for label, value in workflow.items():
            if api_name and api_name in value:
                return {"step": label, "apis": value}
        return {}

    def get_missing_workflow_steps(self, flow_apis: list[str]) -> list[str]:
        required_order = [
            ("connect_to_session", "connect to an IxNetwork session"),
            ("start_protocols", "start protocols before traffic operations"),
            ("apply_traffic", "apply traffic before stats collection"),
            ("regenerate_traffic", "regenerate traffic before stats collection"),
        ]
        if not flow_apis:
            return []

        missing: list[str] = []
        flow = set(flow_apis)
        if "get_stats" in flow:
            for api, description in required_order:
                if api not in flow and not (api == "connect_to_session" and "create_session" in flow):
                    missing.append(description)
        return missing

    def get_api_signature(self, api_name: str) -> dict[str, Any]:
        if not api_name or api_name == "unknown":
            return {}

        ixia_path = self.kb_dir / "ixia.py"
        if not ixia_path.exists():
            return {}
        try:
            source = ixia_path.read_text(encoding="utf-8")
            tree = ast.parse(source)
        except Exception:
            return {}

        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef) and node.name == api_name:
                args = [arg.arg for arg in node.args.args if arg.arg != "self"]
                defaults_count = len(node.args.defaults)
                required_count = max(0, len(args) - defaults_count)
                doc = ast.get_docstring(node) or ""
                return {
                    "name": api_name,
                    "required_args": args[:required_count],
                    "optional_args": args[required_count:],
                    "accepts_kwargs": node.args.kwarg is not None,
                    "doc_summary": self._compact_doc(doc),
                }
        return {}

    def get_failure_cases(
        self,
        api_name: str,
        failure_domain: str,
        error_signature: str,
        limit: int = 2,
    ) -> list[dict[str, Any]]:
        filename = {
            "protocol": "protocol_failures.json",
            "traffic": "traffic_failures.json",
            "generic": "generic_failures.json",
        }.get(failure_domain, "generic_failures.json")
        kb_path = self.kb_dir / filename
        if not kb_path.exists():
            return []

        try:
            payload = json.loads(kb_path.read_text(encoding="utf-8"))
        except Exception:
            return []

        terms = set((api_name + " " + error_signature).lower().split())
        scored: list[tuple[int, dict[str, Any]]] = []
        for case in payload.get("cases", []):
            text = json.dumps(case).lower()
            score = sum(1 for term in terms if term and term in text)
            scored.append((score, case))

        scored.sort(key=lambda item: item[0], reverse=True)
        return [
            {
                "id": case.get("id", ""),
                "title": case.get("title", ""),
                "likely_causes": case.get("likely_causes", [])[:3],
                "required_checks": case.get("required_checks", [])[:3],
            }
            for _, case in scored[:limit]
        ]

    def get_memory_corrections(
        self,
        api_name: str,
        failure_domain: str,
        error_signature: str,
        limit: int = 2,
    ) -> list[dict[str, Any]]:
        entries = self.memory._read_entries()
        terms = set((api_name + " " + failure_domain + " " + error_signature).lower().split())
        scored: list[tuple[int, Any]] = []
        for entry in entries:
            if not entry.corrected:
                continue
            if entry.api_name != api_name:
                continue
            text = " ".join(
                [
                    entry.api_name,
                    entry.failure_domain,
                    entry.verdict,
                    entry.root_cause,
                    " ".join(entry.evidence),
                    " ".join(entry.resolution),
                ]
            ).lower()
            score = sum(1 for term in terms if term and term in text)
            if entry.api_name == api_name:
                score += 3
            if entry.failure_domain == failure_domain:
                score += 1
            scored.append((score, entry))

        scored.sort(key=lambda item: item[0], reverse=True)
        return [
            {
                "issue_fingerprint": entry.issue_fingerprint,
                "verdict": entry.verdict,
                "root_cause": entry.root_cause,
                "evidence": entry.evidence[:2],
                "resolution": entry.resolution[:2],
            }
            for score, entry in scored[:limit]
            if score > 0
        ]

    def get_error_signature(self, errors: list[str]) -> str:
        if not errors:
            return ""
        error = errors[0]
        if "does not exist" in error:
            return "stats view does not exist"
        if "no encapsulated resources" in error:
            match = re.search(r"Failed to get the\s+(.+?)\s+property", error)
            return f"{match.group(1)} no encapsulated resources" if match else "no encapsulated resources"
        return error[-240:]

    def get_log_signals(self, log_text: str) -> dict[str, bool]:
        lowered = log_text.lower()
        return {
            "has_traffic_not_started_error": "traffic not started" in lowered,
            "has_stats_view_missing": "view does not exist" in lowered,
            "has_no_encapsulated_resources": "no encapsulated resources" in lowered,
            "has_invalid_mac_or_vpn": "invalid" in lowered and ("mac" in lowered or "vpn" in lowered),
        }

    def _compact_doc(self, doc: str) -> str:
        lines = [line.strip() for line in doc.splitlines() if line.strip()]
        kept = [
            line
            for line in lines
            if line.startswith(":param")
            or line.startswith(":return")
            or "view_name" in line
            or "exact names" in line
        ]
        return " ".join(kept[:12])[:900]
