"""Task CRUD API router."""

from typing import Any

from fastapi import APIRouter, HTTPException, Query, status

from app.schemas.task import TaskCreate, TaskResponse, TaskUpdate

router = APIRouter(prefix="/tasks", tags=["tasks"])

# In-memory store for Week 1 before database persistence is introduced.
fake_tasks_db: dict[int, dict[str, Any]] = {}
next_task_id: int = 1


def _get_task_or_404(task_id: int) -> dict[str, Any]:
    """Return a task by ID or raise HTTP 404 if not found."""
    task = fake_tasks_db.get(task_id)
    if task is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Task not found",
        )
    return task


@router.post("", response_model=TaskResponse, status_code=status.HTTP_201_CREATED)
def create_task(task: TaskCreate) -> dict[str, Any]:
    """Create a new task and return its public representation."""
    global next_task_id
    new_task: dict[str, Any] = {
        "id": next_task_id,
        **task.model_dump(),
        "internal_note": "do-not-expose",  # Filtered out from client responses by TaskResponse
    }
    fake_tasks_db[next_task_id] = new_task
    next_task_id += 1
    return new_task


@router.get("", response_model=list[TaskResponse])
def list_tasks(
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=10, ge=1, le=100),
    completed: bool | None = None,
) -> list[dict[str, Any]]:
    """List tasks with optional completion filter and bounded pagination."""
    tasks = list(fake_tasks_db.values())
    if completed is not None:
        tasks = [task for task in tasks if task["completed"] == completed]
    return tasks[skip : skip + limit]


@router.get("/{task_id}", response_model=TaskResponse)
def get_task(task_id: int) -> dict[str, Any]:
    """Retrieve a single task by ID."""
    return _get_task_or_404(task_id)


@router.put("/{task_id}", response_model=TaskResponse)
@router.patch("/{task_id}", response_model=TaskResponse)
def update_task(task_id: int, task_update: TaskUpdate) -> dict[str, Any]:
    """Update an existing task with the fields provided in the payload."""
    task = _get_task_or_404(task_id)
    update_data = task_update.model_dump(exclude_unset=True)
    if ("title" in update_data and update_data["title"] is None) or (
        "completed" in update_data and update_data["completed"] is None
    ):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Fields 'title' and 'completed' cannot be null",
        )
    task.update(update_data)
    return task


@router.delete("/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_task(task_id: int) -> None:
    """Delete an existing task by ID."""
    _get_task_or_404(task_id)
    del fake_tasks_db[task_id]
