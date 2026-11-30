# Secure Task API

A security-hardened REST API for task management built with Python and FastAPI as part of my AppSec and Security Engineering roadmap.

## Planned Architecture & Security Controls
- **Backend:** Python 3.11+ & FastAPI with strict Pydantic validation
- **Database:** SQLAlchemy ORM (parameterized queries to prevent SQLi)
- **Authentication & Authorization:** Argon2/bcrypt password hashing, JWT tokens, and object-level ownership checks (IDOR/BOLA prevention)
- **Hardening:** Strict CORS, security headers, login rate limiting, and non-root Docker containerization
- **CI/CD:** Automated `pytest` suite and SAST scanning via GitHub Actions

## Status
- [x] Day 1: Repository initialized
- [ ] Week 1: FastAPI skeleton, Pydantic models, and CRUD endpoints
- [ ] Week 2: Database integration & SQLi testing
- [ ] Week 3: JWT Auth, RBAC, and Docker
- [ ] Week 4: Security headers, rate limiting, and CI SAST
