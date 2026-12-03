from tests.assertions import assert_json_response


def test_health(client):
    data = assert_json_response(client.get("/health"), 200)
    assert data == {"status": "ok"}