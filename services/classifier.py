import time
import random
import logging
from common.rabbit_mq import RabbitMQConnection
from common.models import ResultMessage

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class ClassifierService:
    def __init__(self):
        self.rabbitmq = RabbitMQConnection()
        self.service_name = "classifier"

    def process_email(self, message: dict):
        start_time = time.time()
        task_id = message["task_id"]
        email = message["email"]

        logger.info(f"Classifying email for task {task_id}")

        time.sleep(random.uniform(0.5, 2.0))

        categories = ["support", "sales", "billing", "general", "complaint"]
        result = {
            "category": random.choice(categories),
            "confidence": round(random.uniform(0.7, 0.99), 2),
            "priority": random.choice(["low", "medium", "high"]),
            "tags": random.sample(
                ["urgent", "follow-up", "resolved", "pending"], k=random.randint(1, 3)
            ),
        }

        try:
            with DatabaseService() as db:
                db.update_service_status(
                    task_id=task_id,
                    service_name=self.service_name,
                    status=ServiceStatusEnum.PROCESSING,
                )
        except Exception as e:
            logger.error(f"Failed to update DB: {e}")

        result_msg = ResultMessage(
            task_id=task_id,
            service=self.service_name,
            result=result,
            processing_time_ms=int((time.time() - start_time) * 1000),
            status="success",
        )

        self.rabbitmq.publish_to_queue("email.results", result_msg.dict())
        logger.info(f"Classification complete for task {task_id}")

    def run(self):
        logger.info(f"Starting {self.service_name} service")
        self.rabbitmq.consume_from_queue("email.classifier", self.process_email)


if __name__ == "__main__":
    service = ClassifierService()
    service.run()
