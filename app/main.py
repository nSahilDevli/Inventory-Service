"""
Inventory Management REST API
------------------------------
A lightweight FastAPI service that exposes inventory data from in-memory mock records.

Endpoints:
  GET /api/v1/inventory          – list all inventory items
  GET /api/v1/inventory/{item_id} – get a single item by ID

Interactive docs: http://localhost:8000/docs
OpenAPI JSON:     http://localhost:8000/openapi.json
"""

from fastapi import FastAPI, HTTPException, Path
from fastapi.responses import JSONResponse
from typing import Annotated

from app.models import InventoryItem, ErrorResponse
from app.mock_data import MOCK_INVENTORY, INVENTORY_BY_ID

# ---------------------------------------------------------------------------
# Application instance
# ---------------------------------------------------------------------------
app = FastAPI(
    title="Inventory Management API",
    description=(
        "A sample **Inventory Management** REST API built with FastAPI.\n\n"
        "This service exposes a read-only view of in-memory inventory records "
        "and is intended for **demo and learning purposes**.\n\n"
        "## Features\n"
        "- List all inventory items\n"
        "- Fetch a single item by ID\n"
        "- Proper HTTP 404 responses for unknown items\n"
        "- OpenAPI 3.0 compliant specification\n"
    ),
    version="1.0.0",
    contact={"name": "Inventory API Team", "email": "api@example.com"},
    license_info={"name": "MIT"},
    openapi_tags=[
        {
            "name": "Inventory",
            "description": "Operations for querying inventory items.",
        },
        {
            "name": "Health",
            "description": "Service health and liveness checks.",
        },
    ],
)

# ---------------------------------------------------------------------------
# Health check
# ---------------------------------------------------------------------------

@app.get(
    "/health",
    tags=["Health"],
    summary="Health check",
    description="Returns `200 OK` when the service is up and running.",
    response_description="Service is healthy",
)
def health_check() -> dict:
    """Liveness probe used by Docker and orchestration platforms."""
    return {"status": "ok"}


# ---------------------------------------------------------------------------
# Inventory endpoints
# ---------------------------------------------------------------------------

@app.get(
    "/api/v1/inventory",
    tags=["Inventory"],
    summary="Get all inventory items",
    description=(
        "Returns the **complete list** of inventory items currently held in the system.\n\n"
        "Items with `quantity == 0` will have `available` set to `false`."
    ),
    response_model=list[InventoryItem],
    response_description="A list of all inventory items",
    responses={
        200: {
            "description": "Inventory items retrieved successfully",
            "content": {
                "application/json": {
                    "example": [
                        {
                            "id": "ITEM-001",
                            "name": "MacBook Pro M4",
                            "category": "Electronics",
                            "description": "Apple MacBook Pro with M4 chip, 16 GB RAM, 512 GB SSD.",
                            "price": 1999.99,
                            "quantity": 25,
                            "available": True,
                        }
                    ]
                }
            },
        }
    },
)
def get_all_inventory() -> list[InventoryItem]:
    """Return all inventory items from the in-memory mock store."""
    return MOCK_INVENTORY


@app.get(
    "/api/v1/inventory/{item_id}",
    tags=["Inventory"],
    summary="Get inventory item by ID",
    description=(
        "Fetches a **single inventory item** identified by its unique `item_id`.\n\n"
        "Returns HTTP **404** if no item with that ID exists."
    ),
    response_model=InventoryItem,
    response_description="The requested inventory item",
    responses={
        200: {
            "description": "Inventory item found",
            "content": {
                "application/json": {
                    "example": {
                        "id": "ITEM-001",
                        "name": "MacBook Pro M4",
                        "category": "Electronics",
                        "description": "Apple MacBook Pro with M4 chip, 16 GB RAM, 512 GB SSD.",
                        "price": 1999.99,
                        "quantity": 25,
                        "available": True,
                    }
                }
            },
        },
        404: {
            "model": ErrorResponse,
            "description": "Item not found",
            "content": {
                "application/json": {
                    "example": {
                        "code": "ITEM_NOT_FOUND",
                        "message": "Inventory item with id 'ITEM-999' was not found.",
                    }
                }
            },
        },
    },
)
def get_inventory_item(
    item_id: Annotated[
        str,
        Path(
            title="Item ID",
            description="The unique identifier of the inventory item (e.g. `ITEM-001`)",
            examples=["ITEM-001"],
        ),
    ]
) -> InventoryItem:
    """Return a single inventory item by ID, or raise 404 if not found."""
    item = INVENTORY_BY_ID.get(item_id)
    if item is None:
        raise HTTPException(
            status_code=404,
            detail={
                "code": "ITEM_NOT_FOUND",
                "message": f"Inventory item with id '{item_id}' was not found.",
            },
        )
    return item
