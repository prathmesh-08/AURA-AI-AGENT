from fastapi import APIRouter, Depends, HTTPException, Query
import logging
from app.core.auth import AuthenticatedUser, get_authenticated_user

from app.schemas.task import TaskCreate, TaskUpdate
from app.services.task_service import (
    list_tasks,
    create_task,
    update_task,
    complete_task,
    delete_task,
)


router = APIRouter(prefix="/tasks", tags=["Tasks"])
logger = logging.getLogger(__name__)


@router.get("")
def get_tasks(
    conversation_key: str = Query(min_length=1, max_length=100),
    status: str | None = Query(default=None),
    user: AuthenticatedUser = Depends(get_authenticated_user),
):
    if status and status not in {
        "pending", "in_progress", "completed"
    }:
        raise HTTPException(400, "Invalid task status.")

    try:
        tasks = list_tasks(conversation_key, status)
        return {"tasks": tasks, "count": len(tasks)}
    except Exception as error:
        logger.error("Task list failed", extra={"error_type": type(error).__name__})
        raise HTTPException(502, "Could not fetch tasks.") from error


@router.post("")
def add_task(
    request: TaskCreate,
    user: AuthenticatedUser = Depends(get_authenticated_user),
):
    try:
        task = create_task(
            conversation_key=request.conversation_key.strip(),
            title=request.title,
            description=request.description,
            due_date=request.due_date,
            priority=request.priority,
        )
        return {"message": "Task created.", "task": task}
    except ValueError as error:
        raise HTTPException(422, str(error)) from error
    except Exception as error:
        logger.error("Task create failed", extra={"error_type": type(error).__name__})
        raise HTTPException(502, "Could not create task.") from error


@router.patch("/{task_id}")
def edit_task(
    task_id: str,
    request: TaskUpdate,
    conversation_key: str = Query(min_length=1, max_length=100),
    user: AuthenticatedUser = Depends(get_authenticated_user),
):
    try:
        task = update_task(
            task_id,
            conversation_key,
            request.model_dump(exclude_unset=True),
        )

        if not task:
            raise HTTPException(404, "Task not found.")

        return {"message": "Task updated.", "task": task}
    except HTTPException:
        raise
    except ValueError as error:
        raise HTTPException(422, str(error)) from error
    except Exception as error:
        logger.error("Task update failed", extra={"error_type": type(error).__name__})
        raise HTTPException(502, "Could not update task.") from error


@router.post("/{task_id}/complete")
def mark_task_complete(
    task_id: str,
    conversation_key: str = Query(min_length=1, max_length=100),
    user: AuthenticatedUser = Depends(get_authenticated_user),
):
    try:
        task = complete_task(task_id, conversation_key)

        if not task:
            raise HTTPException(404, "Task not found.")

        return {"message": "Task completed.", "task": task}
    except HTTPException:
        raise
    except Exception as error:
        logger.error("Task complete failed", extra={"error_type": type(error).__name__})
        raise HTTPException(502, "Could not complete task.") from error


@router.delete("/{task_id}")
def remove_task(
    task_id: str,
    conversation_key: str = Query(min_length=1, max_length=100),
    user: AuthenticatedUser = Depends(get_authenticated_user),
):
    try:
        task = delete_task(task_id, conversation_key)

        if not task:
            raise HTTPException(404, "Task not found.")

        return {"message": "Task deleted.", "task_id": task_id}
    except HTTPException:
        raise
    except Exception as error:
        logger.error("Task delete failed", extra={"error_type": type(error).__name__})
        raise HTTPException(502, "Could not delete task.") from error