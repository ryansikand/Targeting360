#!/usr/bin/env python
"""Debug script to see what's in the CSV content."""

dataset1 = """New column 0 Vessel Details – Silver Crest Vessel ID: USV-9210 MMSI: 338776500 Flag: Mexico Port of Origin: Veracruz Destination Port: MX Departure Date: Textiles Arrival Date: TX Cargo: Corpus Christi AIS Status: 2025-11-23 11:20 Notes: 2025-11-21 02:10 Current Status: Moored Crew Manifest Crew ID Name Role Nationality MX98765432 Luis Ortega Captain Mexican MX87654321 Sofia Cruz Deckhand Mexican US56789012 Mark Davis Technician American M12345678 Mina Park Logistics Officer South Korean Voyage History Date Origin Destination Risk Notes 2025-11-01 Veracruz MX Corpus Christi TX Low Standard textiles shipment 2025-10-18 Tampico MX Veracruz MX Low Regional supply run Download Data Close Crew ID,Name,Role,Nationality MX98765432,Luis Ortega,Captain,Mexican MX87654321,Sofia Cruz,Deckhand,Mexican US56789012,Mark Davis,Technician,American M12345678,Mina Park,Logistics Officer,South Korean Date,Origin,Destination,Risk,Notes 2025-11-01,Veracruz MX,Corpus Christi TX,Low,Standard textiles shipment 2025-10-18,Tampico MX,Veracruz MX,Low,Regional supply run"""

print("Dataset 1 length:", len(dataset1))
print("\nLast 500 characters:")
print(repr(dataset1[-500:]))
print("\n\nLooking for CSV patterns...")

# Find the CSV sections
import re

# Look for patterns like "Header1,Header2,Header3"
csv_pattern = r'([A-Za-z0-9\s]+(?:,\s*[A-Za-z0-9\s]+){2,})'
matches = re.findall(csv_pattern, dataset1)

print(f"\nFound {len(matches)} potential CSV header patterns")
for i, match in enumerate(matches[-5:], 1):  # Show last 5
    print(f"{i}. {match[:100]}...")

# Try to find where CSV actually starts
print("\n\nLooking for 'Crew ID,Name' pattern...")
crew_idx = dataset1.find("Crew ID,Name")
if crew_idx >= 0:
    print(f"Found at position {crew_idx}")
    print("CSV section starting there:")
    print(dataset1[crew_idx:crew_idx+300])




