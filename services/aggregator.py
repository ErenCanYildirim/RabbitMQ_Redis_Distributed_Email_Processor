import logging
import os
from api.redis_client import RedisClient
from common.rabbit_mq import RabbitMQConnection

from services.database_service import DatabaseService
from models.db_models import ServiceStatusEnum

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class AggregatorService:
    def __init__(self):
        self.rabbitmq = RabbitMQConnection()
        self.redis_client = RedisClient()

    def handle_result(self, message: dict):
        task_id = message["task_id"]
        service = message["service"]
        result = message["result"]

        status = message.get("status", "success")
        processing_time = message.get("processing_time_ms", 0)

        logger.info(f"Received result from {service} for task {task_id}")

        updated_task = self.redis_client.update_task_result(task_id, service, result)

        try:
            with DatabaseService() as db:
                db_status = (
                    ServiceStatusEnum.COMPLETED
                    if status == "success"
                    else ServiceStatusEnum.FAILED
                )
                db.update_service_status(
                    task_id=task_id,
                    service_name=service,
                    status=db_status,
                    result=result,
                    processing_time_ms=processing_time,
                    error_message=message.get("error_message"),
                )
                logger.info(f"Updated database for {service} on task {task_id}")
        except Exception as e:
            logger.error(f"Failed to update database for task {task_id}: {e}")

        if updated_task:
            if updated_task["status"] == "completed":
                logger.info(f"Task {task_id} completed with all services")
            else:
                remaining = len(updated_task["expected_services"]) - len(
                    updated_task["results"]
                )
                logger.info(f"Task {task_id}: {remaining} services remaining")
        else:
            logger.error(f"Failed to update task {task_id}")

    def run(self):
        logger.info("Starting aggregator service")
        self.rabbitmq.consume_from_queue("email.results", self.handle_result)


if __name__ == "__main__":
    service = AggregatorService()
    service.run()
