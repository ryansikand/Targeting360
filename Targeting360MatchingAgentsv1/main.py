# main.py

from __future__ import annotations
import json
import os
import sys
from typing import Any, Dict, List, Union, TypedDict

from vessel_person_matching_agent import build_runnable  # <- your agent file

# -------------------------------------------------------------------
# Prompts – the full text lives in UiPath; these are just placeholders
# -------------------------------------------------------------------
SYSTEM_PROMPT = "You are a Vessel and Person Data Matching Agent."
USER_PROMPT = "Merge the provided CSV datasets in {{dataset1}} and {{dataset2}}."


# -------------------------------------------------------------------
# LangGraph-style state + node (mirrors Invoice-Agent-main pattern)
# -------------------------------------------------------------------
class AgentState(TypedDict, total=False):
    # Inputs (two separate CSV datasets)
    dataset1: Union[str, List[Dict[str, Any]]]       # CSV string or already-parsed list
    dataset2: Union[str, List[Dict[str, Any]]]       # CSV string or already-parsed list
    key_fields: List[str]                            # Optional: fields to use for deduplication

    # Outputs
    merged_dataset: List[Dict[str, Any]]             # Merged and deduplicated records
    statistics: Dict[str, Any]                       # Processing statistics
    deduplication_explanation: str                   # Human-readable explanation
    error: str


def _resolve_input(state: AgentState) -> Dict[str, Any]:
    """
    Normalize UiPath inputs into the payload the agent expects:
      {
        "dataset1": [...],
        "dataset2": [...],
        "key_fields": [...]
      }

    dataset1/dataset2 can be passed either as:
      - parsed JSON (list of objects), or
      - CSV string, or
      - stringified JSON.
    """
    if "dataset1" not in state or "dataset2" not in state:
        raise ValueError("No input found. Provide 'dataset1' and 'dataset2'.")

    raw_dataset1 = state["dataset1"]
    raw_dataset2 = state["dataset2"]
    key_fields = state.get("key_fields", [])

    # dataset1: allow CSV string, JSON string, or list
    if isinstance(raw_dataset1, str):
        # Try to parse as JSON first, if that fails treat as CSV
        try:
            dataset1 = json.loads(raw_dataset1)
            if not isinstance(dataset1, list):
                # JSON parsed but not a list - treat original as CSV
                dataset1 = raw_dataset1
        except (json.JSONDecodeError, TypeError):
            # Not valid JSON - treat as CSV
            dataset1 = raw_dataset1
    else:
        dataset1 = raw_dataset1

    # dataset2: same handling
    if isinstance(raw_dataset2, str):
        try:
            dataset2 = json.loads(raw_dataset2)
            if not isinstance(dataset2, list):
                dataset2 = raw_dataset2
        except (json.JSONDecodeError, TypeError):
            dataset2 = raw_dataset2
    else:
        dataset2 = raw_dataset2

    return {
        "dataset1": dataset1,
        "dataset2": dataset2,
        "key_fields": key_fields if key_fields else [],
    }


def _execute_node(state: AgentState) -> AgentState:
    try:
        payload = _resolve_input(state)
        runnable = build_runnable()
        result = runnable.invoke(payload)
        return AgentState(
            merged_dataset=result.get("merged_dataset", []),
            statistics=result.get("statistics", {}),
            deduplication_explanation=result.get("deduplication_explanation", ""),
        )
    except Exception as e:
        return AgentState(error=str(e))


# -------------------------------------------------------------------
# Local / CLI helper (for testing)
# -------------------------------------------------------------------
def _read_input() -> Dict[str, Any]:
    """
    Local testing helper.

    Supports:
      python main.py --input-file sample.json

    Where sample.json is:
      {
        "dataset1": "...",  # CSV string or array
        "dataset2": "...",  # CSV string or array
        "key_fields": ["person_name", "vessel_id"]  # Optional
      }
    """
    args = sys.argv[1:]
    if "--input-file" in args:
        p = args[args.index("--input-file") + 1]
        with open(p, "r", encoding="utf-8") as f:
            return json.load(f)

    # Or read from stdin if you want to simulate UiPath:
    if not sys.stdin.isatty():
        raw = sys.stdin.read().strip()
        if raw:
            return json.loads(raw)

    raise SystemExit("Provide --input-file <path> or pipe JSON on stdin.")


# -------------------------------------------------------------------
# Entry point
# -------------------------------------------------------------------
if __name__ == "__main__":
    # For local testing, we read a combined JSON and then
    # initialize the two inputs (dataset1 + dataset2) explicitly.
    payload = _read_input()

    if "dataset1" not in payload or "dataset2" not in payload:
        raise SystemExit("Input JSON must contain top-level 'dataset1' and 'dataset2'.")

    state = AgentState(
        dataset1=payload["dataset1"],
        dataset2=payload["dataset2"],
        key_fields=payload.get("key_fields", []),
    )

    out = _execute_node(state)
    if "error" in out:
        print(json.dumps({"error": out["error"]}, indent=2))
    else:
        print(json.dumps({
            "merged_dataset": out.get("merged_dataset", []),
            "statistics": out.get("statistics", {}),
            "deduplication_explanation": out.get("deduplication_explanation", ""),
        }, indent=2))
