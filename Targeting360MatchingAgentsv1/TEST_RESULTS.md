# Test Results - Vessel/Person Matching Agent

## Test Data

### Dataset 1 (`test_dataset1.csv`)
- 7 records including:
  - 4 unique person/vessel combinations
  - 1 duplicate (John Smith, V001 appears twice)
  - 3 unique records (Charlie Brown, Frank Miller, and the duplicate John Smith)

### Dataset 2 (`test_dataset2.csv`)
- 6 records including:
  - 4 records that match Dataset 1 (John Smith, Jane Doe, Bob Johnson, Alice Williams)
  - 2 unique records (David Lee, Emma Davis)
  - Additional fields: `crew_size`, `last_maintenance`

## Test Results

### Statistics
- **Dataset 1 records**: 7
- **Dataset 2 records**: 6
- **Merged records**: 8 unique records
- **Duplicates removed**: 5

### Deduplication Logic
The agent identified duplicates based on the composite key: `person_name` + `vessel_id`

**Matching records merged:**
1. John Smith + V001 (appeared in both datasets + duplicate in dataset1)
2. Jane Doe + V002 (appeared in both datasets)
3. Bob Johnson + V003 (appeared in both datasets)
4. Alice Williams + V004 (appeared in both datasets)

**Unique records preserved:**
1. Charlie Brown + V005 (only in dataset1)
2. Frank Miller + V006 (only in dataset1)
3. David Lee + V007 (only in dataset2)
4. Emma Davis + V008 (only in dataset2)

### Data Merging
When duplicates were found, the agent merged records preserving all unique fields:
- Fields from dataset1 were kept as primary
- Missing fields from dataset2 were added (e.g., `crew_size`, `last_maintenance`)

## Test Commands

### Test 1: Using JSON input with CSV strings
```bash
uv run python main.py --input-file test_input.json
```

### Test 2: Using CSV files directly
```bash
uv run python test_with_csv_files.py
```

Both tests produce identical results, confirming the agent works correctly with both input formats.

## Output Files

- `test_output.json`: Complete merged dataset with statistics and explanation




