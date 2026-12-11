# Berkeley Police Department data for 2025

Each CSV contains the source records dated January 1 through December 31, 2025, in Berkeley. The files retain the original columns, field values, and source order. IDs are text. Repeated records and empty fields are preserved.

| Output | Raw release in `../raw/` | Field used to select records |
| --- | --- | --- |
| `stops.csv` | `stops_2024_onward.csv` | `StopDate`, the reported stop date |
| `calls_for_service.csv` | `calls_for_service_current.csv.gz` | `CreateDatetime`, converted to `America/Los_Angeles` for selection |
| `collisions.csv` | `collisions.csv` | `Date`, the reported collision date |
| `use_of_force.csv` | `use_of_force.csv` | `OccurredDate`, the date of the incident; built by `notebooks/q3_01_filter_use_of_force.ipynb` |

A stop record describes one person in a stop. Several rows can share a `LEA_Record_ID`. Each calls or collision row is kept as published in its own file. A missing date leaves the year unknown, so that row is excluded. A nonempty date that cannot be parsed stops the build and identifies the source record. Original dispatch timestamps remain in the calls CSV.

## Rebuild

From the repository root, run these commands with Python 3.9 or newer. The three raw releases come from the [source manifest](../sources.csv).

    python3 scripts/bpd_data.py
    python3 scripts/prepare_bpd_2025.py
    python3 -B -m unittest discover -s tests -p 'test_bpd_2025.py'
