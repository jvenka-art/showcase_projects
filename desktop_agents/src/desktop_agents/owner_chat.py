"""Text/voice conversation changes only the selected owner's job."""
from typing import Literal
from pydantic import BaseModel, Field
from .tasks import TaskDefinition


class OwnerReply(BaseModel):
    action: Literal["answer", "note", "update_job", "run_job"]
    message: str = Field(max_length=1500)
    instruction: str | None = None
    time: str | None = None
    timezone: str | None = None
    interval_seconds: int | None = Field(default=None, ge=15, le=3600)
    threshold: float | None = Field(default=None, allow_inf_nan=False)
    enabled: bool | None = None
    project: str | None = None
    file: str | None = None


def talk_to_owner(store, task_id, text, model, check=lambda: None):
    task = store.get_task(task_id)
    owner = next(p for p in store.owners() if p.id == task.agents[0])
    history = store.history(task.id)[:2]
    prompt = (f"You are {owner.name}, the single agent owner of this job. {owner.instructions}\n"
              f"Current job: {task.model_dump_json()}\nRecent outcomes: {history}\n"
              f"User said: {text}\nRespond briefly. If asked to change THIS job, return update_job and only "
              "the fields explicitly requested. Interpret daily times as HH:MM in the job timezone. "
              "If essential information is missing or this concerns a different job, ask a question via answer. "
              "Never invent a file, threshold or approval. run_job is only for an explicit request to run this job. "
              "note saves the user's note without executing actions. No other action is available.")
    check()
    reply = model.ask("owner", prompt, OwnerReply)
    reply = OwnerReply.model_validate(reply.model_dump() if hasattr(reply, "model_dump") else reply)
    check()
    if reply.action == "update_job":
        patch = reply.model_dump(exclude_none=True, exclude={"action", "message"})
        if not patch:
            raise ValueError("No concrete job changes were supplied")
        updated = store.save_task(TaskDefinition(**{**task.model_dump(), **patch}))
        message = f"Updated {updated.title}. {reply.message} " + ("The schedule is enabled." if updated.enabled else "The job is paused.")
    elif reply.action == "note":
        store.notify(task.id, "Note for " + owner.name, text, "note")
        message = "Note saved. " + reply.message
    else:
        message = reply.message
    return {"action": reply.action, "message": message, "task_id": task.id, "owner": owner.name}
