from __future__ import annotations

import re
from dataclasses import dataclass

from .schemas import LogSummary


START_RE = re.compile(r"\[START\]\s+Starting\s+IXIA\.([A-Za-z0-9_]+)")
TIME_RE = re.compile(r"\[TIME\]\s+IXIA\.([A-Za-z0-9_]+)\s+executed")


@dataclass
class ParsedLog:
    lines: list[str]
    starts: list[tuple[int, str]]
    completions: list[tuple[int, str]]
    warnings: list[str]
    errors: list[str]


def parse_log(log_text: str) -> ParsedLog:
    starts: list[tuple[int, str]] = []
    completions: list[tuple[int, str]] = []
    warnings: list[str] = []
    errors: list[str] = []
    lines = [line.rstrip() for line in log_text.splitlines() if line.strip()]

    for idx, line in enumerate(lines):
        start_match = START_RE.search(line)
        time_match = TIME_RE.search(line)

        if start_match:
            starts.append((idx, start_match.group(1)))
        if time_match:
            completions.append((idx, time_match.group(1)))
        if "[warning]" in line.lower() or line.lstrip().startswith("-Warning"):
            warnings.append(line)
        if "[error]" in line.lower() or line.lstrip().startswith("-Error"):
            errors.append(line)

    return ParsedLog(
        lines=lines,
        starts=starts,
        completions=completions,
        warnings=warnings,
        errors=errors,
    )


def infer_failure_domain(parsed: ParsedLog) -> str:
    lowered = "\n".join(parsed.lines).lower()
    if any(token in lowered for token in ["traffic", "apply", "regenerate", "stateless", "get_stats", "flow statistics", "view does not exist"]):
        return "traffic"
    if any(token in lowered for token in ["protocol", "bgp", "ospf", "arp", "ns", "igmp", "mld", "isis", "ldp"]):
        return "protocol"
    return "generic"


def summarize_log(log_text: str) -> LogSummary:
    parsed = parse_log(log_text)
    flow_apis = [api for _, api in parsed.starts]
    candidate_failure_apis = [api for _, api in parsed.starts[-3:]] if parsed.starts else []

    primary_failure_api = candidate_failure_apis[-1] if candidate_failure_apis else "unknown"
    if parsed.errors:
        first_error_line_index = next(
            (idx for idx, line in enumerate(parsed.lines) if line in parsed.errors),
            len(parsed.lines),
        )
        prior_starts = [api for idx, api in parsed.starts if idx < first_error_line_index]
        if prior_starts:
            primary_failure_api = prior_starts[-1]

    asks_for_input: list[str] = []
    lowered = "\n".join(parsed.lines).lower()
    if "topology not found" in lowered:
        asks_for_input.append("Provide the topology or port/device mapping used before traffic start.")
    if "invalid" in lowered and "mac" in lowered:
        asks_for_input.append("Provide the destination MAC or endpoint parameters used for the traffic item.")

    return LogSummary(
        flow_apis=flow_apis,
        candidate_failure_apis=candidate_failure_apis,
        primary_failure_api=primary_failure_api,
        failure_domain=infer_failure_domain(parsed),  # type: ignore[arg-type]
        warnings=parsed.warnings,
        errors=parsed.errors,
        asks_for_input=asks_for_input,
    )
