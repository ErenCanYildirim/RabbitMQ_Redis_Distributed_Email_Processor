import time
import random
import logging
from common.rabbit_mq import RabbitMQConnection
from common.models import ResultMessage

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class SummarizerService:
    def __init__(self):
        self.rabbitmq = RabbitMQConnection()
        self.service_name = "summarizer"

    def process_email(self, message: dict):
        start_time = time.time()
        task_id = message["task_id"]
        email = message["email"]

        logger.info(f"Summarizing email for task {task_id}")

        time.sleep(random.uniform(1.0, 3.0))

        result = {
            "summary": f"Summary of email from {email['from_email']}: {email['subject'][:50]}...",
            "key_points": [
                "Customer inquiry about product features",
                "Requesting pricing information",
                "Needs response within 24 hours",
            ],
            "sentiment": random.choice(["positive", "neutral", "negative"]),
            "word_count": len(email["body"].split()),
            "language": "en",
            "entities": {
                "people": ["John Doe"],
                "organizations": ["Acme Corp"],
                "dates": ["2024-01-15"],
            },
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
        logger.info(f"Summary complete for task {task_id}")

    def run(self):
        logger.info(f"Starting {self.service_name} service")
        self.rabbitmq.consume_from_queue("email.summarizer", self.process_email)


if __name__ == "__main__":
    service = SummarizerService()
    service.run()
