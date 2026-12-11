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


class _ProducerFlaky(_ProducerOK):
    calls = 0

    def poll(self, _timeout):
        type(self).calls += 1
        if type(self).calls < 3:
            self.callback(Exception("broker unavailable"), _Message())
        else:
            self.callback(None, _Message())


def test_publish_retries_until_success(monkeypatch):
    _ProducerFlaky.calls = 0
    monkeypatch.setattr("app.kafka.producer.Producer", _ProducerFlaky)
    monkeypatch.setattr("app.kafka.producer.sleep", lambda _s: None)
    producer = KafkaEventProducer("localhost:9092", max_attempts=3)
    producer.publish(topic="t", key="k", payload={"a": 1})
    assert _ProducerFlaky.calls == 3


def test_publish_gives_up_after_max_attempts(monkeypatch):
    delays = []
    monkeypatch.setattr("app.kafka.producer.Producer", _ProducerFail)
    monkeypatch.setattr("app.kafka.producer.sleep", delays.append)
    producer = KafkaEventProducer("localhost:9092", max_attempts=3, retry_backoff_seconds=0.5)
    with pytest.raises(KafkaDeliveryError):
        producer.publish(topic="t", key="k", payload={"a": 1})
    assert delays == [0.5, 1.0]
