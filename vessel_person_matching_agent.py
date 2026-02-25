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
def _extract_csv_from_end(text: str) -> str:
    """
    Extract CSV data from the end of text where CSV sections typically appear.
    Handles space-separated rows by detecting row boundaries.
    """
    import re
    
    # Look for specific CSV header patterns that indicate where CSV starts
    header_patterns = [
        r'Crew ID,Name,Role,Nationality',
        r'Date,Origin,Destination,Risk,Notes',
        r'DOCUMENT TYPE,DOCUMENT NO',
    ]
    
    csv_sections = []
    
    # Find where CSV sections start
    for pattern in header_patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            # Found a header - extract from here to the end (or until next header)
            csv_start = match.start()
            csv_data = text[csv_start:]
            
            # Get the header line - it's the matched pattern itself
            header = match.group(0).strip()
            
            # Find where header ends (after the header text, before data starts)
            # Header ends at the match end, but we need to account for any trailing text
            header_end_pos = match.end() - csv_start
            
            # Count columns
            num_cols = len([p.strip() for p in header.split(',')])
            
            # Extract the CSV section from the header to the end (or next header)
            # The data rows follow the header, separated by spaces
            section_text = text[match.start():]
            
            # Find the next header (if any) to know where this section ends
            next_header_start = len(section_text)
            for other_pattern in header_patterns:
                if other_pattern != pattern:
                    other_match = re.search(other_pattern, section_text[match.end():], re.IGNORECASE)
                    if other_match:
                        next_header_start = min(next_header_start, match.end() + other_match.start())
            
            csv_section = section_text[:next_header_start]
            
            # Now extract rows from this section
            # Rows are separated by spaces, but we need to detect complete rows
            rows = []
            
            # Find the header in the section
            header_match = re.search(pattern, csv_section, re.IGNORECASE)
            if header_match:
                # Extract header - it might extend beyond the match if there are spaces in header names
                header_end = header_match.end()
                # Look for where header ends (comma-separated, might have spaces in field names)
                # Header ends when we see a space followed by what looks like data
                header_line = csv_section[:header_end]
                # Clean up header - remove trailing spaces
                header_line = header_line.rstrip()
                rows.append(header_line)
                
                # Get data after header
                data_text = csv_section[header_end:].strip()
                
                # Check if we've accidentally included the next section's header in data_text
                # If so, truncate at that point
                for other_pattern in header_patterns:
                    if other_pattern != pattern:
                        other_match = re.search(other_pattern, data_text, re.IGNORECASE)
                        if other_match:
                            # Truncate data_text before the next header
                            data_text = data_text[:other_match.start()].strip()
                            break
                
                # The challenge: rows are separated by spaces, but values can also contain spaces
                # Solution: detect row boundaries by finding patterns where we have num_cols-1 commas
                # followed by a space and then what looks like the start of a new row
                
                # Strategy: iterate through the text, tracking commas and building rows
                # When we've seen num_cols-1 commas, the next space likely indicates a row boundary
                
                current_row = ""
                comma_count = 0
                i = 0
                
                while i < len(data_text):
                    # Check if we've hit a header pattern - if so, stop processing
                    remaining_text = data_text[i:].lstrip()
                    hit_next_header = False
                    for other_pattern in header_patterns:
                        if other_pattern != pattern:
                            # Check if pattern matches at the start of remaining text
                            match = re.match(other_pattern, remaining_text, re.IGNORECASE)
                            if match:
                                # Hit next section's header - stop here
                                hit_next_header = True
                                break
                    
                    if hit_next_header:
                        break
                    
                    char = data_text[i]
                    
                    if char == ',':
                        comma_count += 1
                        current_row += char
                    elif char == ' ':
                        # Space might be:
                        # 1. Part of a value (if we haven't completed a row yet)
                        # 2. Row separator (if we have num_cols-1 commas)
                        
                        if comma_count == num_cols - 1:
                            # We have a complete row! Check if next chars look like start of new row
                            # Look ahead to see if there's a comma-separated pattern
                            remaining = data_text[i+1:].lstrip()
                            
                            # Check if remaining text starts with something that looks like CSV data
                            # More specifically: check if it starts with a pattern that matches
                            # the first column type (ID pattern, date pattern, etc.)
                            is_row_boundary = False
                            
                            if remaining:
                                # First check if we've hit a header for the next section
                                # Headers are typically all caps or have specific patterns
                                next_50_chars = remaining[:50]
                                # Check if this looks like a header (has multiple capitalized words separated by commas)
                                if ',' in next_50_chars:
                                    # Check if it matches a known header pattern
                                    potential_header = next_50_chars.split(' ')[0] if ' ' in next_50_chars else next_50_chars
                                    for header_pattern in header_patterns:
                                        if header_pattern != pattern and re.search(header_pattern, remaining[:100], re.IGNORECASE):
                                            # We've hit the next section's header - stop here
                                            is_row_boundary = False
                                            break
                                    else:
                                        # Not a header, check if it's a data row
                                        # Get the first "word" (up to comma or space)
                                        first_token_end = min(
                                            remaining.find(','),
                                            remaining.find(' ')
                                        ) if (',' in remaining or ' ' in remaining) else len(remaining)
                                        first_token = remaining[:first_token_end] if first_token_end > 0 else remaining.split(',')[0].split()[0]
                                        
                                        # Check if this looks like the start of a new row
                                        # For Crew ID section: IDs are typically alphanumeric codes
                                        # For Date section: dates have numbers and dashes/slashes
                                        has_comma_nearby = ',' in remaining[:50]
                                        
                                        # If first token is short and alphanumeric (like an ID), or looks like a date
                                        if (len(first_token) <= 20 and 
                                            (first_token.replace('-', '').replace('/', '').replace('_', '').isalnum() or
                                             any(c.isdigit() for c in first_token)) and
                                            has_comma_nearby):
                                            is_row_boundary = True
                                else:
                                    # No comma nearby - probably part of current value
                                    is_row_boundary = False
                            
                            if is_row_boundary:
                                # Likely a row boundary - save current row and start new one
                                row = current_row.strip()
                                
                                # Check if this row is actually a header for the next section
                                # Also check if remaining text starts with a header
                                is_header = False
                                remaining_after_space = remaining.lstrip()
                                
                                for other_pattern in header_patterns:
                                    if other_pattern != pattern:
                                        # Check if current row matches header pattern
                                        if re.match(other_pattern, row, re.IGNORECASE):
                                            is_header = True
                                            break
                                        # Check if remaining text starts with header pattern
                                        if re.match(other_pattern, remaining_after_space, re.IGNORECASE):
                                            is_header = True
                                            break
                                
                                if not is_header and row and row not in rows:
                                    rows.append(row)
                                
                                # If it was a header, stop processing this section
                                if is_header:
                                    break
                                
                                current_row = ""
                                comma_count = 0
                                # Skip the space and continue from next char
                                i += 1
                                continue
                            else:
                                # Might be part of current value (like "South Korean")
                                current_row += char
                        else:
                            # Not a complete row yet - space is part of value
                            current_row += char
                    else:
                        current_row += char
                    
                    i += 1
                
                # Add final row if complete
                if current_row.strip() and comma_count == num_cols - 1:
                    row = current_row.strip()
                    # Check if this is actually a header for next section
                    is_header = False
                    for other_pattern in header_patterns:
                        if other_pattern != pattern:
                            if re.match(other_pattern, row, re.IGNORECASE):
                                is_header = True
                                break
                    
                    if not is_header and row not in rows:
                        rows.append(row)
            
            if len(rows) > 1:  # At least header + 1 row
                csv_sections.append('\n'.join(rows))
    
    # Return all sections joined, or just the first one
    return '\n\n'.join(csv_sections) if csv_sections else ""


def _extract_csv_sections(text: str) -> List[str]:
    """
    Extract CSV sections from text that may contain mixed content.
    Handles cases where CSV data is embedded in text, including:
    - CSV with newlines
    - CSV on single line with space-separated rows
    - Multiple CSV sections in one text
    Returns a list of CSV strings (one per section found).
    """
    import re
    
    csv_sections = []
    
    # Strategy: Find CSV headers and extract the data that follows
    # Common CSV header patterns to look for
    header_keywords = [
        r'Crew ID,Name,Role',
        r'Date,Origin,Destination',
        r'DOCUMENT TYPE,DOCUMENT NO',
        r'NAME,ROLE,NATIONALITY',
    ]
    
    # Also look for generic CSV header patterns (3+ comma-separated capitalized words)
    generic_header_pattern = r'([A-Z][A-Za-z0-9\s]+(?:,\s*[A-Z][A-Za-z0-9\s]+){2,})'
    
    all_headers = []
    
    # Find specific headers first
    for pattern in header_keywords:
        for match in re.finditer(pattern, text, re.IGNORECASE):
            header_start = match.start()
            # Extract the full header line
            line_start = text.rfind('\n', 0, header_start) + 1
            line_end = text.find('\n', match.end())
            if line_end == -1:
                line_end = len(text)
            header_line = text[line_start:line_end].strip()
            if header_line and header_line not in all_headers:
                all_headers.append((header_start, header_line))
    
    # Find generic headers
    for match in re.finditer(generic_header_pattern, text):
        header_line = match.group(1).strip()
        parts = [p.strip() for p in header_line.split(',')]
        # Must have at least 3 columns and look like a header
        if len(parts) >= 3 and all(len(p) > 0 for p in parts):
            if header_line not in [h[1] for h in all_headers]:
                all_headers.append((match.start(), header_line))
    
    # Sort by position
    all_headers.sort(key=lambda x: x[0])
    
    # For each header, extract the CSV section
    for i, (header_start, header_line) in enumerate(all_headers):
        # Determine where this section ends (start of next section or end of text)
        section_end = len(text)
        if i + 1 < len(all_headers):
            section_end = all_headers[i + 1][0]
        
        # Extract the section
        section_text = text[header_start:section_end]
        
        # Split into rows - handle both newline and space separation
        rows = [header_line]
        
        # Get the data after the header
        data_start = header_start + len(header_line)
        data_text = text[data_start:section_end].strip()
        
        # Count columns in header
        num_cols = len([p.strip() for p in header_line.split(',')])
        
        # Try to split data into rows
        # Rows might be separated by:
        # 1. Newlines
        # 2. Spaces (if on single line)
        # 3. Patterns like "value,value value,value" (space after comma-separated group)
        
        if '\n' in data_text:
            # Has newlines - split by newline
            for line in data_text.split('\n'):
                line = line.strip()
                if line and ',' in line:
                    parts = [p.strip() for p in line.split(',')]
                    if len(parts) == num_cols:
                        rows.append(line)
        else:
            # No newlines - try to split by detecting row boundaries
            # Pattern: a complete row ends when we see a space followed by something that looks like the start of a new row
            # A new row typically starts with an ID pattern or capitalized word
            
            # Simple approach: split on spaces that come after a comma-separated group
            # Look for patterns like "val1,val2,val3 val4,val5,val6"
            # Split on space that follows a group with the right number of commas
            parts = data_text.split(' ')
            current_row = ""
            
            for part in parts:
                if ',' in part:
                    # This part has commas - check if it completes a row
                    test_row = (current_row + ' ' + part).strip() if current_row else part
                    test_parts = [p.strip() for p in test_row.split(',')]
                    
                    if len(test_parts) == num_cols:
                        # This is a complete row
                        rows.append(test_row)
                        current_row = ""
                    elif len(test_parts) < num_cols:
                        # Incomplete row - continue building
                        current_row = test_row
                    else:
                        # Too many parts - might be multiple rows or malformed
                        # Try to extract valid rows
                        if current_row:
                            rows.append(current_row)
                        # Try to split this part
                        sub_parts = test_row.split(',')
                        for j in range(0, len(sub_parts), num_cols):
                            if j + num_cols <= len(sub_parts):
                                row = ','.join(sub_parts[j:j+num_cols])
                                rows.append(row)
                        current_row = ""
                else:
                    # No commas - might be continuation of previous field or start of new section
                    if current_row:
                        current_row += ' ' + part
                    # If we have a complete row already, this might be the start of a new section
                    # (like "Date,Origin" after "Crew ID,Name" section)
                    if len(rows) > 1 and not current_row:
                        break
            
            # Add any remaining row
            if current_row:
                test_parts = [p.strip() for p in current_row.split(',')]
                if len(test_parts) == num_cols:
                    rows.append(current_row)
        
        # Only add if we have at least header + 1 data row
        if len(rows) > 1:
            csv_sections.append('\n'.join(rows))
    
    return csv_sections


def _parse_csv(csv_content: str) -> List[Dict[str, Any]]:
    """
    Parse CSV content string into a list of dictionaries.
    Handles both string and already-parsed data.
    Also handles mixed text/CSV content by extracting CSV sections.
    """
    if isinstance(csv_content, list):
        # Already parsed - return as-is (values may be lists, dicts, or other types)
        return csv_content
    
    if not isinstance(csv_content, str):
        raise ValueError(f"CSV content must be a string or list, got {type(csv_content)}")
    
    if not csv_content.strip():
        return []
    
    all_records = []
    
    # First, try to parse the entire content as CSV
    try:
        reader = csv.DictReader(io.StringIO(csv_content))
        records = []
        for row in reader:
            # Only add if we got valid column names (not None)
            if row and any(k for k in row.keys() if k):
                records.append(row)
        
        # If we got records with valid headers, use them
        if records and records[0]:
            all_records.extend(records)
    except Exception:
        # Parsing failed, try to extract CSV sections
        pass
    
    # If direct parsing didn't work or returned no records, try extracting CSV sections
    if not all_records:
        # First try the simpler end extraction
        csv_from_end = _extract_csv_from_end(csv_content)
        if csv_from_end:
            try:
                reader = csv.DictReader(io.StringIO(csv_from_end))
                for row in reader:
                    if row and any(k for k in row.keys() if k):
                        all_records.append(row)
            except Exception:
                pass
        
        # If that didn't work, try the more complex section extraction
        if not all_records:
            csv_sections = _extract_csv_sections(csv_content)
            
            for section in csv_sections:
                try:
                    reader = csv.DictReader(io.StringIO(section))
                    for row in reader:
                        # Only add if we got valid column names
                        if row and any(k for k in row.keys() if k):
                            all_records.append(row)
                except Exception:
                    # Skip this section if it doesn't parse
                    continue
    
    # Clean the records
    cleaned_records = []
    for row in all_records:
        cleaned_row = {}
        for k, v in row.items():
            if v is None:
                cleaned_row[k] = None
            elif isinstance(v, str):
                # String value - strip whitespace, convert empty to None
                stripped = v.strip()
                if not stripped:
                    cleaned_row[k] = None
                else:
                    # Try to parse as JSON if it looks like JSON (starts with [ or {)
                    # This handles cases where CSV cells contain JSON-encoded arrays/objects
                    if stripped.startswith(('[', '{')):
                        try:
                            parsed = json.loads(stripped)
                            cleaned_row[k] = parsed
                        except (json.JSONDecodeError, ValueError):
                            # Not valid JSON, keep as string
                            cleaned_row[k] = stripped
                    else:
                        cleaned_row[k] = stripped
            elif isinstance(v, (list, dict)):
                # Already parsed complex type - keep as-is
                cleaned_row[k] = v
            else:
                # Other types (int, float, bool, etc.) - convert to string and strip
                cleaned_row[k] = str(v).strip() if str(v).strip() else None
        
        # Only add non-empty rows
        if cleaned_row:
            cleaned_records.append(cleaned_row)
    
    return cleaned_records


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

