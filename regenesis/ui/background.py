"""Slow calculations, done while the window stays usable."""

import traceback
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor

from PySide6.QtCore import QObject, Signal


class Background(QObject):
    """Does one calculation at a time. A new one replaces the one before it."""

    _finished = Signal(object, object)

    def __init__(self, parent: QObject):
        super().__init__(parent)
        self._pool = ThreadPoolExecutor(max_workers=1)
        self._current: object = None
        self._done: Callable = lambda result: None
        self._finished.connect(self._deliver)

    def run(self, work: Callable, done: Callable) -> None:
        """Call work(cancelled) in the background, then done(result) here. The result is None if it failed."""
        job = self._current = object()
        self._done = done

        def cancelled() -> bool:
            return self._current is not job

        def calculate():
            if cancelled():
                return
            try:
                result = work(cancelled)
            except Exception:
                if cancelled():
                    return      # stopping early is reported as an exception
                traceback.print_exc()
                result = None
            if not cancelled():
                self._finished.emit(job, result)
        self._pool.submit(calculate)

    @property
    def busy(self) -> bool:
        return self._current is not None

    def stop(self) -> None:
        self._current = None

    def _deliver(self, job, result) -> None:
        if job is self._current:
            self._current = None
            self._done(result)
