import json
from threading import Event

import pytest

from app.kafka.consumer import KafkaEventConsumer


class _Message:
    def __init__(self, value: bytes, has_error: bool = False):
        self._value = value
        self._error = has_error

    def value(self):
        return self._value

    def error(self):
        return self._error


class _ConsumerStub:
    def __init__(self, _config):
        self.messages = []
        self.commits = 0
        self.closed = False

    def subscribe(self, _topics):
        return None

    def poll(self, _timeout):
        if self.messages:
            return self.messages.pop(0)
        return None

    def commit(self, message=None):
        assert message is not None
        self.commits += 1

    def close(self):
        self.closed = True


def test_consumer_commits_after_success(monkeypatch):
    stub = _ConsumerStub({})
    stub.messages = [
        _Message(json.dumps({"eventId": "evt-1", "eventType": "inventory.stock.created"}).encode())
    ]

    monkeypatch.setattr("app.kafka.consumer.Consumer", lambda config: stub)

    handled = []

    def handler(event):
        handled.append(event)
        stop.set()

    stop = Event()
    consumer = KafkaEventConsumer("localhost:9092", "group-1", ["t"], handler=handler)
    consumer.consume(stop_event=stop)

    assert len(handled) == 1
    assert stub.commits == 1
    assert stub.closed is True


def test_consumer_commits_malformed_payload(monkeypatch):
    stub = _ConsumerStub({})
    stub.messages = [_Message(b"not-json")]
    monkeypatch.setattr("app.kafka.consumer.Consumer", lambda config: stub)

    stop = Event()

    def handler(_event):
        stop.set()

    consumer = KafkaEventConsumer("localhost:9092", "group-1", ["t"], handler=handler)

    # stop after one poll cycle with malformed payload
    def _poll(timeout):
        msg = _ConsumerStub.poll(stub, timeout)
        stop.set()
        return msg

    stub.poll = _poll
    consumer.consume(stop_event=stop)

    assert stub.commits == 1


def test_consumer_skips_duplicate_event_ids(monkeypatch):
    payload = json.dumps({"eventId": "evt-dup", "eventType": "inventory.stock.created"}).encode()
    stub = _ConsumerStub({})
    stub.messages = [_Message(payload), _Message(payload)]
    monkeypatch.setattr("app.kafka.consumer.Consumer", lambda config: stub)

    handled = []
    stop = Event()

    def handler(event):
        handled.append(event)
        if len(handled) == 1 and not stub.messages:
            stop.set()

    consumer = KafkaEventConsumer("localhost:9092", "group-1", ["t"], handler=handler)

    def _poll(timeout):
        msg = _ConsumerStub.poll(stub, timeout)
        if msg is None:
            stop.set()
        return msg

    stub.poll = _poll
    consumer.consume(stop_event=stop)

    assert len(handled) == 1
    assert stub.commits == 2


def test_consumer_does_not_commit_when_handler_fails(monkeypatch):
    stub = _ConsumerStub({})
    stub.messages = [
        _Message(json.dumps({"eventId": "evt-err", "eventType": "inventory.stock.created"}).encode())
    ]
    monkeypatch.setattr("app.kafka.consumer.Consumer", lambda config: stub)

    def handler(_event):
        raise RuntimeError("failed to process")

    consumer = KafkaEventConsumer("localhost:9092", "group-1", ["t"], handler=handler)
    with pytest.raises(RuntimeError):
        consumer.consume(stop_event=Event())

    assert stub.commits == 0
