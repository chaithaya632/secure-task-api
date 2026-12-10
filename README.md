# Secure Task API

A security-hardened REST API for task management built with Python and FastAPI as part of my AppSec and Security Engineering roadmap.

## Tech Stack & Planned Security Controls
- **Backend:** Python 3.11+ & FastAPI with modular `APIRouter` structure and strict Pydantic validation (`BaseModel`, `Field`, `response_model`)
- **Configuration:** Environment-based settings via `pydantic-settings` (`.env` excluded from Git, `.env.example` template provided)
- **Database:** SQLite + SQLAlchemy ORM (parameterized queries, `.ilike()` search filtering, and allowlisted `ORDER BY` sorting to prevent SQLi)
- **Resource Protection:** Bounded pagination (`skip >= 0`, `1 <= limit <= 100`) to prevent pagination DoS
- **Testing:** Automated `pytest` + `TestClient` suite with an isolated test database (`dependency_overrides`) and SQLi regression checks
- **Error Handling:** Custom `HTTPException` (`404`) and global `500` exception handler with server-side logging to prevent stack-trace leaks
- **Authentication & Authorization:** Argon2/bcrypt password hashing, JWT tokens, and object-level ownership checks (IDOR/BOLA prevention)
- **Hardening:** Strict CORS, security headers, login rate limiting, and non-root Docker containerization
- **CI/CD:** Automated `pytest` suite and SAST scanning via GitHub Actions

## Project Structure
```text
secure-task-api/
├── app/
│   ├── __init__.py
│   ├── main.py          # App entry point, global error handler, router registration
│   ├── config.py        # pydantic-settings environment configuration
│   ├── database.py      # SQLite engine, SessionLocal, and get_db() dependency
│   ├── models/
│   │   ├── __init__.py
│   │   └── task.py      # SQLAlchemy Task ORM model
│   ├── routers/
│   │   ├── __init__.py
│   │   └── tasks.py     # Persistent SQLAlchemy CRUD, search & allowlisted sort endpoints
│   └── schemas/
│       ├── __init__.py
│       └── task.py      # Pydantic request/response models
├── tests/
│   └── test_tasks.py    # Automated CRUD, search, sorting, pagination & SQLi regression tests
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
- `POST /tasks` — Create a new task in SQLite (`201 Created`, validated via `TaskCreate`)
- `GET /tasks` — List, search, and sort tasks with bounded pagination (`skip`, `limit`), `completed`, parameterized `search`, and allowlisted `sort_by`/`order`
- `GET /tasks/{task_id}` — Retrieve a single task from SQLite (`422` on invalid types, `404` when not found)
- `PUT` / `PATCH /tasks/{task_id}` — Update an existing task in SQLite using `TaskUpdate` and `.model_dump(exclude_unset=True)`
- `DELETE /tasks/{task_id}` — Delete a task from SQLite by ID (`404` when not found)
- **SQLi Resistance:** All database operations and `.ilike()` searches use parameterized SQLAlchemy ORM queries and explicit column allowlists for dynamic sorting, verified via Burp Repeater and automated `pytest` tests
- **Global Exception Handler:** Logs unhandled exceptions server-side and returns a generic `500` JSON response to prevent Information Disclosure

## Roadmap & Progress
- [x] **Week 1 (Days 1–7):** Repo & `.venv` setup, Pydantic schemas, in-memory CRUD, custom `HTTPException` & global `500` handler, and modular `app/` refactor (`routers/`, `schemas/`)
- [x] **Day 8:** Integrated SQLite + SQLAlchemy (`database.py`, `models/task.py`) and migrated `POST`/`GET` routes
- [x] **Day 9:** Completed full SQLAlchemy CRUD migration (`GET/{id}`, `PUT`/`PATCH`, `DELETE`) and verified SQLi defenses in Burp Repeater
- [x] **Day 10:** Added automated `pytest` + `TestClient` suite (`tests/test_tasks.py`) with isolated test DB and SQLi regression tests
- [x] **Day 11:** Externalized config with `pydantic-settings` (`app/config.py`, `.env.example`) and added parameterized `GET /tasks?search=...` with `pytest` SQLi coverage
- [x] **Day 12:** Added allowlisted `ORDER BY` sorting (`sort_by`, `order`), bounded pagination (`Query`), and `pytest` coverage
- [ ] **Week 2 (Days 13–14):** Time-based Blind SQLi/XSS lab testing and database security wrap-up
- [ ] **Week 3 (Days 15–21):** JWT authentication, RBAC/IDOR protection, and Dockerization
- [ ] **Week 4 (Days 22–28):** Security headers, rate limiting, and GitHub Actions SAST CI
