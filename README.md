# Secure Task API

A security-hardened REST API for task management built with Python and FastAPI as part of my AppSec and Security Engineering roadmap.

## Tech Stack & Planned Security Controls
- **Backend:** Python 3.11+ & FastAPI with strict Pydantic validation (`BaseModel`, `Field`, `response_model`)
- **Database:** SQLAlchemy ORM (parameterized queries to prevent SQLi)
- **Authentication & Authorization:** Argon2/bcrypt password hashing, JWT tokens, and object-level ownership checks (IDOR/BOLA prevention)
- **Hardening:** Strict CORS, security headers, login rate limiting, and non-root Docker containerization
- **CI/CD:** Automated `pytest` suite and SAST scanning via GitHub Actions

## Local Setup
```bash
# 1. Clone the repository
git clone git@github.com:chaithaya632/secure-task-api.git
cd secure-task-api

# 2. Create and activate a virtual environment
python3 -m venv .venv
source .venv/bin/activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Run the development server
fastapi dev main.py
```
Interactive Swagger UI docs are available at `http://127.0.0.1:8000/docs`.

## Current Endpoints
- `GET /` — Health check endpoint
- `POST /tasks` — Create a new task (`201 Created`, validated via `TaskCreate`)
- `GET /tasks` — List tasks with typed query parameters (`skip`, `limit`, `completed`)
- `GET /tasks/{task_id}` — Retrieve a single task with automatic integer path validation (`422` on invalid types)
- `PUT` / `PATCH /tasks/{task_id}` — Update an existing task using `TaskUpdate` and `.model_dump(exclude_unset=True)`
- `DELETE /tasks/{task_id}` — Delete a task by ID

## Roadmap & Progress
- [x] **Day 1:** Repository initialized
- [x] **Day 2:** Configured `.venv`, `.gitignore`, and Git feature-branch workflow
- [x] **Day 3:** Built initial FastAPI skeleton (`main.py`), path/query parameter validation, and `requirements.txt`
- [x] **Day 4:** Added strict Pydantic request/response schemas (`TaskCreate`, `TaskUpdate`, `TaskResponse`)
- [x] **Day 5:** Implemented full in-memory CRUD endpoints (`GET`, `POST`, `PUT`/`PATCH`, `DELETE`) and tested via `curl` & Burp Suite
- [ ] **Week 1 (Days 6–7):** Custom `HTTPException` error handling and modular folder refactor (`routers/`, `schemas/`)
- [ ] **Week 2:** SQLite/SQLAlchemy integration, SQLi lab testing, and `pytest` suite
- [ ] **Week 3:** JWT authentication, RBAC/IDOR protection, and Dockerization
- [ ] **Week 4:** Security headers, rate limiting, and GitHub Actions SAST CI
