from sqlalchemy.orm import Session
from sqlalchemy import and_, or_, desc
from typing import List, Optional, Dict, Any
from datetime import datetime, timedelta, timezone
import logging
from models.db_models import (
    Task,
    EmailMetadata,
    TaskService,
    ProcessingEvent,
    TaskStatusEnum,
    ServiceStatusEnum,
)
from config.database import SessionLocal

logger = logging.getLogger(__name__)


class DatabaseService:
    def __init__(self):
        self.session = None

    def __enter__(self):
        self.session = SessionLocal()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        if self.session:
            self.session.close()

    def create_task(self, task_id: str, email_data: dict) -> Task:
        try:
            task = Task(task_id=task_id, status=TaskStatusEnum.PROCESSING)
            self.session.add(task)

            email_metadata = EmailMetadata(
                task_id=task_id,
                from_email=email_data.get("from_email", ""),
                to_email=email_data.get("to", ""),
                subject=email_data.get("subject", ""),
                email_size_bytes=len(email_data.get("body", "")),
            )
            self.session.add(email_metadata)

            services = ["classifier", "summarizer", "auto_response"]
            for service in services:
                task_service = TaskService(
                    task_id=task_id,
                    service_name=service,
                    status=ServiceStatusEnum.PENDING,
                )
                self.session.add(task_service)

            event = ProcessingEvent(
                task_id=task_id, event_type="created", details={"source": "api_gateway"}
            )
            self.session.add(event)

            self.session.commit()
            logger.info(f"Created task {task_id} in database")
            return task

        except Exception as e:
            self.session.rollback()
            logger.error(f"Error creating task: {task_id}: {e}")
            raise

    def update_service_status(
        self,
        task_id: str,
        service_name: str,
        status: ServiceStatusEnum,
        result: dict = None,
        processing_time_ms: int = None,
        error_message: str = None,
    ):
        """Update the status of a specific service for a task"""
        try:
            task_service = (
                self.session.query(TaskService)
                .filter(
                    and_(
                        TaskService.task_id == task_id,
                        TaskService.service_name == service_name,
                    )
                )
                .first()
            )

            if task_service:
                task_service.status = status
                task_service.result = result
                task_service.processing_time_ms = processing_time_ms
                task_service.error_message = error_message

                if status == ServiceStatusEnum.PROCESSING:
                    task_service.started_at = datetime.now(timezone.utc)
                elif status in [ServiceStatusEnum.COMPLETED, ServiceStatusEnum.FAILED]:
                    task_service.completed_at = datetime.now(timezone.utc)

                event = ProcessingEvent(
                    task_id=task_id,
                    event_type=status.value,
                    service_name=service_name,
                    details={
                        "result": result,
                        "processing_time_ms": processing_time_ms,
                        "error": error_message,
                    },
                )
                self.session.add(event)

                self._check_task_completion(task_id)

                self.session.commit()
                logger.info(f"Updated service {service_name} status for task {task_id}")

        except Exception as e:
            self.session.rollback()
            logger.error(f"Error updating service status: {e}")
            raise

    def _check_task_completion(self, task_id: str):
        services = (
            self.session.query(TaskService).filter(TaskService.task_id == task_id).all()
        )

        all_completed = all(
            s.status in [ServiceStatusEnum.COMPLETED, ServiceStatusEnum.FAILED]
            for s in services
        )

        if all_completed:
            task = self.session.query(Task).filter(Task.task_id == task_id).first()
            if task:
                has_failures = any(
                    s.status == ServiceStatusEnum.FAILED for s in services
                )
                task.status = (
                    TaskStatusEnum.PARTIAL if has_failures else TaskStatusEnum.COMPLETED
                )
                task.completed_at = datetime.now(timezone.utc)

                start_time = task.created_at
                end_time = task.completed_at
                if start_time and end_time:
                    task.total_processing_time_ms = int(
                        (end_time - start_time).total_seconds() * 1000
                    )

    def get_task_details(self, task_id: str) -> Optional[Dict[Any, Any]]:
        task = self.session.query(Task).filter(Task.task_id == task_id).first()

        if not task:
            return None

        services = (
            self.session.query(TaskService).filter(TaskService.task_id == task_id).all()
        )

        email = (
            self.session.query(EmailMetadata)
            .filter(EmailMetadata.task_id == task_id)
            .first()
        )

        return {
            "task_id": task.task_id,
            "status": task.status.value,
            "created_at": task.created_at,
            "completed_at": task.completed_at,
            "total_processing_time_ms": task.total_processing_time_ms,
            "email": {
                "from": email.from_email if email else None,
                "to": email.to_email if email else None,
                "subject": email.subject if email else None,
            },
            "services": {
                s.service_name: {
                    "status": s.status.value,
                    "result": s.result,
                    "processing_time_ms": s.processing_time_ms,
                    "started_at": s.started_at,
                    "completed_at": s.completed_at,
                }
                for s in services
            },
        }

    def get_task_events(self, task_id: str) -> List[Dict[str, Any]]:
        events = (
            self.session.query(ProcessingEvent)
            .filter(ProcessingEvent.task_id == task_id)
            .order_by(ProcessingEvent.timestamp)
            .all()
        )

        return [
            {
                "timestamp": e.timestamp,
                "event_type": e.event_type,
                "service_name": e.service_name,
                "details": e.details,
            }
            for e in events
        ]

    def get_recent_tasks(self, limit: int = 10) -> List[Dict[str, Any]]:
        tasks = (
            self.session.query(Task).order_by(desc(Task.created_at)).limit(limit).all()
        )

        return [
            {
                "task_id": t.task_id,
                "status": t.status.value,
                "created_at": t.created_at,
                "completed_at": t.completed_at,
            }
            for t in tasks
        ]

    def get_service_statistics(
        self, service_name: str, hours: int = 24
    ) -> Dict[str, Any]:
        since = datetime.now(timezone.utc) - timedelta(hours=hours)

        services = (
            self.session.query(TaskService)
            .filter(
                and_(
                    TaskService.service_name == service_name,
                    TaskService.started_at >= since,
                )
            )
            .all()
        )

        if not services:
            return {
                "service": service_name,
                "total": 0,
                "completed": 0,
                "failed": 0,
                "avg_processing_time_ms": 0,
            }

        completed = [s for s in services if s.status == ServiceStatusEnum.COMPLETED]
        failed = [s for s in services if s.status == ServiceStatusEnum.FAILED]

        avg_time = 0
        if completed:
            times = [s.processing_time_ms for s in completed if s.processing_time_ms]
            avg_time = sum(times) / len(times) if times else 0

        return {
            "service": service_name,
            "total": len(services),
            "completed": len(completed),
            "failed": len(failed),
            "pending": len(
                [s for s in services if s.status == ServiceStatusEnum.PENDING]
            ),
            "avg_processing_time_ms": round(avg_time, 2),
            "success_rate": (
                round((len(completed) / len(services)) * 100, 2) if services else 0
            ),
        }
