import pika
import json
import os
import time
import sys
from typing import Callable
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class RabbitMQConnection:
    def __init__(self):
        self.connection = None
        self.channel = None
        initial_wait = int(os.getenv("WAIT_TIME", "20"))
        logger.info(
            f"Waiting {initial_wait} seconds for RabbitMQ to fully initialize..."
        )
        time.sleep(initial_wait)
        self.connect()

    def wait_for_rabbitmq(self, max_retries=60, retry_delay=2):
        """Wait for RabbitMQ to be ready"""
        rabbitmq_url = os.getenv("RABBITMQ_URL", "amqp://admin:admin@localhost:5672")

        for attempt in range(max_retries):
            try:
                params = pika.URLParameters(rabbitmq_url)
                params.connection_attempts = 3
                params.retry_delay = 2
                test_connection = pika.BlockingConnection(params)
                test_connection.close()
                logger.info("RabbitMQ is ready!")
                return True
            except Exception as e:
                if attempt < max_retries - 1:
                    logger.info(
                        f"Waiting for RabbitMQ... (attempt {attempt + 1}/{max_retries}): {str(e)[:50]}"
                    )
                    time.sleep(retry_delay)
                else:
                    logger.error(f"RabbitMQ not available after {max_retries} attempts")
                    return False
        return False

    def connect(self):
        if not self.wait_for_rabbitmq():
            logger.error(
                "Failed to connect to RabbitMQ - will retry in service restart"
            )
            raise Exception("RabbitMQ not available")

        rabbitmq_url = os.getenv("RABBITMQ_URL", "amqp://admin:admin@localhost:5672")
        max_retries = 10
        retry_delay = 5

        for attempt in range(max_retries):
            try:
                params = pika.URLParameters(rabbitmq_url)
                params.heartbeat = 600
                params.blocked_connection_timeout = 300
                params.connection_attempts = 3
                params.retry_delay = 2

                self.connection = pika.BlockingConnection(params)
                self.channel = self.connection.channel()
                logger.info("Successfully connected to RabbitMQ")

                time.sleep(2)
                self.setup_exchanges_and_queues()
                break
            except Exception as e:
                logger.error(
                    f"Failed to connect to RabbitMQ (attempt {attempt + 1}/{max_retries}): {e}"
                )
                if attempt < max_retries - 1:
                    time.sleep(retry_delay)
                else:
                    raise

    def setup_exchanges_and_queues(self):
        try:
            self.channel.exchange_declare(
                exchange="email.processing", exchange_type="fanout", durable=True
            )

            queues = [
                "email.classifier",
                "email.summarizer",
                "email.auto_response",
                "email.results",
            ]

            for queue in queues:
                self.channel.queue_declare(queue=queue, durable=True)

                if queue != "email.results":
                    self.channel.queue_bind(exchange="email.processing", queue=queue)

            logger.info("Exchanges and queues setup completed")
        except Exception as e:
            logger.error(f"Failed to setup exchanges and queues: {e}")
            raise

    def publish_to_exchange(self, message: dict):
        try:
            if not self.connection or self.connection.is_closed:
                logger.warning("Connection lost, reconnecting...")
                self.connect()

            self.channel.basic_publish(
                exchange="email.processing",
                routing_key="",
                body=json.dumps(message),
                properties=pika.BasicProperties(delivery_mode=2),
            )
            logger.info(
                f"Published message to exchange for task {message.get('task_id', 'unknown')}"
            )
        except Exception as e:
            logger.error(f"Failed to publish message: {e}")
            try:
                self.connect()
                self.channel.basic_publish(
                    exchange="email.processing",
                    routing_key="",
                    body=json.dumps(message),
                    properties=pika.BasicProperties(delivery_mode=2),
                )
            except:
                raise

    def publish_to_queue(self, queue: str, message: dict):
        try:
            if not self.connection or self.connection.is_closed:
                logger.warning("Connection lost, reconnecting...")
                self.connect()

            self.channel.basic_publish(
                exchange="",
                routing_key=queue,
                body=json.dumps(message),
                properties=pika.BasicProperties(delivery_mode=2),
            )
            logger.info(f"Published message to queue {queue}")
        except Exception as e:
            logger.error(f"Failed to publish to queue {queue}: {e}")
            try:
                self.connect()
                self.channel.basic_publish(
                    exchange="",
                    routing_key=queue,
                    body=json.dumps(message),
                    properties=pika.BasicProperties(delivery_mode=2),
                )
            except:
                raise

    def consume_from_queue(self, queue: str, callback: Callable):

        def wrapper(ch, method, properties, body):
            try:
                message = json.loads(body)
                callback(message)
                ch.basic_ack(delivery_tag=method.delivery_tag)
            except Exception as e:
                logger.error(f"Error processing message: {e}")
                ch.basic_nack(delivery_tag=method.delivery_tag, requeue=True)

        while True:
            try:
                if not self.connection or self.connection.is_closed:
                    logger.info("Connection lost, reconnecting...")
                    self.connect()

                self.channel.basic_qos(prefetch_count=1)
                self.channel.basic_consume(
                    queue=queue, on_message_callback=wrapper, auto_ack=False
                )

                logger.info(f"Starting to consume from {queue}")
                self.channel.start_consuming()
            except KeyboardInterrupt:
                logger.info("Stopping consumer...")
                if self.channel:
                    self.channel.stop_consuming()
                self.close()
                break
            except pika.exceptions.ConnectionClosedByBroker:
                logger.error(
                    "Connection closed by broker, reconnecting in 5 seconds..."
                )
                time.sleep(5)
            except pika.exceptions.AMQPChannelError as e:
                logger.error(f"Channel error: {e}, reconnecting...")
                time.sleep(5)
            except pika.exceptions.AMQPConnectionError:
                logger.error("Connection error, reconnecting in 5 seconds...")
                time.sleep(5)
            except Exception as e:
                logger.error(f"Unexpected error: {e}, reconnecting in 5 seconds...")
                time.sleep(5)

    def close(self):
        try:
            if self.connection and not self.connection.is_closed:
                self.connection.close()
                logger.info("Connection closed")
        except:
            pass
