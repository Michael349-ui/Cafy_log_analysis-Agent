from log_analysis_agent.bootstrap import bootstrap_local_site_packages

bootstrap_local_site_packages()

import argparse
import json
import sys
from pathlib import Path

from log_analysis_agent.agent import LogAnalysisAgent
from log_analysis_agent.feedback import FeedbackStore


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="IXIA log analysis agent - Codex MCP version")
    parser.add_argument(
        "--log-file",
        type=Path,
        help="Path to a log file. If omitted, stdin or interactive paste mode is used.",
    )
    parser.add_argument(
        "--feedback-file",
        type=Path,
        help="Optional JSON feedback file with corrected fields.",
    )
    parser.add_argument(
        "--print-context",
        action="store_true",
        help="Include retrieved context blocks in the response.",
    )
    # MCP server mode
    parser.add_argument(
        "--mcp-server",
        action="store_true",
        help="Run as MCP server (JSON-RPC over stdin/stdout).",
    )
    return parser


def read_log_from_prompt() -> str:
    print("Paste the IXIA failure log below. Press Ctrl+Z then Enter to finish on Windows.")
    print("Leave a blank line and press Enter only if you want to cancel.")

    lines: list[str] = []
    while True:
        try:
            line = input()
        except EOFError:
            break

        if not lines and not line.strip():
            break

        lines.append(line)

    return "\n".join(lines).strip()


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()

    if args.mcp_server:
        run_mcp_server()
        return

    if args.feedback_file:
        payload = json.loads(args.feedback_file.read_text(encoding="utf-8"))
        store = FeedbackStore()
        feedback_id = store.record_feedback(payload)
        print(json.dumps({"status": "recorded", "feedback_id": feedback_id}, indent=2))
        return

    if args.log_file:
        log_text = args.log_file.read_text(encoding="utf-8")
    else:
        if sys.stdin.isatty():
            log_text = read_log_from_prompt()
        else:
            log_text = sys.stdin.read().strip()

    if not log_text:
        raise SystemExit("No log input provided.")

    agent = LogAnalysisAgent()
    response = agent.analyze(log_text=log_text, include_context=args.print_context)
    print(json.dumps(response, indent=2))


def run_mcp_server() -> None:
    """
    Run as MCP server - handles JSON-RPC requests from Codex.
    """
    import io
    from log_analysis_agent.agent import LogAnalysisAgent
    
    agent = LogAnalysisAgent()
    
    # Read initial JSON-RPC request
    request = json.load(sys.stdin)
    
    method = request.get("method", "")
    params = request.get("params", {})
    
    if method == "tools/list":
        # Return list of available tools
        result = {
            "tools": [
                {
                    "name": "analyze_ixia_log",
                    "description": "Analyze IXIA traffic/protocol failure logs and provide root cause analysis",
                    "inputSchema": {
                        "type": "object",
                        "properties": {
                            "log_text": {
                                "type": "string",
                                "description": "The IXIA log text to analyze"
                            },
                            "include_context": {
                                "type": "boolean",
                                "description": "Include retrieved knowledge base context in response",
                                "default": False
                            }
                        },
                        "required": ["log_text"]
                    }
                },
                {
                    "name": "record_feedback",
                    "description": "Record corrected RCA feedback for learning",
                    "inputSchema": {
                        "type": "object",
                        "properties": {
                            "verdict": {"type": "string"},
                            "primary_failure_api": {"type": "string"},
                            "failure_domain": {"type": "string"},
                            "root_cause": {"type": "string"},
                            "evidence": {"type": "array", "items": {"type": "string"}},
                            "resolution": {"type": "array", "items": {"type": "string"}}
                        },
                        "required": ["verdict", "root_cause"]
                    }
                }
            ]
        }
        print(json.dumps({"jsonrpc": "2.0", "id": request.get("id"), "result": result}))
        return
    
    elif method == "tools/call":
        tool_name = params.get("name", "")
        tool_args = params.get("arguments", {})
        
        if tool_name == "analyze_ixia_log":
            log_text = tool_args.get("log_text", "")
            include_context = tool_args.get("include_context", False)
            
            response = agent.analyze(log_text=log_text, include_context=include_context)
            print(json.dumps({"jsonrpc": "2.0", "id": request.get("id"), "result": response}))
            return
        
        elif tool_name == "record_feedback":
            store = FeedbackStore()
            feedback_id = store.record_feedback(tool_args)
            print(json.dumps({"jsonrpc": "2.0", "id": request.get("id"), "result": {"status": "recorded", "feedback_id": feedback_id}}))
            return
    
    # Unknown method
    print(json.dumps({
        "jsonrpc": "2.0",
        "id": request.get("id"),
        "error": {"code": -32601, "message": "Method not found"}
    }))


if __name__ == "__main__":
    main()