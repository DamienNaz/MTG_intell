# MTG Market Intelligence

Starter structure for collecting, filtering, and processing Magic: The Gathering market data.

## Run the database smoke test

From the project root:

```powershell
python backend/test_connection.py
```

## Project layout

- `backend/`: database and ETL code
- `data/raw/`: source data snapshots
- `data/processed/`: normalized datasets
- `frontend/`: application interface
