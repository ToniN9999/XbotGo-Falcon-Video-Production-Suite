from __future__ import annotations

import time
import unittest
from unittest.mock import patch

from PySide6.QtCore import QEventLoop, QTimer
from PySide6.QtWidgets import QApplication

from xbotgo.core.errors import ActiveTaskConflict
from xbotgo.core.models import TaskState
from xbotgo.workers.task_manager import TaskManager, _TaskReporter


class TaskManagerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def _wait_for_terminal(self, manager: TaskManager, task_id: str) -> None:
        loop = QEventLoop()

        def on_change(snapshot) -> None:
            if snapshot.task_id == task_id and snapshot.finished_at is not None:
                loop.quit()

        manager.task_changed.connect(on_change)
        QTimer.singleShot(5000, loop.quit)
        loop.exec()
        manager.task_changed.disconnect(on_change)
        # The terminal snapshot can be delivered just before QRunnable.run()
        # returns. Wait for the pool worker as well so its signal object is not
        # torn down while the test module advances to the next Qt test.
        self.assertTrue(manager.wait_for_done(3000), "Task worker did not exit after its terminal signal.")
        self.app.processEvents()

    def test_task_reports_progress_and_returns_result(self) -> None:
        manager = TaskManager()
        observed_progress = []

        def operation(cancel, report):
            report.progress(0.5, "Processing", "Halfway", overall_fraction=0.75)
            return "complete"

        manager.task_changed.connect(
            lambda snapshot: observed_progress.append(snapshot.progress)
            if snapshot.progress is not None else None
        )
        task_id = manager.start("fake-export", operation)
        self._wait_for_terminal(manager, task_id)

        snapshot = manager.snapshot(task_id)
        self.assertEqual(snapshot.state, TaskState.SUCCEEDED)
        self.assertEqual(snapshot.result, "complete")
        self.assertTrue(observed_progress)
        self.assertAlmostEqual(snapshot.progress.fraction, 0.5)
        self.assertAlmostEqual(snapshot.progress.overall_fraction, 0.75)
        self.assertFalse(manager.cancel(task_id))

    def test_current_stage_and_overall_remaining_estimates_are_independent(self) -> None:
        class FakeSignal:
            def __init__(self):
                self.values = []

            def emit(self, *values):
                self.values.append(values)

        class FakeSignals:
            def __init__(self):
                self.progress = FakeSignal()

        signals = FakeSignals()
        with patch("xbotgo.workers.task_manager.time.monotonic", side_effect=(100.0, 120.0)):
            reporter = _TaskReporter("test-task", signals, token=None)
            reporter.progress(
                0.5,
                "Generating clip 2",
                overall_fraction=0.5,
                current_elapsed_seconds=5.0,
            )

        snapshot = signals.progress.values[0][1]
        self.assertAlmostEqual(snapshot.current_remaining_seconds, 5.0)
        self.assertAlmostEqual(snapshot.remaining_seconds, 20.0)
        self.assertAlmostEqual(snapshot.current_elapsed_seconds, 5.0)
        self.assertAlmostEqual(snapshot.elapsed_seconds, 20.0)

    def test_cancellation_is_cooperative(self) -> None:
        manager = TaskManager()

        def operation(cancel, report):
            while not cancel.is_cancelled:
                time.sleep(0.005)
            cancel.raise_if_cancelled()

        task_id = manager.start("fake-long-task", operation)

        def request_cancel(snapshot) -> None:
            if snapshot.task_id == task_id and snapshot.state == TaskState.RUNNING:
                manager.cancel(task_id)

        manager.task_changed.connect(request_cancel)
        self._wait_for_terminal(manager, task_id)
        manager.task_changed.disconnect(request_cancel)

        self.assertEqual(manager.snapshot(task_id).state, TaskState.CANCELLED)

    def test_worker_can_wait_for_a_qt_user_retry_decision(self) -> None:
        manager = TaskManager()

        def answer_prompt(task_id, prompt) -> None:
            prompt.resolve(True)

        manager.prompt_requested.connect(answer_prompt)
        task_id = manager.start(
            "camera-reconnect-prompt",
            lambda cancel, report: report.ask_user(
                "Connection interrupted", "Try the transfer again?", default_answer=False
            ),
        )
        self._wait_for_terminal(manager, task_id)
        manager.prompt_requested.disconnect(answer_prompt)

        snapshot = manager.snapshot(task_id)
        self.assertEqual(snapshot.state, TaskState.SUCCEEDED)
        self.assertTrue(snapshot.result)

    def test_resource_key_prevents_conflicting_writers(self) -> None:
        manager = TaskManager()
        task_id = manager.start("writer", lambda cancel, report: time.sleep(0.15), resource_key="output.mp4")
        with self.assertRaises(ActiveTaskConflict):
            manager.start("second-writer", lambda cancel, report: None, resource_key="output.mp4")
        manager.cancel(task_id)
        self.assertTrue(manager.wait_for_done(3000))


if __name__ == "__main__":
    unittest.main()
