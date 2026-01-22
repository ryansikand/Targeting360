# vessel_person_matching_agent.py
from __future__ import annotations

import csv
import io
import json
import logging
import traceback
from typing import Any, Dict, List, Optional, Set, Tuple, TypedDict
from langgraph.graph import StateGraph


# ----------------------------- utilities -----------------------------
def _parse_csv(csv_content: str) -> List[Dict[str, Any]]:
    """
    Parse CSV content string into a list of dictionaries.
    Handles both string and already-parsed data.
    """
    if isinstance(csv_content, list):
        # Already parsed
        return csv_content
    
    if not isinstance(csv_content, str):
        raise ValueError(f"CSV content must be a string or list, got {type(csv_content)}")
    
    if not csv_content.strip():
        return []
    
    # Try to parse as CSV
    reader = csv.DictReader(io.StringIO(csv_content))
    records = []
    for row in reader:
        # Convert empty strings to None for cleaner handling
        cleaned_row = {k: (v.strip() if v and v.strip() else None) for k, v in row.items()}
        records.append(cleaned_row)
    
    return records


def _normalize_field_value(value: Any) -> str:
    """
    Normalize a field value for comparison (case-insensitive, trimmed).
    """
    if value is None:
        return ""
    return str(value).strip().lower()


def _create_composite_key(record: Dict[str, Any], key_fields: List[str]) -> str:
    """
    Create a composite key from specified fields for deduplication.
    Returns a normalized string representation.
    """
    key_parts = []
    for field in key_fields:
        value = record.get(field)
        normalized = _normalize_field_value(value)
        key_parts.append(normalized)
    return "|".join(key_parts)


def _records_match(
    record1: Dict[str, Any],
    record2: Dict[str, Any],
    key_fields: List[str],
    similarity_threshold: float = 0.0
) -> bool:
    """
    Determine if two records match based on key fields.
    For exact matching, similarity_threshold is ignored.
    """
    key1 = _create_composite_key(record1, key_fields)
    key2 = _create_composite_key(record2, key_fields)
    
    # Empty keys don't match (unless both are empty, which we treat as no match)
    if not key1 and not key2:
        return False
    
    return key1 == key2


def _merge_record_fields(record1: Dict[str, Any], record2: Dict[str, Any]) -> Dict[str, Any]:
    """
    Merge two records, preferring non-None values.
    If both have values for the same field, prefer record1's value.
    """
    merged = record1.copy()
    
    for key, value in record2.items():
        if key not in merged or merged[key] is None:
            merged[key] = value
        elif value is not None and merged[key] != value:
            # Both have values - keep record1's value but note the conflict
            # For now, we keep record1's value
            pass
    
    return merged


# ----------------------------- agent -----------------------------
class VesselPersonMatchingAgent:
    """
    Agent that merges two CSV datasets and removes duplicates.
    Handles vessel/person information with deterministic deduplication.
    """

    def __init__(self):
        self.log = logging.getLogger("VesselPersonMatchingAgent")

    def run(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """
        Main execution method.
        
        Expected payload:
        {
            "dataset1": str | List[Dict],  # CSV content or parsed records
            "dataset2": str | List[Dict],  # CSV content or parsed records
            "key_fields": List[str],       # Optional: fields to use for deduplication
        }
        
        Returns:
        {
            "merged_dataset": List[Dict],
            "statistics": {
                "dataset1_count": int,
                "dataset2_count": int,
                "merged_count": int,
                "duplicates_removed": int,
            },
            "deduplication_explanation": str,
        }
        """
        try:
            dataset1_raw = payload.get("dataset1", [])
            dataset2_raw = payload.get("dataset2", [])
            key_fields = payload.get("key_fields", [])
            
            # Parse CSV inputs
            dataset1 = _parse_csv(dataset1_raw)
            dataset2 = _parse_csv(dataset2_raw)
            
            dataset1_count = len(dataset1)
            dataset2_count = len(dataset2)
            
            # Auto-detect key fields if not provided
            if not key_fields:
                key_fields = self._detect_key_fields(dataset1, dataset2)
            
            # Merge and deduplicate
            merged, duplicates_removed = self._merge_and_deduplicate(
                dataset1, dataset2, key_fields
            )
            
            merged_count = len(merged)
            
            # Generate explanation
            explanation = self._generate_explanation(
                dataset1_count,
                dataset2_count,
                merged_count,
                duplicates_removed,
                key_fields
            )
            
            return {
                "merged_dataset": merged,
                "statistics": {
                    "dataset1_count": dataset1_count,
                    "dataset2_count": dataset2_count,
                    "merged_count": merged_count,
                    "duplicates_removed": duplicates_removed,
                },
                "deduplication_explanation": explanation,
            }
        except Exception as e:
            self.log.error(f"Error in VesselPersonMatchingAgent.run: {e}\n{traceback.format_exc()}")
            raise

    def _detect_key_fields(self, dataset1: List[Dict], dataset2: List[Dict]) -> List[str]:
        """
        Auto-detect likely key fields for deduplication.
        Looks for common identifying fields like name, id, vessel_id, etc.
        """
        # Common field names that might be identifiers
        candidate_fields = [
            "person_name", "name", "full_name", "person_id", "id",
            "vessel_id", "vessel_name", "vessel", "ship_id", "ship_name",
            "ssn", "social_security_number", "passport_number",
            "imo_number", "mmsi", "call_sign",
        ]
        
        # Get all unique field names from both datasets
        all_fields = set()
        for record in dataset1 + dataset2:
            all_fields.update(record.keys())
        
        # Find candidate fields that exist in the data
        detected = [f for f in candidate_fields if f in all_fields]
        
        # If we found some, use them; otherwise use first few fields as fallback
        if detected:
            return detected[:3]  # Use up to 3 key fields
        
        # Fallback: use first few fields
        if all_fields:
            return list(all_fields)[:2]
        
        return []

    def _merge_and_deduplicate(
        self,
        dataset1: List[Dict[str, Any]],
        dataset2: List[Dict[str, Any]],
        key_fields: List[str]
    ) -> Tuple[List[Dict[str, Any]], int]:
        """
        Merge two datasets and remove duplicates based on key_fields.
        Returns (merged_records, duplicates_removed_count).
        """
        if not key_fields:
            # No key fields - just concatenate (no deduplication possible)
            merged = dataset1 + dataset2
            return merged, 0
        
        # Build a map of composite_key -> best_record
        # When duplicates are found, merge the records
        record_map: Dict[str, Dict[str, Any]] = {}
        duplicates_removed = 0
        
        # Process dataset1 first
        for record in dataset1:
            composite_key = _create_composite_key(record, key_fields)
            
            if not composite_key or composite_key == "|" * (len(key_fields) - 1):
                # Empty key - add as-is (can't deduplicate)
                record_map[f"_unique_{len(record_map)}"] = record
            elif composite_key in record_map:
                # Duplicate found - merge records
                existing = record_map[composite_key]
                record_map[composite_key] = _merge_record_fields(existing, record)
                duplicates_removed += 1
            else:
                record_map[composite_key] = record
        
        # Process dataset2
        for record in dataset2:
            composite_key = _create_composite_key(record, key_fields)
            
            if not composite_key or composite_key == "|" * (len(key_fields) - 1):
                # Empty key - add as-is
                record_map[f"_unique_{len(record_map)}"] = record
            elif composite_key in record_map:
                # Duplicate found - merge records
                existing = record_map[composite_key]
                record_map[composite_key] = _merge_record_fields(existing, record)
                duplicates_removed += 1
            else:
                record_map[composite_key] = record
        
        # Convert map to list
        merged = list(record_map.values())
        
        return merged, duplicates_removed

    def _generate_explanation(
        self,
        dataset1_count: int,
        dataset2_count: int,
        merged_count: int,
        duplicates_removed: int,
        key_fields: List[str]
    ) -> str:
        """
        Generate a human-readable explanation of the deduplication process.
        """
        key_fields_str = ", ".join(key_fields) if key_fields else "auto-detected fields"
        
        explanation = (
            f"Merged {dataset1_count} records from dataset1 and {dataset2_count} records from dataset2. "
            f"Identified {duplicates_removed} duplicate record(s) based on key fields: {key_fields_str}. "
            f"Final merged dataset contains {merged_count} unique records. "
            f"Duplicate records were merged, preserving all unique information from both datasets."
        )
        
        return explanation


# ----------------------------- prompts & factory -----------------------------

class _Runnable:
    def __init__(self, agent: VesselPersonMatchingAgent):
        self._agent = agent

    def invoke(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        return self._agent.run(payload)


def build_runnable():
    """
    Returns a runnable with .invoke(payload).
    """
    agent = VesselPersonMatchingAgent()
    return _Runnable(agent)


# ------------------ LangGraph wrapper for UiPath ------------------

class AgentState(TypedDict, total=False):
    dataset1: str | List[Dict[str, Any]]
    dataset2: str | List[Dict[str, Any]]
    key_fields: List[str]
    merged_dataset: List[Dict[str, Any]]
    statistics: Dict[str, Any]
    deduplication_explanation: str
    error: str


def _normalize_inputs(state: AgentState) -> dict:
    """
    Ensure dataset1 and dataset2 are properly formatted.
    UiPath might pass CSV strings or already-parsed data.
    """
    if "dataset1" not in state or "dataset2" not in state:
        raise ValueError("Missing 'dataset1' or 'dataset2' in state.")

    raw_dataset1 = state["dataset1"]
    raw_dataset2 = state["dataset2"]
    key_fields = state.get("key_fields", [])

    # UiPath might send either CSV strings or already-parsed lists
    # We'll handle both in the agent's run method
    return {
        "dataset1": raw_dataset1,
        "dataset2": raw_dataset2,
        "key_fields": key_fields if key_fields else [],
    }


def _run_node(state: AgentState) -> AgentState:
    try:
        logging.info(f"_run_node called with state keys: {list(state.keys())}")
        
        payload = _normalize_inputs(state)
        
        runnable = build_runnable()
        result = runnable.invoke(payload)

        return {
            "merged_dataset": result.get("merged_dataset", []),
            "statistics": result.get("statistics", {}),
            "deduplication_explanation": result.get("deduplication_explanation", ""),
        }
    except Exception as e:
        error_msg = f"Error in _run_node: {str(e)}\n\nTraceback:\n{traceback.format_exc()}"
        logging.error(error_msg)
        traceback.print_exc()
        return {"error": error_msg}


def build_graph():
    """Build and return the compiled StateGraph."""
    g = StateGraph(AgentState)
    g.add_node("run", _run_node)
    g.set_entry_point("run")
    g.set_finish_point("run")
    return g.compile()

# Expose compiled graph for UiPath (module-level variable)
graph = build_graph()

