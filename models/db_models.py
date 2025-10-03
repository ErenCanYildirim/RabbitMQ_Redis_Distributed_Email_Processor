from sqlalchemy import (
    Column,
    String,
    Integer,
    Float,
    DateTime,
    Text,
    JSON,
    ForeignKey,
    Enum,
    Index,
    Boolean,
)
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from datetime import datetime
import enum
from config.database import Base


class TaskStatusEnum(enum.Enum):
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
    PARTIAL = "partial"


class ServiceStatusEnum(enum.Enum):
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"


class Task(Base):
    __tablename__ = "tasks"

    id = Column(Integer, primary_key=True, index=True)
    task_id = Column(String(36), unique=True, index=True, nullable=False)
    status = Column(Enum(TaskStatusEnum), default=TaskStatusEnum.PENDING, index=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    completed_at = Column(DateTime(timezone=True), nullable=True)

    total_processing_time_ms = Column(Integer, nullable=True)
    retry_count = Column(Integer, default=0)
    error_message = Column(Text, nullable=True)

    email_metadata = relationship("EmailMetadata", back_populates="task", uselist=False)
    service_statuses = relationship("TaskService", back_populates="task")
    processing_events = relationship("ProcessingEvent", back_populates="task")

    __table_args__ = (Index("idx_task_status_created", "status", "created_at"),)


class EmailMetadata(Base):
    __tablename__ = "email_metadata"

    id = Column(Integer, primary_key=True, index=True)
    task_id = Column(String(36), ForeignKey("tasks.task_id"), unique=True)

    # Email details (no body content)
    from_email = Column(String(255), index=True)
    to_email = Column(String(255), index=True)
    subject = Column(Text)

    email_size_bytes = Column(Integer, nullable=True)
    has_attachments = Column(Boolean, default=False)
    attachment_count = Column(Integer, default=0)
    email_received_at = Column(DateTime(timezone=True), server_default=func.now())

    task = relationship("Task", back_populates="email_metadata")

    __table_args__ = (
        Index("idx_email_from_to", "from_email", "to_email"),
        Index("idx_email_received_at", "email_received_at"),
    )


class TaskService(Base):
    __tablename__ = "task_services"

    id = Column(Integer, primary_key=True, index=True)
    task_id = Column(String(36), ForeignKey("tasks.task_id"))
    service_name = Column(String(50), nullable=False)
    status = Column(Enum(ServiceStatusEnum), default=ServiceStatusEnum.PENDING)

    started_at = Column(DateTime(timezone=True), nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)
    processing_time_ms = Column(Integer, nullable=True)

    result = Column(JSON, nullable=True)
    confidence_score = Column(Float, nullable=True)
    error_message = Column(Text, nullable=True)
    retry_count = Column(Integer, default=0)

    task = relationship("Task", back_populates="service_statuses")

    __table_args__ = (
        Index("idx_task_service", "task_id", "service_name", unique=True),
        Index("idx_service_status", "service_name", "status"),
    )


class ProcessingEvent(Base):
    __tablename__ = "processing_events"

    id = Column(Integer, primary_key=True, index=True)
    task_id = Column(String(36), ForeignKey("tasks.task_id"))
    event_type = Column(
        String(50), nullable=False
    )  # created, queued, processing, completed, failed
    service_name = Column(String(50), nullable=True)
    timestamp = Column(DateTime(timezone=True), server_default=func.now())
    details = Column(JSON, nullable=True)

    task = relationship("Task", back_populates="processing_events")

    __table_args__ = (
        Index("idx_event_task_time", "task_id", "timestamp"),
        Index("idx_event_type", "event_type"),
    )
