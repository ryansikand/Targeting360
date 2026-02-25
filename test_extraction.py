#!/usr/bin/env python
"""Test the CSV extraction function directly."""

from vessel_person_matching_agent import _extract_csv_from_end, _extract_csv_sections, _parse_csv

dataset1 = """New column 0 Vessel Details – Silver Crest Vessel ID: USV-9210 MMSI: 338776500 Flag: Mexico Port of Origin: Veracruz Destination Port: MX Departure Date: Textiles Arrival Date: TX Cargo: Corpus Christi AIS Status: 2025-11-23 11:20 Notes: 2025-11-21 02:10 Current Status: Moored Crew Manifest Crew ID Name Role Nationality MX98765432 Luis Ortega Captain Mexican MX87654321 Sofia Cruz Deckhand Mexican US56789012 Mark Davis Technician American M12345678 Mina Park Logistics Officer South Korean Voyage History Date Origin Destination Risk Notes 2025-11-01 Veracruz MX Corpus Christi TX Low Standard textiles shipment 2025-10-18 Tampico MX Veracruz MX Low Regional supply run Download Data Close Crew ID,Name,Role,Nationality MX98765432,Luis Ortega,Captain,Mexican MX87654321,Sofia Cruz,Deckhand,Mexican US56789012,Mark Davis,Technician,American M12345678,Mina Park,Logistics Officer,South Korean Date,Origin,Destination,Risk,Notes 2025-11-01,Veracruz MX,Corpus Christi TX,Low,Standard textiles shipment 2025-10-18,Tampico MX,Veracruz MX,Low,Regional supply run"""

print("Testing _extract_csv_from_end:")
result1 = _extract_csv_from_end(dataset1)
print(f"Result length: {len(result1)}")
print(f"Result (first 500 chars):\n{result1[:500]}\n")

print("\nTesting _extract_csv_sections:")
result2 = _extract_csv_sections(dataset1)
print(f"Found {len(result2)} sections")
for i, section in enumerate(result2, 1):
    print(f"\nSection {i} (first 300 chars):\n{section[:300]}")

print("\n\nTesting _parse_csv:")
result3 = _parse_csv(dataset1)
print(f"Parsed {len(result3)} records")
if result3:
    print(f"First record: {result3[0]}")




