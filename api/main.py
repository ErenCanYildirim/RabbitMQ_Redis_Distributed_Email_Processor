from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
import uuid
import time
import logging
import asyncio
import sys
from datetime import datetime
from api.models import EmailSubmitRequest, TaskSubmitResponse
from api.redis_client import RedisClient
from common.rabbit_mq import RabbitMQConnection
from common.models import TaskStatus, TaskResponse, ServiceMessage, EmailRequest
from services.database_service import DatabaseService

from config.database import init_db

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

redis_client = None
rabbitmq = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    global redis_client, rabbitmq

    max_retries = 10
    retry_delay = 5

    for attempt in range(max_retries):
        try:
            logger.info(
                f"Initializing connections (attempt {attempt + 1}/{max_retries})..."
            )

            if not redis_client:
                redis_client = RedisClient()
                logger.info("Redis connected")

            if not rabbitmq:
                rabbitmq = RabbitMQConnection()
                logger.info("RabbitMQ connected")

            logger.info("API GW started successfully")
            break

        except Exception as e:
            logger.error(f"Failed to initialize connections: {e}")
            if attempt < max_retries - 1:
                logger.info(f"Retrying in {retry_delay} seconds...")
                await asyncio.sleep(retry_delay)
            else:
                logger.error("Failed to initialize after all retries")
                sys.exit(1)

    init_db()

    yield

    if rabbitmq:
        rabbitmq.close()
    logger.info("API GW shutdown")


app = FastAPI(title="Email processing API", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
async def root():
    return {"message": "Email Processing API", "status": "running"}


@app.post("/api/email", response_model=TaskSubmitResponse)
async def submit_email(email: EmailSubmitRequest):
    try:
        if not redis_client or not rabbitmq:
            raise HTTPException(
                status_code=503, detail="Service temporarily unavailable"
            )

        task_id = str(uuid.uuid4())

        with DatabaseService() as db:
            db.create_task(task_id, email.dict())

        task_data = {
            "task_id": task_id,
            "status": TaskStatus.PROCESSING,
            "expected_services": ["classifier", "summarizer", "auto_response"],
            "results": {},
            "created_at": datetime.now().isoformat(),
            "email": email.dict(),
        }

        redis_client.set_task(task_id, task_data)

        email_model = EmailRequest(
            from_email=email.from_email,
            to=email.to,
            subject=email.subject,
            body=email.body,
        )

        message = ServiceMessage(
            task_id=task_id, email=email_model, timestamp=time.time()
        )

        rabbitmq.publish_to_exchange(message.dict())
        logger.info(f"Task {task_id} submitted for processing")

        return TaskSubmitResponse(task_id=task_id, status=TaskStatus.PROCESSING)

    except Exception as e:
        logger.error(f"Error submitting email: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/task/{task_id}", response_model=TaskResponse)
async def get_task_status(task_id: str):
    if not redis_client:
        raise HTTPException(status_code=503, detail="Service temporarily unavailable")

    task = redis_client.get_task(task_id)

    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    created_at = datetime.fromisoformat(task["created_at"])
    if (datetime.now() - created_at).seconds > 30 and task[
        "status"
    ] == TaskStatus.PROCESSING:
        task["status"] = TaskStatus.PARTIAL
        redis_client.set_task(task_id, task)

    return TaskResponse(
        task_id=task["task_id"],
        status=task["status"],
        results=task.get("results", {}),
        created_at=created_at,
    )


@app.get("/api/health")
async def health_check():
    try:
        if redis_client:
            redis_client.client.ping()
        else:
            raise Exception("Redis client not initialized")

        if rabbitmq and not rabbitmq.connection.is_closed:
            pass
        else:
            raise Exception("RabbitMQ connection not available")

        return {
            "status": "healthy",
            "services": {"redis": "connected", "rabbitmq": "connected"},
        }
    except Exception as e:
        return {"status": "unhealthy", "error": str(e)}


@app.get("/api/tasks/recent")
async def get_recent_tasks(limit: int = 10):
    with DatabaseService() as db:
        return db.get_recent_tasks(limit)


@app.get("/api/task/{task_id}/details")
async def get_task_details(task_id: str):
    with DatabaseService() as db:
        details = db.get_task_details(task_id)
        if not details:
            raise HTTPException(status_code=404, detail="Task not found")
        return details


@app.get("/api/task/{task_id}/events")
async def get_task_events(task_id: str):
    """Get processing events for a task"""
    with DatabaseService() as db:
        return db.get_task_events(task_id)
