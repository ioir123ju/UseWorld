from __future__ import annotations

from contextvars import ContextVar

__all__ = ["LoggingContext"]


class LoggingContext:
    """Tracks stage/task/step information for pretty log formatting."""

    def __init__(self) -> None:
        self._stage_var: ContextVar[str] = ContextVar("stage", default="INIT")
        self._task_var: ContextVar[str] = ContextVar("task", default="-")
        self._step_var: ContextVar[str] = ContextVar("step", default="-")

    # -- formatting helpers -------------------------------------------------
    def patch_record(self, record):
        record["extra"]["stage"] = self._stage_var.get()
        record["extra"]["task"] = self._task_var.get()
        record["extra"]["step"] = self._step_var.get()
        return True

    # -- stage controls -----------------------------------------------------
    def set_stage(self, value: str) -> None:
        self._stage_var.set(value)

    # -- task controls ------------------------------------------------------
    def set_task_info(self, task_id: str | None, index: int | None = None, total: int | None = None) -> None:
        if not task_id:
            self._task_var.set("-")
            return
        suffix = ""
        if index is not None and total is not None and total > 0:
            suffix = f" ({index}/{total})"
        self._task_var.set(f"{task_id}{suffix}")

    def clear_task_info(self) -> None:
        self._task_var.set("-")

    # -- step controls ------------------------------------------------------
    def set_step_info(self, step: int | None, max_steps: int | None = None) -> None:
        if step is None:
            self._step_var.set("-")
            return
        if max_steps:
            self._step_var.set(f"{step}/{max_steps}")
        else:
            self._step_var.set(str(step))

    def clear_step_info(self) -> None:
        self._step_var.set("-")

