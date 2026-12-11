# Secure Task API

A security-hardened REST API for task management built with Python and FastAPI as part of my AppSec and Security Engineering roadmap.

## Tech Stack & Planned Security Controls
- **Backend:** Python 3.11+ & FastAPI with modular `APIRouter` structure and strict Pydantic validation (`BaseModel`, `Field`, `response_model`)
- **Configuration:** Environment-based settings via `pydantic-settings` (`.env` excluded from Git, `.env.example` template provided)
- **Database:** SQLite + SQLAlchemy ORM with strict column constraints, server-managed UTC audit timestamps (`created_at`, `updated_at`), parameterized queries, `.ilike()` search filtering, and allowlisted `ORDER BY` sorting
- **Observability & Detection:** HTTP request-latency logging middleware (`time.perf_counter()`) tracking method, path, client IP, status code, and duration (ms) to surface slow-query probing
- **Resource Protection:** Bounded pagination (`skip >= 0`, `1 <= limit <= 100`) to prevent pagination DoS
- **Testing:** Automated `pytest` + `TestClient` suite with an isolated test database (`dependency_overrides`) and SQLi/validation regression checks
- **Error Handling:** Custom `HTTPException` (`404`) and global `500` exception handler with server-side logging to prevent stack-trace leaks
- **Authentication & Authorization:** Argon2/bcrypt password hashing, JWT tokens, and object-level ownership checks (IDOR/BOLA prevention)
- **Hardening:** Strict CORS, security headers, login rate limiting, and non-root Docker containerization
- **CI/CD:** Automated `pytest` suite and SAST scanning via GitHub Actions

## Project Structure
```text
secure-task-api/
├── app/
│   ├── __init__.py
│   ├── main.py          # App entry point, latency middleware, global error handler, router registration
│   ├── config.py        # pydantic-settings environment configuration
│   ├── database.py      # SQLite engine, SessionLocal, and get_db() dependency
│   ├── models/
│   │   ├── __init__.py
│   │   └── task.py      # SQLAlchemy Task ORM model with constraints & UTC timestamps
│   ├── routers/
│   │   ├── __init__.py
│   │   └── tasks.py     # Persistent SQLAlchemy CRUD, search & allowlisted sort endpoints
│   └── schemas/
│       ├── __init__.py
│       └── task.py      # Pydantic request/response models (including audit timestamps)
├── tests/
│   └── test_tasks.py    # Automated CRUD, search, sorting, pagination, middleware & SQLi tests
├── .env.example
├── requirements.txt
└── README.md
```

## Local Setup & Testing
```bash
# 1. Clone the repository
git clone git@github.com:chaithaya632/secure-task-api.git
cd secure-task-api

# 2. Create and activate a virtual environment
python3 -m venv .venv
source .venv/bin/activate

# 3. Install dependencies and configure environment
pip install -r requirements.txt
cp .env.example .env

# 4. Run the development server
fastapi dev app/main.py

# 5. Run the automated test suite
pytest -v
```
Interactive Swagger UI docs are available at `http://127.0.0.1:8000/docs`.

## Current Endpoints & Security Features
- `GET /` — Health check endpoint
- `POST /tasks` — Create a new task in SQLite (`201 Created`, validated via `TaskCreate`, auto-populates UTC `created_at`/`updated_at`)
- `GET /tasks` — List, search, and sort tasks with bounded pagination (`skip`, `limit`), `completed`, parameterized `search`, and allowlisted `sort_by`/`order`
- `GET /tasks/{task_id}` — Retrieve a single task from SQLite (`422` on invalid types, `404` when not found)
- `PUT` / `PATCH /tasks/{task_id}` — Update an existing task in SQLite using `TaskUpdate` and `.model_dump(exclude_unset=True)`
- `DELETE /tasks/{task_id}` — Delete a task from SQLite by ID (`404` when not found)
- **SQLi Resistance:** All database operations use parameterized SQLAlchemy ORM queries and explicit column allowlists for dynamic sorting, verified via Burp Repeater and automated `pytest` tests
- **Latency Logging & Error Sanitization:** Request-latency middleware logs response times for anomaly detection, while the global exception handler logs full tracebacks server-side and returns a generic `500` JSON response

## Roadmap & Progress
- [x] **Week 1 (Days 1–7):** Repo & `.venv` setup, Pydantic schemas, in-memory CRUD, custom `HTTPException` & global `500` handler, and modular `app/` refactor (`routers/`, `schemas/`)
- [x] **Day 8:** Integrated SQLite + SQLAlchemy (`database.py`, `models/task.py`) and migrated `POST`/`GET` routes
- [x] **Day 9:** Completed full SQLAlchemy CRUD migration (`GET/{id}`, `PUT`/`PATCH`, `DELETE`) and verified SQLi defenses in Burp Repeater
- [x] **Day 10:** Added automated `pytest` + `TestClient` suite (`tests/test_tasks.py`) with isolated test DB and SQLi regression tests
- [x] **Day 11:** Externalized config with `pydantic-settings` (`app/config.py`, `.env.example`) and added parameterized `GET /tasks?search=...` with `pytest` SQLi coverage
- [x] **Day 12:** Added allowlisted `ORDER BY` sorting (`sort_by`, `order`), bounded pagination (`Query`), and `pytest` coverage
- [x] **Day 13:** Added HTTP request-latency logging middleware, strict DB column constraints, and server-managed UTC audit timestamps (`created_at`/`updated_at`)
- [ ] **Day 14:** Week 2 wrap-up (XSS fundamentals & database security review)
- [ ] **Week 3 (Days 15–21):** JWT authentication, RBAC/IDOR protection, and Dockerization
- [ ] **Week 4 (Days 22–28):** Security headers, rate limiting, and GitHub Actions SAST CI
