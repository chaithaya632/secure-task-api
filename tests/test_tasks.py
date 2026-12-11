"""Automated API, validation, error-handling, and SQLi regression tests for Secure Task API."""

from collections.abc import Generator
from datetime import datetime
import logging
from pathlib import Path
import time

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from app.config import Settings
from app.database import Base, get_db
from app.main import app
from app.models.task import Task


@pytest.fixture
def client(tmp_path: Path) -> Generator[TestClient, None, None]:
    """Provide a TestClient backed by an isolated per-test SQLite database."""
    db_path = tmp_path / "test_tasks.db"
    test_engine = create_engine(
        f"sqlite:///{db_path.as_posix()}",
        connect_args={"check_same_thread": False},
    )
    TestingSessionLocal = sessionmaker(
        autocommit=False,
        autoflush=False,
        bind=test_engine,
    )
    Base.metadata.create_all(bind=test_engine)

    def override_get_db() -> Generator[Session, None, None]:
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()
        test_engine.dispose()


def _assert_task_fields(
    data: dict[str, object],
    *,
    expected_id: int | None = None,
    title: str,
    description: str | None,
    completed: bool,
) -> tuple[datetime, datetime]:
    """Assert expected task fields and valid ISO audit timestamps."""
    assert set(data.keys()) == {
        "id",
        "title",
        "description",
        "completed",
        "created_at",
        "updated_at",
    }
    assert isinstance(data["id"], int)
    if expected_id is not None:
        assert data["id"] == expected_id
    assert data["title"] == title
    assert data["description"] == description
    assert data["completed"] is completed
    assert isinstance(data["created_at"], str)
    assert isinstance(data["updated_at"], str)
    return (
        datetime.fromisoformat(data["created_at"]),
        datetime.fromisoformat(data["updated_at"]),
    )


def _create_task(
    client: TestClient,
    title: str,
    description: str | None = None,
    completed: bool = False,
) -> dict:
    """Create a task via POST /tasks and assert HTTP 201."""
    payload: dict[str, object] = {"title": title, "completed": completed}
    if description is not None:
        payload["description"] = description
    response = client.post("/tasks", json=payload)
    assert response.status_code == 201
    return response.json()


def test_health_check(client: TestClient) -> None:
    """Verify the health check endpoint returns HTTP 200 with ok status."""
    response = client.get("/")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_create_task(client: TestClient) -> None:
    """Verify creating tasks with explicit and default fields."""
    minimal_response = client.post("/tasks", json={"title": "Write tests"})
    assert minimal_response.status_code == 201
    minimal = minimal_response.json()
    _assert_task_fields(
        minimal,
        title="Write tests",
        description=None,
        completed=False,
    )

    explicit = _create_task(
        client,
        title="Audit endpoints",
        description="Verify Pydantic bounds",
        completed=True,
    )
    _assert_task_fields(
        explicit,
        title="Audit endpoints",
        description="Verify Pydantic bounds",
        completed=True,
    )
    assert explicit["id"] != minimal["id"]


@pytest.mark.parametrize(
    "payload",
    [
        {"title": ""},
        {"title": "a" * 101},
        {"description": "Missing required title"},
    ],
    ids=["empty_title", "title_too_long", "missing_title"],
)
def test_create_task_validation(client: TestClient, payload: dict[str, object]) -> None:
    """Verify invalid task creation payloads fail with HTTP 422."""
    response = client.post("/tasks", json=payload)
    assert response.status_code == 422


def test_list_tasks_filtering_and_pagination(client: TestClient) -> None:
    """Verify listing tasks supports completion filtering, pagination, and bounds validation."""
    t1 = _create_task(client, "Task 1", completed=False)
    t2 = _create_task(client, "Task 2", completed=True)
    t3 = _create_task(client, "Task 3", completed=False)
    t4 = _create_task(client, "Task 4", completed=True)

    all_tasks = client.get("/tasks")
    assert all_tasks.status_code == 200
    assert [task["id"] for task in all_tasks.json()] == [t1["id"], t2["id"], t3["id"], t4["id"]]

    completed_tasks = client.get("/tasks", params={"completed": "true"})
    assert completed_tasks.status_code == 200
    assert [task["id"] for task in completed_tasks.json()] == [t2["id"], t4["id"]]

    pending_tasks = client.get("/tasks", params={"completed": "false"})
    assert pending_tasks.status_code == 200
    assert [task["id"] for task in pending_tasks.json()] == [t1["id"], t3["id"]]

    paged = client.get("/tasks", params={"skip": 1, "limit": 2})
    assert paged.status_code == 200
    assert [task["id"] for task in paged.json()] == [t2["id"], t3["id"]]

    assert client.get("/tasks", params={"skip": -1}).status_code == 422
    assert client.get("/tasks", params={"limit": 101}).status_code == 422


def test_get_task_and_not_found(client: TestClient) -> None:
    """Verify retrieving a task by ID and handling missing or non-integer IDs."""
    created = _create_task(client, "Inspect logs", description="Check 500 handler")

    found = client.get(f"/tasks/{created['id']}")
    assert found.status_code == 200
    assert found.json() == created

    missing = client.get("/tasks/9999")
    assert missing.status_code == 404
    assert missing.json() == {"detail": "Task not found"}

    invalid_path = client.get("/tasks/not-an-int")
    assert invalid_path.status_code == 422


def test_update_task_put_and_patch(client: TestClient) -> None:
    """Verify PUT and PATCH partial updates, null validation, and 404 handling."""
    created = _create_task(
        client,
        title="Initial title",
        description="Keep or clear me",
        completed=False,
    )
    task_id = created["id"]

    put_resp = client.put(
        f"/tasks/{task_id}",
        json={"title": "Updated via PUT", "completed": True},
    )
    assert put_resp.status_code == 200
    _assert_task_fields(
        put_resp.json(),
        expected_id=task_id,
        title="Updated via PUT",
        description="Keep or clear me",
        completed=True,
    )

    patch_clear_desc = client.patch(
        f"/tasks/{task_id}",
        json={"description": None},
    )
    assert patch_clear_desc.status_code == 200
    _assert_task_fields(
        patch_clear_desc.json(),
        expected_id=task_id,
        title="Updated via PUT",
        description=None,
        completed=True,
    )

    patch_title = client.patch(
        f"/tasks/{task_id}",
        json={"title": "Updated via PATCH"},
    )
    assert patch_title.status_code == 200
    _assert_task_fields(
        patch_title.json(),
        expected_id=task_id,
        title="Updated via PATCH",
        description=None,
        completed=True,
    )

    for method in ("put", "patch"):
        for bad_payload in ({"title": None}, {"completed": None}):
            bad_resp = getattr(client, method)(f"/tasks/{task_id}", json=bad_payload)
            assert bad_resp.status_code == 422
            assert bad_resp.json() == {"detail": "Fields 'title' and 'completed' cannot be null"}

    assert client.put("/tasks/9999", json={"title": "Missing"}).status_code == 404
    assert client.patch("/tasks/9999", json={"completed": True}).status_code == 404


def test_delete_task(client: TestClient) -> None:
    """Verify deleting a task returns 204 and subsequent reads/deletes return 404."""
    created = _create_task(client, "Ephemeral task")
    task_id = created["id"]

    delete_resp = client.delete(f"/tasks/{task_id}")
    assert delete_resp.status_code == 204
    assert delete_resp.content == b""

    assert client.get(f"/tasks/{task_id}").status_code == 404
    assert client.delete(f"/tasks/{task_id}").status_code == 404


def test_sqli_payloads_safely_rejected_or_stored_literally(client: TestClient) -> None:
    """Verify SQL injection payloads fail path typing or persist safely as literal strings."""
    assert client.get("/tasks/1' OR 1=1--").status_code == 422

    baseline = _create_task(client, "Baseline safe task")
    union_payload = "' UNION SELECT NULL--"
    union_created = _create_task(client, union_payload)
    assert union_created["title"] == union_payload

    union_fetched = client.get(f"/tasks/{union_created['id']}")
    assert union_fetched.status_code == 200
    assert union_fetched.json()["title"] == union_payload

    sqli_titles = [
        "' OR 1=1--",
        "administrator'--",
        "'; DROP TABLE tasks;--",
    ]
    created_ids = [baseline["id"], union_created["id"]]
    for payload in sqli_titles:
        created = _create_task(client, payload)
        assert created["title"] == payload
        created_ids.append(created["id"])

    all_tasks_resp = client.get("/tasks", params={"limit": 100})
    assert all_tasks_resp.status_code == 200
    all_tasks = all_tasks_resp.json()
    assert [task["id"] for task in all_tasks] == created_ids
    assert [task["title"] for task in all_tasks] == [
        "Baseline safe task",
        union_payload,
        *sqli_titles,
    ]


def test_unhandled_exception_returns_generic_500(caplog: pytest.LogCaptureFixture) -> None:
    """Verify unhandled exceptions return a generic 500 JSON payload without leaking details."""

    def failing_get_db() -> Session:
        raise RuntimeError("sensitive internal database secret")

    app.dependency_overrides[get_db] = failing_get_db
    try:
        with caplog.at_level(logging.INFO, logger="app.main"):
            with TestClient(app, raise_server_exceptions=False) as error_client:
                response = error_client.get("/tasks")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 500
    assert response.json() == {"detail": "Internal server error"}
    assert "sensitive internal database secret" not in response.text
    latency_logs = [
        record.getMessage()
        for record in caplog.records
        if record.name == "app.main" and "completed" in record.getMessage()
    ]
    assert len(latency_logs) == 1
    assert "GET /tasks from testclient completed 500 in " in latency_logs[0]
    assert latency_logs[0].endswith("ms")


def test_settings_default_and_env_override(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    """Verify Settings defaults to local SQLite and loads .env and env overrides."""
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.chdir(tmp_path)

    assert Settings().DATABASE_URL == "sqlite:///./tasks.db"

    env_file = tmp_path / ".env"
    env_file.write_text("DATABASE_URL=sqlite:///./from_dotenv.db\n", encoding="utf-8")
    assert Settings().DATABASE_URL == "sqlite:///./from_dotenv.db"

    monkeypatch.setenv("DATABASE_URL", "sqlite:///./from_env.db")
    assert Settings().DATABASE_URL == "sqlite:///./from_env.db"


def test_list_tasks_search_filtering(client: TestClient) -> None:
    """Verify search matches title/description case-insensitively with literal wildcards."""
    t1 = _create_task(
        client,
        title="Audit JWT tokens",
        description="Check HS256 expiry",
        completed=False,
    )
    t2 = _create_task(
        client,
        title="Rotate API keys",
        description="Update vault secrets",
        completed=True,
    )
    t3 = _create_task(
        client,
        title="Fix 100% coverage",
        description=r"Verify auth_check\flow",
        completed=False,
    )
    t4 = _create_task(
        client,
        title="Audit RBAC rules",
        description=None,
        completed=True,
    )

    title_match = client.get("/tasks", params={"search": "JWT"})
    assert title_match.status_code == 200
    assert [task["id"] for task in title_match.json()] == [t1["id"]]

    desc_match = client.get("/tasks", params={"search": "vault"})
    assert desc_match.status_code == 200
    assert [task["id"] for task in desc_match.json()] == [t2["id"]]

    case_insensitive = client.get("/tasks", params={"search": "hs256"})
    assert case_insensitive.status_code == 200
    assert [task["id"] for task in case_insensitive.json()] == [t1["id"]]

    combined = client.get("/tasks", params={"search": "audit", "completed": "true"})
    assert combined.status_code == 200
    assert [task["id"] for task in combined.json()] == [t4["id"]]

    empty_match = client.get("/tasks", params={"search": "nonexistent"})
    assert empty_match.status_code == 200
    assert empty_match.json() == []

    for literal_wildcard in ("%", "_", "\\"):
        literal_resp = client.get("/tasks", params={"search": literal_wildcard})
        assert literal_resp.status_code == 200
        assert [task["id"] for task in literal_resp.json()] == [t3["id"]]

    assert client.get("/tasks", params={"search": ""}).status_code == 422
    assert client.get("/tasks", params={"search": "a" * 101}).status_code == 422


@pytest.mark.parametrize(
    "payload",
    [
        "' OR 1=1--",
        "' UNION SELECT NULL--",
        "'; DROP TABLE tasks;--",
    ],
)
def test_sqli_search_query_returns_empty_and_preserves_rows(
    client: TestClient,
    payload: str,
) -> None:
    """Verify SQLi payloads in search return empty results and leave rows intact."""
    t1 = _create_task(client, "Baseline safe task", description="Standard item")
    t2 = _create_task(client, "Review firewall rules", completed=True)

    response = client.get("/tasks", params={"search": payload})
    assert response.status_code == 200
    assert response.json() == []

    remaining = client.get("/tasks")
    assert remaining.status_code == 200
    assert [task["id"] for task in remaining.json()] == [t1["id"], t2["id"]]


def test_list_tasks_sorting_valid_fields(client: TestClient) -> None:
    """Verify allowlisted sort_by and order combinations, tie-breaking, and search composition."""
    t1 = _create_task(client, title="Charlie", description="audit scope", completed=True)
    t2 = _create_task(client, title="Alpha", description="audit scope", completed=False)
    t3 = _create_task(client, title="Bravo", description="other work", completed=True)
    t4 = _create_task(client, title="Alpha", description="audit tie", completed=False)

    id_asc = client.get("/tasks", params={"sort_by": "id", "order": "asc"})
    assert id_asc.status_code == 200
    assert [task["id"] for task in id_asc.json()] == [t1["id"], t2["id"], t3["id"], t4["id"]]

    id_desc = client.get("/tasks", params={"sort_by": "id", "order": "desc"})
    assert id_desc.status_code == 200
    assert [task["id"] for task in id_desc.json()] == [t4["id"], t3["id"], t2["id"], t1["id"]]

    title_asc = client.get("/tasks", params={"sort_by": "title", "order": "asc"})
    assert title_asc.status_code == 200
    assert [task["id"] for task in title_asc.json()] == [t2["id"], t4["id"], t3["id"], t1["id"]]

    title_desc = client.get("/tasks", params={"sort_by": "title", "order": "desc"})
    assert title_desc.status_code == 200
    assert [task["id"] for task in title_desc.json()] == [t1["id"], t3["id"], t2["id"], t4["id"]]

    completed_asc = client.get("/tasks", params={"sort_by": "completed", "order": "asc"})
    assert completed_asc.status_code == 200
    assert [task["id"] for task in completed_asc.json()] == [t2["id"], t4["id"], t1["id"], t3["id"]]

    completed_desc = client.get("/tasks", params={"sort_by": "completed", "order": "desc"})
    assert completed_desc.status_code == 200
    assert [task["id"] for task in completed_desc.json()] == [t1["id"], t3["id"], t2["id"], t4["id"]]

    search_sorted = client.get(
        "/tasks",
        params={"search": "audit", "sort_by": "title", "order": "desc"},
    )
    assert search_sorted.status_code == 200
    assert [task["id"] for task in search_sorted.json()] == [t1["id"], t2["id"], t4["id"]]


@pytest.mark.parametrize(
    "params",
    [
        {"sort_by": "id; DROP TABLE tasks--"},
        {"sort_by": "nonexistent"},
        {"sort_by": "1=1"},
        {"order": "asc; DROP TABLE tasks--"},
        {"order": "sideways"},
    ],
    ids=[
        "sqli_sort_by",
        "unknown_sort_by",
        "boolean_sort_by",
        "sqli_order",
        "unknown_order",
    ],
)
def test_list_tasks_invalid_sort_by_and_order_rejected(
    client: TestClient,
    params: dict[str, str],
) -> None:
    """Verify invalid or SQLi sort_by/order values return 422 and preserve rows."""
    baseline = _create_task(client, "Preserve me")

    response = client.get("/tasks", params=params)
    assert response.status_code == 422

    remaining = client.get("/tasks")
    assert remaining.status_code == 200
    assert [task["id"] for task in remaining.json()] == [baseline["id"]]


def test_list_tasks_pagination_bounds_and_default_limit(client: TestClient) -> None:
    """Verify default limit=20 pagination DoS guard and invalid bound rejections."""
    created = [_create_task(client, f"Task {idx:02d}") for idx in range(1, 22)]

    first_page = client.get("/tasks")
    assert first_page.status_code == 200
    first_items = first_page.json()
    assert len(first_items) == 20
    assert [task["id"] for task in first_items] == [task["id"] for task in created[:20]]

    second_page = client.get("/tasks", params={"skip": 20})
    assert second_page.status_code == 200
    assert [task["id"] for task in second_page.json()] == [created[20]["id"]]

    for bad_params in (
        {"limit": 10000000},
        {"limit": 0},
        {"limit": 101},
        {"skip": -1},
    ):
        assert client.get("/tasks", params=bad_params).status_code == 422


def test_task_audit_timestamps_and_forged_fields_ignored(client: TestClient) -> None:
    """Verify UTC audit timestamps populate, advance on update, and ignore forged fields."""
    forged_time = "1999-01-01T00:00:00+00:00"
    create_resp = client.post(
        "/tasks",
        json={
            "id": 9999,
            "title": "Audit timestamps",
            "description": "Original",
            "completed": False,
            "created_at": forged_time,
            "updated_at": forged_time,
        },
    )
    assert create_resp.status_code == 201
    created = create_resp.json()
    created_at, updated_at = _assert_task_fields(
        created,
        title="Audit timestamps",
        description="Original",
        completed=False,
    )
    assert created["id"] != 9999
    assert created["created_at"] != forged_time
    assert created["updated_at"] != forged_time
    assert updated_at >= created_at

    time.sleep(0.02)
    patch_resp = client.patch(
        f"/tasks/{created['id']}",
        json={
            "id": 8888,
            "title": "Audit timestamps updated",
            "created_at": forged_time,
            "updated_at": forged_time,
        },
    )
    assert patch_resp.status_code == 200
    patched = patch_resp.json()
    patched_created_at, patched_updated_at = _assert_task_fields(
        patched,
        expected_id=created["id"],
        title="Audit timestamps updated",
        description="Original",
        completed=False,
    )
    assert patched_created_at == created_at
    assert patched["created_at"] == created["created_at"]
    assert patched["updated_at"] != forged_time
    assert patched_updated_at > patched_created_at


def test_task_model_db_constraints_enforced(tmp_path: Path) -> None:
    """Verify SQLite enforces NOT NULL and CheckConstraints directly at the DB layer."""
    db_path = tmp_path / "constraints.db"
    constraint_engine = create_engine(
        f"sqlite:///{db_path.as_posix()}",
        connect_args={"check_same_thread": False},
    )
    TestingSessionLocal = sessionmaker(
        autocommit=False,
        autoflush=False,
        bind=constraint_engine,
    )
    Base.metadata.create_all(bind=constraint_engine)
    try:
        with TestingSessionLocal() as session:
            session.add(Task(title=""))
            with pytest.raises(IntegrityError):
                session.commit()
            session.rollback()

            session.add(Task(title=None))  # type: ignore[arg-type]
            with pytest.raises(IntegrityError):
                session.commit()
            session.rollback()

            session.add(Task(title="a" * 101))
            with pytest.raises(IntegrityError):
                session.commit()
            session.rollback()

            session.add(Task(title="Valid", description="b" * 501))
            with pytest.raises(IntegrityError):
                session.commit()
            session.rollback()
    finally:
        constraint_engine.dispose()


def test_request_latency_middleware_logs_requests(
    client: TestClient,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Verify latency middleware logs method, path, client IP, status code, and ms duration."""
    with caplog.at_level(logging.INFO, logger="app.main"):
        health_resp = client.get("/", params={"token": "super-secret-value"})
        assert health_resp.status_code == 200

        create_resp = client.post("/tasks", json={"title": "Check latency log"})
        assert create_resp.status_code == 201

    messages = [
        record.getMessage()
        for record in caplog.records
        if record.name == "app.main" and "completed" in record.getMessage()
    ]
    assert len(messages) == 2

    get_log = messages[0]
    assert "GET" in get_log
    assert "/" in get_log
    assert "testclient" in get_log
    assert "200" in get_log
    assert "ms" in get_log
    assert "super-secret-value" not in get_log

    post_log = messages[1]
    assert "POST" in post_log
    assert "/tasks" in post_log
    assert "testclient" in post_log
    assert "201" in post_log
    assert "ms" in post_log
