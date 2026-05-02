from __future__ import annotations

import os
from typing import Any

from .schemas import RCAResponse


class CodexMCPClient:
    """
    Client for Codex MCP tool calls.
    This replaces the LLM-based approach with MCP tool invocations.
    """
    
    def __init__(self, mcp_server_url: str | None = None) -> None:
        self.mcp_server_url = mcp_server_url or os.getenv("MCP_SERVER_URL", "http://localhost:8080")
        self.api_key = os.getenv("CODEX_API_KEY", "")
    
    def analyze_with_tools(self, prompt: str, context: dict) -> RCAResponse:
        """
        Use MCP tools to analyze log and provide RCA.
        This simulates what Codex would do via MCP tool calls.
        """
        # In a real implementation, this would call Codex MCP tools
        # For now, we'll create a structured response based on the context
        from .schemas import RCAResponse
        
        # Parse the context to determine the analysis
        log_summary = context.get("log_summary", {})
        log_text = context.get("log_text", "")
        rtk_facts = context.get("rtk_facts", {})
        
        # Simple heuristic-based analysis (placeholder for actual MCP tool calls)
        primary_failure_api = log_summary.get("primary_failure_api", "unknown")
        failure_domain = log_summary.get("failure_domain", "generic")
        errors = log_summary.get("errors", [])
        warnings = log_summary.get("warnings", [])
        
        correction = None
        corrections = rtk_facts.get("memory_corrections") or []
        if corrections:
            correction = corrections[0]

        # Determine verdict based on compact RTK facts first.
        verdict = "inconclusive"
        root_cause = "Analysis pending via Codex MCP"
        recommended_next_steps = [
            f"Verify {primary_failure_api} parameters",
            "Check workflow order in correct_workflow.json",
            "Review ixia.py API documentation"
        ]

        if correction:
            verdict = correction.get("verdict", "inconclusive")
            root_cause = correction.get("root_cause", root_cause)
            recommended_next_steps = correction.get("resolution", recommended_next_steps)
        elif (
            primary_failure_api == "get_stats"
            and rtk_facts.get("log_signals", {}).get("has_stats_view_missing")
        ):
            verdict = "parameter_issue"
            root_cause = (
                "Stats view was not available: the requested view_name may be wrong, "
                "or the traffic item tracking needed to create that view may not be enabled."
            )
            recommended_next_steps = [
                "Verify the view_name parameter passed to get_stats.",
                "Enable the required traffic item tracking for the expected statistics view.",
                "Confirm the requested statistics view exists in the IxNetwork GUI.",
            ]
        elif rtk_facts.get("log_signals", {}).get("has_no_encapsulated_resources"):
            verdict = "parameter_issue"
            root_cause = (
                f"{primary_failure_api} could not resolve the IxNetwork object referenced "
                "by the supplied parameters."
            )
            recommended_next_steps = [
                f"Verify the exact parameters passed to {primary_failure_api}.",
                "Confirm the referenced topology, device group, route, or endpoint exists in the session.",
                "Check for skipped setup steps before this API call.",
            ]
        
        if "topology not found" in log_text.lower():
            verdict = "workflow_issue"
            root_cause = "Protocols not started before traffic - missing start_protocols() call"
        elif not correction and "invalid" in log_text.lower() and "mac" in log_text.lower():
            verdict = "parameter_issue"
            root_cause = "Traffic endpoints unresolved - ARP/NS not completed before apply"
        elif verdict == "inconclusive" and errors:
            verdict = "parameter_issue"
            root_cause = f"Errors detected in {primary_failure_api} - check parameters"
        
        return RCAResponse(
            verdict=verdict,
            confidence=0.7,
            primary_failure_api=primary_failure_api,
            failure_domain=failure_domain,
            root_cause=root_cause,
            evidence=errors[:3] + warnings[:2],
            workflow_assessment=self._workflow_assessment(rtk_facts),
            parameter_assessment=self._parameter_assessment(rtk_facts),
            code_assessment=self._code_assessment(rtk_facts),
            requested_inputs=log_summary.get("asks_for_input", []),
            recommended_next_steps=recommended_next_steps,
            memory_summary=f"Primary failure: {primary_failure_api} in {failure_domain} domain"
        )

    def _workflow_assessment(self, rtk_facts: dict[str, Any]) -> str:
        missing = rtk_facts.get("missing_workflow_steps") or []
        if missing:
            return "Missing or unobserved workflow steps: " + "; ".join(missing)
        step = rtk_facts.get("workflow_step") or {}
        return step.get("step", "No workflow mismatch identified from compact retrieval.")

    def _parameter_assessment(self, rtk_facts: dict[str, Any]) -> str:
        signature = rtk_facts.get("api_signature") or {}
        if not signature:
            return "No API signature found in compact retrieval."
        required = ", ".join(signature.get("required_args", [])) or "none"
        optional = ", ".join(signature.get("optional_args", [])[:5]) or "none"
        return f"Required args: {required}. Optional args include: {optional}."

    def _code_assessment(self, rtk_facts: dict[str, Any]) -> str:
        signature = rtk_facts.get("api_signature") or {}
        doc_summary = signature.get("doc_summary")
        if doc_summary:
            return doc_summary
        return "No code-level claim beyond the compact API signature."


def build_mcp_client() -> CodexMCPClient:
    """Build the Codex MCP client."""
    return CodexMCPClient()


# Keep embeddings for knowledge retrieval (still needed)
def build_embeddings():
    """Placeholder for embeddings - can be removed if not needed with MCP."""
    # With Codex MCP, we might not need embeddings for semantic search
    # But keeping for knowledge base retrieval
    return None
