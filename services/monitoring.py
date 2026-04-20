"""

This module provides a reusable class to run periodic tasks such as
connection-pool metrics collection in a background thread with clean
start/stop lifecycle methods.
"""
from threading import Thread, Event
from typing import Optional
import time
import logging

logger = logging.getLogger(__name__)


class ConnectionPoolMetricsUpdater:
    """Runs DatabaseService.update_connection_pool_metrics() periodically.

    Usage:
        updater = ConnectionPoolMetricsUpdater(interval=60)
        updater.start()
        ...
        updater.stop()
    """

    def __init__(self, interval: int = 60) -> None:
        self.interval = interval
        self._stop_event = Event()
        self._thread: Optional[Thread] = None

    def _run(self) -> None:
        from services.database_service import DatabaseService

        logger.info("Connection pool metrics updater thread started")
        while not self._stop_event.is_set():
            try:
                logger.debug("Updating connection pool metrics...")
                db_service = DatabaseService()
                db_service.update_connection_pool_metrics()
                logger.debug("Connection pool metrics updated successfully")
            except Exception as e:
                logger.exception(f"Error updating pool metrics: {e}")
            self._stop_event.wait(self.interval)

        logger.info("Connection pool metrics updater thread stopping")

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop_event.clear()
        self._thread = Thread(target=self._run, daemon=True)
        self._thread.start()

    def stop(self, timeout: Optional[float] = None) -> None:
        self._stop_event.set()
        if self._thread:
            self._thread.join(timeout=timeout)


__all__ = ["ConnectionPoolMetricsUpdater"]
