# FPL MVP Segments 1-6

This repository is the local full-stack foundation for an FPL lineup optimizer MVP. Segment 1 focuses on scaffolding, FPL ingestion, SQLite storage, and an initial team sync flow for a user-entered FPL team ID.
Segment 2 adds persisted user preferences and constraints, enriched team-state responses, and an optimizer-ready payload without implementing optimization yet.
Segment 3 adds DB-only feature engineering, deterministic player projections, projection persistence, projection APIs, and frontend projected-squad views for the next 1, 3, and 5 gameweeks.
Segment 4 adds deterministic transfer-plan optimization, best XI / captain / bench selection, chip-aware scenario comparison, optimizer persistence tables, and optimizer APIs.
Segment 5 upgrades the frontend into a polished fantasy dashboard with pitch views, recommendation cards, alternative plans, and a richer preferences experience.
Segment 6 adds a backend-only OpenAI assistant that parses natural-language constraints, triggers existing recalculation flows, explains optimizer output, and supports temporary what-if analysis.

## What was built

- `frontend/`: Next.js + TypeScript dashboard UI with team sync, pitch views, optimizer recommendations, preferences controls, and an in-app assistant panel.
- `backend/`: FastAPI + SQLAlchemy + SQLite backend with ingestion, preferences/constraints, projection engine, deterministic optimizer APIs, and a backend-only OpenAI assistant layer.
- `backend/data/fpl_mvp.db`: SQLite database file created automatically on first backend startup.

## Folder structure

```text
.
├── backend
│   ├── .env.example
│   ├── app
│   │   ├── api
│   │   ├── config.py
│   │   ├── database.py
│   │   ├── main.py
│   │   ├── models
│   │   ├── schemas
│   │   ├── services
│   │   └── utils
│   ├── data
│   └── requirements.txt
├── frontend
│   ├── app
│   ├── lib
│   ├── .env.example
│   ├── package.json
│   └── tsconfig.json
└── README.md
```

## Backend setup

Recommended Python version:

- Best path: Python `3.12` or `3.13`
- Also supported by the pinned dependencies in this repo: Python `3.14`
- Do not use macOS system Python `3.9`

1. Create and activate a virtual environment:

```bash
cd /Users/yijhenli/Documents/Codex/2026-04-16-you-are-building-segment-1-of/backend
python3 -m venv .venv
source .venv/bin/activate
```

2. Install backend dependencies:

```bash
pip install -r requirements.txt
```

3. Create the backend environment file:

```bash
cp .env.example .env
```

Assistant setup:

- set `OPENAI_API_KEY` in `backend/.env`
- optionally change `OPENAI_MODEL` from the default `gpt-5.4`

4. Run the backend:

```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

If `uvicorn` is not found after install, run:

```bash
python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

## Frontend setup

1. Install frontend dependencies:

```bash
cd /Users/yijhenli/Documents/Codex/2026-04-16-you-are-building-segment-1-of/frontend
npm install
```

2. Create the frontend environment file:

```bash
cp .env.example .env.local
```

3. Run the frontend:

```bash
npm run dev
```

Open `http://localhost:3000`.

## Sync endpoints

The UI `Sync Team` action runs the full sequence automatically, but the backend also exposes standalone sync endpoints.

### Health

```bash
curl http://localhost:8000/health
```

### Bootstrap sync

```bash
curl -X POST http://localhost:8000/api/sync/bootstrap
```

### Fixtures sync

```bash
curl -X POST http://localhost:8000/api/sync/fixtures
```

### Player summaries sync

```bash
curl -X POST http://localhost:8000/api/sync/player-summaries
```

### Team sync

```bash
curl -X POST http://localhost:8000/api/sync/team/7894001
```

### Current team

```bash
curl http://localhost:8000/api/team/7894001/current
```

### Enriched team state

```bash
curl http://localhost:8000/api/team/7894001/state
```

### Optimizer-ready payload

```bash
curl http://localhost:8000/api/team/7894001/optimizer-input
```

### Run projections

```bash
curl -X POST http://localhost:8000/api/projections/run
```

### Latest projection run

```bash
curl http://localhost:8000/api/projections/latest
```

### Player projection detail

```bash
curl http://localhost:8000/api/projections/player/449
```

### Projected squad for a synced entry

```bash
curl http://localhost:8000/api/team/7894001/projected-squad
```

### Run optimizer for an entry

```bash
curl -X POST http://localhost:8000/api/optimizer/run/7894001
```

### Latest optimizer run

```bash
curl http://localhost:8000/api/optimizer/latest/7894001
```

### Optimizer plan detail

```bash
curl http://localhost:8000/api/optimizer/plan/1
```

### Get saved preferences

```bash
curl http://localhost:8000/api/preferences/7894001
```

### Replace base preferences

```bash
curl -X PUT http://localhost:8000/api/preferences/7894001 \
  -H "Content-Type: application/json" \
  -d '{"max_hit":4,"planning_horizon_gws":3,"allow_chip_usage":true,"allow_hits":true,"notes":"Prefer a low-risk move"}'
```

### Exclude a player

```bash
curl -X POST http://localhost:8000/api/preferences/7894001/exclude-player \
  -H "Content-Type: application/json" \
  -d '{"player_id":449}'
```

### Remove a player exclusion

```bash
curl -X DELETE http://localhost:8000/api/preferences/7894001/exclude-player/449
```

### Lock a player

```bash
curl -X POST http://localhost:8000/api/preferences/7894001/lock-player \
  -H "Content-Type: application/json" \
  -d '{"player_id":430}'
```

### Remove a player lock

```bash
curl -X DELETE http://localhost:8000/api/preferences/7894001/lock-player/430
```

### Prefer a team

```bash
curl -X POST http://localhost:8000/api/preferences/7894001/prefer-team \
  -H "Content-Type: application/json" \
  -d '{"team_id":13}'
```

### Ban a team

```bash
curl -X POST http://localhost:8000/api/preferences/7894001/ban-team \
  -H "Content-Type: application/json" \
  -d '{"team_id":14}'
```

### Assistant context

```bash
curl http://localhost:8000/api/assistant/context/7894001
```

### Assistant parse

```bash
curl -X POST http://localhost:8000/api/assistant/parse/7894001 \
  -H "Content-Type: application/json" \
  -d '{"message":"Don'\''t include Haaland"}'
```

### Assistant chat

```bash
curl -X POST http://localhost:8000/api/assistant/chat/7894001 \
  -H "Content-Type: application/json" \
  -d '{"message":"Why is this the best move?","selected_plan_id":1}'
```

## Local test flow

1. Start the backend.
2. Start the frontend.
3. Optionally call the standalone sync routes with `curl`.
4. In the UI, leave the default team ID `7894001`.
5. Sync the team, run projections, and run the optimizer.
6. Use the assistant panel for prompts like `Don't include Haaland`, `No chips this week`, `Why is this the best move?`, or `Give me a safer option`.
5. Click `Sync Team`.
6. Wait for the sync to finish.
7. Edit planning preferences and player constraints in the browser.
8. Click `Run Projections`.
9. Click `Optimize This Week`.
10. Confirm optimizer recommendations render transfers, chip use, projected gain, captain/vice, XI, and bench.

## SQLite inspection

The database file lives at:

```text
/Users/yijhenli/Documents/Codex/2026-04-16-you-are-building-segment-1-of/backend/data/fpl_mvp.db
```

Inspect it with:

```bash
sqlite3 /Users/yijhenli/Documents/Codex/2026-04-16-you-are-building-segment-1-of/backend/data/fpl_mvp.db
```

Example tables query:

```sql
.tables
SELECT COUNT(*) FROM players;
SELECT COUNT(*) FROM user_picks;
SELECT COUNT(*) FROM projection_runs;
SELECT COUNT(*) FROM player_feature_snapshots;
SELECT COUNT(*) FROM player_projections;
SELECT COUNT(*) FROM optimizer_runs;
SELECT COUNT(*) FROM optimizer_plan_results;
SELECT COUNT(*) FROM optimizer_plan_transfers;
SELECT COUNT(*) FROM optimizer_plan_lineups;
```

## Assumptions

- This is a local-only, single-user MVP with no auth, Docker, migrations, or deployment automation.
- Raw payload storage preserves the full FPL API responses, while normalized tables keep commonly used analytics and lineup fields easy to query.
- `free_transfers` is returned as `null` when FPL does not expose it through the supported public endpoints for this segment.
- The team sync endpoint performs a full refresh path so a clean local setup can be tested directly from the UI.
- Preference conflicts are rejected instead of auto-resolved: a player cannot be both locked and excluded, and a team cannot be both preferred and banned.
- Projection runs are historical snapshots and do not overwrite older runs.
- The Segment 3 projection model is intentionally deterministic and explainable rather than predictive or optimized.
- Optimizer fallback assumption: when free transfers are unavailable from public payloads, the optimizer assumes `1` free transfer.
- Chip availability is derived using the 2025/26 half-season reset rule, so `remaining_chips` reflects the current half of the season rather than all-time chip history.
- Current optimizer scope evaluates hold, best 1-transfer, best 2-transfer, `Free Hit`, and `Wildcard` plans, plus lineup-level chip scenarios `none`, `triple_captain`, and `bench_boost`.
- `Free Hit` is scored as a temporary current-GW squad with the baseline squad resuming afterward; `Wildcard` is scored as a permanent rebuild over the saved planning horizon.

## Python troubleshooting

If backend installation fails on macOS:

1. Check the Python version used by the virtualenv:

```bash
python -V
```

2. If it shows `3.9`, create the venv with a newer interpreter.

3. If it shows `3.14`, this repository now pins newer FastAPI/Pydantic/Uvicorn versions that support Python 3.14, so recreate the venv and reinstall:

```bash
cd /Users/yijhenli/Documents/Codex/2026-04-16-you-are-building-segment-1-of/backend
rm -rf .venv
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
cp .env.example .env
python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

4. If you want the most stable route, install Python `3.12` or `3.13` from [python.org](https://www.python.org/downloads/macos/) and create the venv with `python3.12` or `python3.13`.
