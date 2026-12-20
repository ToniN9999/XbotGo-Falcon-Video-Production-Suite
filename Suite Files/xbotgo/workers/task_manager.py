"""Central background task execution, progress reporting and cancellation."""
from __future__ import annotations

import time
import uuid
from dataclasses import replace
from datetime import datetime
from threading import Event, RLock
from typing import Any, Callable

from PySide6.QtCore import QObject, QRunnable, QThreadPool, Signal

from xbotgo.core.cancellation import CancellationToken
from xbotgo.core.errors import ActiveTaskConflict, TaskCancelled
from xbotgo.core.models import TaskProgress, TaskSnapshot, TaskState


class _WorkerSignals(QObject):
    started = Signal(str)
    progress = Signal(str, object)
    log = Signal(str, str, str)
    succeeded = Signal(str, object)
    failed = Signal(str, str)
    cancelled = Signal(str)
    finished = Signal(str)
    prompt_requested = Signal(str, object)


class UserPrompt:
    """A worker-thread request that the Qt UI must answer on the main thread."""

    def __init__(self, title: str, message: str, default_answer: bool = False) -> None:
        self.title = title
        self.message = message
        self.default_answer = bool(default_answer)
        self.answer: bool | None = None
        self._answered = Event()

    def resolve(self, answer: bool) -> None:
        self.answer = bool(answer)
        self._answered.set()


class _TaskReporter:
    def __init__(
        self, task_id: str, signals: _WorkerSignals, token: CancellationToken
    ) -> None:
        self.task_id = task_id
        self.signals = signals
        self.token = token
        self._started = time.monotonic()

    def ask_user(self, title: str, message: str, *, default_answer: bool = False) -> bool:
        """Pause this worker for a user decision without touching Qt widgets."""
        prompt = UserPrompt(title, message, default_answer)
        self.signals.prompt_requested.emit(self.task_id, prompt)
        while not prompt._answered.wait(0.15):
            self.token.raise_if_cancelled()
        self.token.raise_if_cancelled()
        return bool(prompt.answer)

    def progress(
        self,
        fraction: float | None,
        stage: str,
        message: str = "",
        elapsed_seconds: float | None = None,
        remaining_seconds: float | None = None,
        overall_fraction: float | None = None,
        current_elapsed_seconds: float | None = None,
        current_remaining_seconds: float | None = None,
    ) -> None:
        if fraction is not None:
            fraction = max(0.0, min(1.0, float(fraction)))
        if overall_fraction is not None:
            overall_fraction = max(0.0, min(1.0, float(overall_fraction)))
        elapsed = elapsed_seconds
        if elapsed is None:
            elapsed = time.monotonic() - self._started

        # Overall ETA uses the weighted progress of the complete operation.
        overall_eta_fraction = overall_fraction if overall_fraction is not None else fraction
        overall_remaining = remaining_seconds
        if overall_remaining is None and overall_eta_fraction is not None:
            if overall_eta_fraction >= 1.0:
                overall_remaining = 0.0
            elif overall_eta_fraction > 0.0:
                overall_remaining = max(
                    0.0,
                    elapsed * (1.0 - overall_eta_fraction) / overall_eta_fraction,
                )

        # Current-stage ETA uses the active clip/export estimate, not overall
        # task elapsed time. For individual clips, extrapolate from the current
        # clip's elapsed time and progress fraction.
        stage_remaining = current_remaining_seconds
        if stage_remaining is None and fraction is not None:
            if fraction >= 1.0:
                stage_remaining = 0.0
            elif fraction > 0.0 and current_elapsed_seconds is not None:
                stage_remaining = max(
                    0.0,
                    current_elapsed_seconds * (1.0 - fraction) / fraction,
                )

        self.signals.progress.emit(
            self.task_id,
            TaskProgress(
                fraction,
                str(stage),
                str(message),
                elapsed,
                overall_remaining,
                overall_fraction,
                current_elapsed_seconds,
                stage_remaining,
            ),
        )

    def log(self, level: str, message: str) -> None:
        self.signals.log.emit(self.task_id, str(level).upper(), str(message))


class _TaskRunnable(QRunnable):
    def __init__(
        self,
        task_id: str,
        operation: str,
        function: Callable[[CancellationToken, _TaskReporter], Any],
        token: CancellationToken,
    ) -> None:
        super().__init__()
        self.setAutoDelete(True)
        self.task_id = task_id
        self.operation = operation
        self.function = function
        self.token = token
        self.signals = _WorkerSignals()

    def run(self) -> None:
        self.signals.started.emit(self.task_id)
        reporter = _TaskReporter(self.task_id, self.signals, self.token)
        try:
            self.token.raise_if_cancelled()
            result = self.function(self.token, reporter)
            self.token.raise_if_cancelled()
            self.signals.succeeded.emit(self.task_id, result)
        except TaskCancelled as exc:
            self.signals.cancelled.emit(self.task_id)
            reporter.log("INFO", str(exc))
        except Exception as exc:  # The worker boundary must report failures to the UI.
            self.signals.failed.emit(self.task_id, f"{type(exc).__name__}: {exc}")
            reporter.log("ERROR", f"{type(exc).__name__}: {exc}")
        finally:
            self.signals.finished.emit(self.task_id)


class TaskManager(QObject):
    """Runs service callables in a bounded QThreadPool.

    A callable receives (CancellationToken, ProgressReporter). It must cooperate
    with cancellation and must never update widgets directly.
    """

    task_changed = Signal(object)
    task_log = Signal(str, str, str)
    result_ready = Signal(str, object)
    task_failed = Signal(str, str)
    prompt_requested = Signal(str, object)

    def __init__(self, parent: QObject | None = None, max_threads: int = 4) -> None:
        super().__init__(parent)
        self._pool = QThreadPool(self)
        self._pool.setMaxThreadCount(max(1, int(max_threads)))
        self._lock = RLock()
        self._snapshots: dict[str, TaskSnapshot] = {}
        self._tokens: dict[str, CancellationToken] = {}
        self._workers: dict[str, _TaskRunnable] = {}
        self._resource_owners: dict[str, str] = {}

    def start(
        self,
        operation: str,
        function: Callable[[CancellationToken, _TaskReporter], Any],
        *,
        resource_key: str | None = None,
    ) -> str:
        if not callable(function):
            raise TypeError("Task function must be callable.")
        task_id = str(uuid.uuid4())
        with self._lock:
            if resource_key and resource_key in self._resource_owners:
                owner = self._resource_owners[resource_key]
                owner_snapshot = self._snapshots.get(owner)
                if owner_snapshot and owner_snapshot.state not in {
                    TaskState.SUCCEEDED, TaskState.FAILED, TaskState.CANCELLED
                }:
                    raise ActiveTaskConflict(
                        f"Another task is already using this resource ({owner_snapshot.operation})."
                    )
            token = CancellationToken()
            snapshot = TaskSnapshot(
                task_id=task_id,
                operation=str(operation),
                state=TaskState.QUEUED,
                resource_key=resource_key,
            )
            worker = _TaskRunnable(task_id, str(operation), function, token)
            worker.signals.started.connect(self._on_started)
            worker.signals.progress.connect(self._on_progress)
            worker.signals.log.connect(self._on_log)
            worker.signals.succeeded.connect(self._on_succeeded)
            worker.signals.failed.connect(self._on_failed)
            worker.signals.cancelled.connect(self._on_cancelled)
            worker.signals.finished.connect(self._on_finished)
            worker.signals.prompt_requested.connect(self._on_prompt_requested)
            self._snapshots[task_id] = snapshot
            self._tokens[task_id] = token
            self._workers[task_id] = worker
            if resource_key:
                self._resource_owners[resource_key] = task_id
        self.task_changed.emit(snapshot)
        self._pool.start(worker)
        return task_id

    def cancel(self, task_id: str) -> bool:
        with self._lock:
            token = self._tokens.get(task_id)
            snapshot = self._snapshots.get(task_id)
            if token is None or snapshot is None:
                return False
            if snapshot.state in {TaskState.SUCCEEDED, TaskState.FAILED, TaskState.CANCELLED}:
                return False
            token.cancel()
            updated = replace(snapshot, state=TaskState.CANCELLING)
            self._snapshots[task_id] = updated
        self.task_changed.emit(updated)
        return True

    def cancel_all(self) -> None:
        with self._lock:
            task_ids = list(self._tokens)
        for task_id in task_ids:
            self.cancel(task_id)

    def snapshot(self, task_id: str) -> TaskSnapshot | None:
        with self._lock:
            return self._snapshots.get(task_id)

    def snapshots(self) -> tuple[TaskSnapshot, ...]:
        with self._lock:
            return tuple(self._snapshots.values())

    def wait_for_done(self, timeout_ms: int = -1) -> bool:
        """Primarily intended for orderly shutdown and automated tests."""
        return self._pool.waitForDone(timeout_ms)

    def _replace_snapshot(self, task_id: str, **changes: Any) -> None:
        with self._lock:
            current = self._snapshots.get(task_id)
            if current is None:
                return
            updated = replace(current, **changes)
            self._snapshots[task_id] = updated
        self.task_changed.emit(updated)

    def _on_started(self, task_id: str) -> None:
        current = self.snapshot(task_id)
        if current is None:
            return
        self._replace_snapshot(task_id, state=(
            TaskState.CANCELLING if self._tokens[task_id].is_cancelled else TaskState.RUNNING
        ), started_at=datetime.now())

    def _on_progress(self, task_id: str, progress: TaskProgress) -> None:
        current = self.snapshot(task_id)
        if current is not None and current.state in {TaskState.RUNNING, TaskState.CANCELLING}:
            self._replace_snapshot(task_id, progress=progress)

    def _on_log(self, task_id: str, level: str, message: str) -> None:
        self.task_log.emit(task_id, level, message)

    def _on_prompt_requested(self, task_id: str, prompt: UserPrompt) -> None:
        self.prompt_requested.emit(task_id, prompt)

    def _on_succeeded(self, task_id: str, result: Any) -> None:
        self._replace_snapshot(task_id, state=TaskState.SUCCEEDED, result=result, error=None)
        self.result_ready.emit(task_id, result)

    def _on_failed(self, task_id: str, error: str) -> None:
        self._replace_snapshot(task_id, state=TaskState.FAILED, error=error)
        self.task_failed.emit(task_id, error)

    def _on_cancelled(self, task_id: str) -> None:
        self._replace_snapshot(task_id, state=TaskState.CANCELLED)

    def _on_finished(self, task_id: str) -> None:
        with self._lock:
            current = self._snapshots.get(task_id)
            if current is not None:
                updated = replace(current, finished_at=datetime.now())
                self._snapshots[task_id] = updated
                if current.resource_key and self._resource_owners.get(current.resource_key) == task_id:
                    self._resource_owners.pop(current.resource_key, None)
            self._workers.pop(task_id, None)
            self._tokens.pop(task_id, None)
        if current is not None:
            self.task_changed.emit(updated)
