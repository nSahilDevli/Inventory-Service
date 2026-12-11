import json
import logging
from time import monotonic, sleep
from typing import Any

from confluent_kafka import Producer
from confluent_kafka import KafkaException

logger = logging.getLogger(__name__)


class KafkaDeliveryError(RuntimeError):
    """Raised when Kafka does not confirm event delivery."""


class KafkaEventProducer:

    def __init__(
        self,
        bootstrap_servers: str,
        client_id: str = "inventory-service",
        max_attempts: int = 3,
        retry_backoff_seconds: float = 0.5,
        max_backoff_seconds: float = 5.0,
    ):
        self.max_attempts = max(1, max_attempts)
        self.retry_backoff_seconds = retry_backoff_seconds
        self.max_backoff_seconds = max_backoff_seconds
        self.producer = Producer({
            "bootstrap.servers": bootstrap_servers,
            "client.id": client_id,
            "acks": "all",
            "enable.idempotence": True,
            "retries": 5,
        })

    def publish(
        self,
        *,
        topic: str,
        key: str,
        payload: dict[str, Any],
        timeout: float = 10.0,
    ) -> None:
        """Publish with in-process retries and exponential backoff.

        A retried send can duplicate a message whose first ack was only
        delayed, so consumers must de-duplicate on eventId.
        """
        for attempt in range(1, self.max_attempts + 1):
            try:
                self._publish_once(topic=topic, key=key, payload=payload, timeout=timeout)
                return
            except KafkaDeliveryError as exc:
                if attempt >= self.max_attempts:
                    raise
                delay = min(
                    self.max_backoff_seconds,
                    self.retry_backoff_seconds * 2 ** (attempt - 1),
                )
                logger.warning(
                    "Kafka publish attempt %s/%s failed (%s); retrying in %.2fs",
                    attempt,
                    self.max_attempts,
                    exc,
                    delay,
                )
                sleep(delay)

    def _publish_once(
        self,
        *,
        topic: str,
        key: str,
        payload: dict[str, Any],
        timeout: float,
    ) -> None:
        delivery_result = {
            "completed": False,
            "error": None,
        }

        def delivery_callback(err, message):
            if err:
                delivery_result["error"] = str(err)
                logger.error(
                    "Kafka delivery failed: topic=%s key=%s error=%s",
                    topic,
                    key,
                    err,
                )
            else:
                logger.info(
                    "Kafka event delivered: topic=%s partition=%s offset=%s",
                    message.topic(),
                    message.partition(),
                    message.offset(),
                )

            delivery_result["completed"] = True

        try:
            self.producer.produce(
                topic=topic,
                key=key,
                value=json.dumps(
                    payload,
                    separators=(",", ":"),
                    ensure_ascii=False,
                ),
                callback=delivery_callback,
            )

            deadline = monotonic() + timeout

            # Poll Kafka continuously so delivery callbacks are processed.
            while not delivery_result["completed"]:
                self.producer.poll(0.1)

                if monotonic() >= deadline:
                    raise KafkaDeliveryError(
                        f"Delivery confirmation timed out: {topic}"
                    )

            if delivery_result["error"]:
                raise KafkaDeliveryError(delivery_result["error"])

        except BufferError as exc:
            raise KafkaDeliveryError(
                "Kafka producer queue is full"
            ) from exc

        except KafkaException as exc:
            raise KafkaDeliveryError(
                f"Kafka producer error: {exc}"
            ) from exc

    def flush(self, timeout: float = 10.0) -> None:
        remaining = self.producer.flush(timeout)

        if remaining:
            logger.warning(
                "%s Kafka message(s) still pending after flush",
                remaining,
            )

    def close(self) -> None:
        self.flush()