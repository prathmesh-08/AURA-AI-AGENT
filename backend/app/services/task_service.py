from datetime import datetime, timezone

from app.services.database_service import get_database


supabase = get_database()
TASK_TABLE = "aura_tasks"
ACTIVITY_TABLE = "aura_activity_logs"


def log_activity(
    conversation_key: str,
    action: str,
    entity_id: str | None = None,
    details: dict | None = None,
):
    payload = {
        "conversation_key": conversation_key,
        "entity_type": "task",
        "entity_id": entity_id,
        "action": action,
        "details": details or {},
    }

    supabase.table(ACTIVITY_TABLE).insert(payload).execute()


def list_tasks(
    conversation_key: str,
    status: str | None = None,
):
    query = (
        supabase.table(TASK_TABLE)
        .select("*")
        .eq("conversation_key", conversation_key)
        .order("created_at", desc=True)
    )

    if status:
        query = query.eq("status", status)

    result = query.execute()
    return result.data or []


def create_task(
    conversation_key: str,
    title: str,
    description: str = "",
    due_date: str | None = None,
    priority: str = "medium",
):
    if not conversation_key.strip():
        raise ValueError("Conversation ID is required.")

    if not title.strip():
        raise ValueError("Task title is required.")

    payload = {
        "conversation_key": conversation_key,
        "title": title.strip(),
        "description": description.strip(),
        "due_date": due_date,
        "priority": priority,
        "status": "pending",
    }

    result = (
        supabase.table(TASK_TABLE)
        .insert(payload)
        .execute()
    )

    if not result.data:
        raise RuntimeError("Task could not be created.")

    task = result.data[0]

    log_activity(
        conversation_key,
        "created",
        str(task["id"]),
        {"title": task["title"]},
    )

    return task


def update_task(
    task_id: str,
    conversation_key: str,
    values: dict,
):
    existing = (
        supabase.table(TASK_TABLE)
        .select("*")
        .eq("id", task_id)
        .eq("conversation_key", conversation_key)
        .limit(1)
        .execute()
    )

    if not existing.data:
        return None

    allowed_fields = {
        "title",
        "description",
        "due_date",
        "priority",
        "status",
    }

    updates = {
        key: value
        for key, value in values.items()
        if key in allowed_fields and value is not None
    }

    if not updates:
        return existing.data[0]

    if "title" in updates and not updates["title"].strip():
        raise ValueError("Task title cannot be empty.")

    updates["updated_at"] = datetime.now(
        timezone.utc
    ).isoformat()

    result = (
        supabase.table(TASK_TABLE)
        .update(updates)
        .eq("id", task_id)
        .eq("conversation_key", conversation_key)
        .execute()
    )

    if not result.data:
        return None

    task = result.data[0]

    log_activity(
        conversation_key,
        "updated",
        str(task["id"]),
        {"title": task["title"], "changes": updates},
    )

    return task


def complete_task(task_id: str, conversation_key: str):
    return update_task(
        task_id,
        conversation_key,
        {"status": "completed"},
    )


def delete_task(task_id: str, conversation_key: str):
    existing = (
        supabase.table(TASK_TABLE)
        .select("*")
        .eq("id", task_id)
        .eq("conversation_key", conversation_key)
        .limit(1)
        .execute()
    )

    if not existing.data:
        return None

    task = existing.data[0]

    (
        supabase.table(TASK_TABLE)
        .delete()
        .eq("id", task_id)
        .eq("conversation_key", conversation_key)
        .execute()
    )

    log_activity(
        conversation_key,
        "deleted",
        str(task["id"]),
        {"title": task["title"]},
    )

    return task


def list_activity(conversation_key: str, limit: int = 50):
    result = (
        supabase.table(ACTIVITY_TABLE)
        .select("*")
        .eq("conversation_key", conversation_key)
        .order("created_at", desc=True)
        .limit(limit)
        .execute()
    )

    return result.data or []