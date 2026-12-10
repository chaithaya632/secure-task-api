"""Task CRUD API router."""

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import asc, desc, or_
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.task import Task
from app.schemas.task import TaskCreate, TaskResponse, TaskUpdate

router = APIRouter(prefix="/tasks", tags=["tasks"])

ALLOWED_SORT_FIELDS = {
    "id": Task.id,
    "title": Task.title,
    "completed": Task.completed,
}


def _escape_like(term: str) -> str:
    """Escape SQL LIKE wildcards so search terms match literally."""
    return term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _get_task_or_404(db: Session, task_id: int) -> Task:
    """Return a task by ID or raise HTTP 404 if not found."""
    task = db.query(Task).filter(Task.id == task_id).first()
    if task is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Task not found",
        )
    return task


@router.post("", response_model=TaskResponse, status_code=status.HTTP_201_CREATED)
def create_task(task: TaskCreate, db: Session = Depends(get_db)) -> Task:
    """Create a new task and return its public representation."""
    db_task = Task(**task.model_dump())
    db.add(db_task)
    db.commit()
    db.refresh(db_task)
    return db_task


@router.get("", response_model=list[TaskResponse])
def list_tasks(
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    completed: bool | None = None,
    search: str | None = Query(default=None, min_length=1, max_length=100),
    sort_by: Literal["id", "title", "completed"] = "id",
    order: Literal["asc", "desc"] = "asc",
    db: Session = Depends(get_db),
) -> list[Task]:
    """List tasks with optional filters, search, allowlisted sorting, and bounded pagination."""
    query = db.query(Task)
    if completed is not None:
        query = query.filter(Task.completed == completed)
    if search is not None:
        pattern = f"%{_escape_like(search)}%"
        query = query.filter(
            or_(
                Task.title.ilike(pattern, escape="\\"),
                Task.description.ilike(pattern, escape="\\"),
            )
        )
    sort_column = ALLOWED_SORT_FIELDS[sort_by]
    sort_expr = asc(sort_column) if order == "asc" else desc(sort_column)
    if sort_by == "id":
        query = query.order_by(sort_expr)
    else:
        query = query.order_by(sort_expr, asc(Task.id))
    return query.offset(skip).limit(limit).all()


@router.get("/{task_id}", response_model=TaskResponse)
def get_task(task_id: int, db: Session = Depends(get_db)) -> Task:
    """Retrieve a single task by ID."""
    return _get_task_or_404(db, task_id)


@router.put("/{task_id}", response_model=TaskResponse)
@router.patch("/{task_id}", response_model=TaskResponse)
def update_task(
    task_id: int,
    task_update: TaskUpdate,
    db: Session = Depends(get_db),
) -> Task:
    """Update an existing task with the fields provided in the payload."""
    task = _get_task_or_404(db, task_id)
    update_data = task_update.model_dump(exclude_unset=True)
    if ("title" in update_data and update_data["title"] is None) or (
        "completed" in update_data and update_data["completed"] is None
    ):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Fields 'title' and 'completed' cannot be null",
        )
    for field, value in update_data.items():
        setattr(task, field, value)
    db.commit()
    db.refresh(task)
    return task


@router.delete("/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_task(task_id: int, db: Session = Depends(get_db)) -> None:
    """Delete an existing task by ID."""
    task = _get_task_or_404(db, task_id)
    db.delete(task)
    db.commit()
