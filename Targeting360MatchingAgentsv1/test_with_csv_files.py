#!/usr/bin/env python
"""
Helper script to test the agent with CSV files directly.
Usage: python test_with_csv_files.py
"""

import json
from main import _execute_node, AgentState

# Read CSV files
with open("test_dataset1.csv", "r", encoding="utf-8") as f:
    dataset1_csv = f.read()

with open("test_dataset2.csv", "r", encoding="utf-8") as f:
    dataset2_csv = f.read()

# Create state
state = AgentState(
    dataset1=dataset1_csv,
    dataset2=dataset2_csv,
    key_fields=["person_name", "vessel_id"],
)

# Execute
result = _execute_node(state)

# Print results
if "error" in result:
    print("ERROR:")
    print(json.dumps({"error": result["error"]}, indent=2))
else:
    print("SUCCESS!")
    print("\n" + "="*60)
    print("STATISTICS:")
    print("="*60)
    stats = result.get("statistics", {})
    print(f"  Dataset 1 records: {stats.get('dataset1_count', 0)}")
    print(f"  Dataset 2 records: {stats.get('dataset2_count', 0)}")
    print(f"  Merged records:    {stats.get('merged_count', 0)}")
    print(f"  Duplicates removed: {stats.get('duplicates_removed', 0)}")
    
    print("\n" + "="*60)
    print("EXPLANATION:")
    print("="*60)
    print(f"  {result.get('deduplication_explanation', '')}")
    
    print("\n" + "="*60)
    print("MERGED DATASET (first 3 records):")
    print("="*60)
    merged = result.get("merged_dataset", [])
    for i, record in enumerate(merged[:3], 1):
        print(f"\n  Record {i}:")
        for key, value in record.items():
            print(f"    {key}: {value}")
    
    if len(merged) > 3:
        print(f"\n  ... and {len(merged) - 3} more records")
    
    # Save full output to file
    with open("test_output.json", "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2)
    print("\n" + "="*60)
    print(f"Full output saved to: test_output.json")
    print("="*60)




