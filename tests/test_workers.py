"""Background tasks that outlive the window."""

from __future__ import annotations

import shiboken6

from zettelapp.ui import workers


def test_a_task_that_finishes_after_the_app_closed_says_nothing() -> None:
    for work in (lambda: 1, lambda: 1 / 0):
        task = workers._Task(work, (), {})
        shiboken6.delete(task.signals)  # what closing does to a task still running
        task.run()  # used to raise "Signal source has been deleted"
