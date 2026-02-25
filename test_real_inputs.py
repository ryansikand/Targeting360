#!/usr/bin/env python
"""
Test script with the real inputs from UiPath.
"""

import json
from main import _execute_node, AgentState

# Dataset 1 - appears to have mixed text and CSV
dataset1 = """New column 0 Vessel Details – Silver Crest Vessel ID: USV-9210 MMSI: 338776500 Flag: Mexico Port of Origin: Veracruz Destination Port: MX Departure Date: Textiles Arrival Date: TX Cargo: Corpus Christi AIS Status: 2025-11-23 11:20 Notes: 2025-11-21 02:10 Current Status: Moored Crew Manifest Crew ID Name Role Nationality MX98765432 Luis Ortega Captain Mexican MX87654321 Sofia Cruz Deckhand Mexican US56789012 Mark Davis Technician American M12345678 Mina Park Logistics Officer South Korean Voyage History Date Origin Destination Risk Notes 2025-11-01 Veracruz MX Corpus Christi TX Low Standard textiles shipment 2025-10-18 Tampico MX Veracruz MX Low Regional supply run Download Data Close Crew ID,Name,Role,Nationality MX98765432,Luis Ortega,Captain,Mexican MX87654321,Sofia Cruz,Deckhand,Mexican US56789012,Mark Davis,Technician,American M12345678,Mina Park,Logistics Officer,South Korean Date,Origin,Destination,Risk,Notes 2025-11-01,Veracruz MX,Corpus Christi TX,Low,Standard textiles shipment 2025-10-18,Tampico MX,Veracruz MX,Low,Regional supply run"""

# Dataset 2 - CSV format
dataset2 = """DOCUMENT TYPE,DOCUMENT NO.,NAME,ROLE,NATIONALITY
Passport,MX98765432,Luis Ortega,Captain,Mexican
Passport,MX87654321,Sofia Cruz,Deckhand,Mexican
Passport,US56789012,Mark Davis,Technician,American
Passport,M12345678,Mina Park,Logistics Coordinator,South Korean
DATE,ORIGIN,DESTINATION,RISK,NOTES
11/1/2025,"Veracruz, MX","Corpus Christi, TX",Low,Standard textiles shipment
10/18/2025,"Tampico, MX","Veracruz, MX",Low,Regional supply run"""

# Create state
state = AgentState(
    dataset1=dataset1,
    dataset2=dataset2,
    key_fields=["Name", "NAME"],  # Try to match on name
)

# Execute
print("Testing with real inputs...")
print("\nDataset 1 length:", len(dataset1))
print("Dataset 2 length:", len(dataset2))
print("\n" + "="*60)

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
    print("MERGED DATASET (first 5 records):")
    print("="*60)
    merged = result.get("merged_dataset", [])
    for i, record in enumerate(merged[:5], 1):
        print(f"\n  Record {i}:")
        for key, value in record.items():
            print(f"    {key}: {value}")




