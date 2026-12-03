from app.schemas import AvailabilityResult, BasketAvailabilityResult
from tests.assertions import assert_json_response


def test_single_availability(client, seed_position):
    pid, _ = seed_position
    result = assert_json_response(
        client.get(
            "/api/v1/inventory/availability",
            params={"productId": pid, "quantity": 5},
        ),
        200,
        AvailabilityResult,
    )
    assert result.fulfillable is True
    assert result.available_quantity >= 5


def test_basket_not_fulfillable(client, seed_position):
    pid, wid = seed_position
    basket = assert_json_response(
        client.post(
            "/api/v1/inventory/availability",
            json={
                "lines": [
                    {"productId": pid, "warehouseId": wid, "quantity": 9999},
                ]
            },
        ),
        200,
        BasketAvailabilityResult,
    )
    assert basket.fulfillable is False