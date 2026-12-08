import pytest

from app.kafka.producer import KafkaDeliveryError, KafkaEventProducer


class _Message:
    def topic(self):
        return "inventory.stock.events"

    def partition(self):
        return 0

    def offset(self):
        return 12


class _ProducerOK:
    def __init__(self, _config):
        self.callback = None

    def produce(self, **kwargs):
        self.callback = kwargs["callback"]

    def poll(self, _timeout):
        assert self.callback is not None
        self.callback(None, _Message())

    def flush(self, _timeout):
        return 0


class _ProducerFail(_ProducerOK):
    def poll(self, _timeout):
        assert self.callback is not None
        self.callback(Exception("broker unavailable"), _Message())


class _ProducerNoCallback(_ProducerOK):
    def poll(self, _timeout):
        return None


def test_publish_confirms_delivery(monkeypatch):
    monkeypatch.setattr("app.kafka.producer.Producer", _ProducerOK)
    producer = KafkaEventProducer("localhost:9092")
    producer.publish(
        topic="inventory.stock.events",
        key="PROD-1",
        payload={"eventType": "inventory.stock.created"},
    )


def test_publish_raises_on_delivery_failure(monkeypatch):
    monkeypatch.setattr("app.kafka.producer.Producer", _ProducerFail)
    producer = KafkaEventProducer("localhost:9092")
    with pytest.raises(KafkaDeliveryError):
        producer.publish(
            topic="inventory.stock.events",
            key="PROD-1",
            payload={"eventType": "inventory.stock.created"},
        )


def test_publish_raises_on_timeout(monkeypatch):
    monkeypatch.setattr("app.kafka.producer.Producer", _ProducerNoCallback)
    producer = KafkaEventProducer("localhost:9092")
    with pytest.raises(KafkaDeliveryError):
        producer.publish(
            topic="inventory.stock.events",
            key="PROD-1",
            payload={"eventType": "inventory.stock.created"},
            timeout=0.01,
        )
