import time
import random
import logging
from common.rabbit_mq import RabbitMQConnection
from common.models import ResultMessage

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class AutoResponseService:
    def __init__(self):
        self.rabbitmq = RabbitMQConnection()
        self.service_name = "auto_response"

    def process_email(self, message: dict):
        start_time = time.time()
        task_id = message["task_id"]
        email = message["email"]

        logger.info(f"Generating auto-response for task {task_id}")

        time.sleep(random.uniform(0.8, 2.5))

        templates = [
            "Thank you for contacting us. We have received your email and will respond within 24 hours.",
            "Your inquiry has been received. Our support team is reviewing your request.",
            "We appreciate your message. A customer service representative will be in touch soon.",
        ]

        result = {
            "should_auto_respond": random.choice([True, False]),
            "suggested_response": random.choice(templates),
            "response_type": random.choice(
                ["acknowledgment", "information", "escalation"]
            ),
            "estimated_response_time": f"{random.randint(1, 24)} hours",
            "assigned_to": random.choice(
                ["support_team_1", "support_team_2", "escalation_team"]
            ),
            "template_id": f"template_{random.randint(100, 999)}",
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
        logger.info(f"Auto-response complete for task {task_id}")

    def run(self):
        logger.info(f"Starting {self.service_name} service")
        self.rabbitmq.consume_from_queue("email.auto_response", self.process_email)


if __name__ == "__main__":
    service = AutoResponseService()
    service.run()
