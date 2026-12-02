"""
Pydantic models for the Inventory Management API.
Defines the data shapes used for request/response serialization and OpenAPI schema generation.
"""

from pydantic import BaseModel, Field
from typing import Optional


class InventoryItem(BaseModel):
    """Represents a single inventory item."""

    id: str = Field(
        ...,
        description="Unique identifier for the inventory item (e.g. ITEM-001)",
        examples=["ITEM-001"],
    )
    name: str = Field(
        ...,
        description="Human-readable name of the item",
        examples=["MacBook Pro M4"],
    )
    category: str = Field(
        ...,
        description="Category the item belongs to",
        examples=["Electronics"],
    )
    description: Optional[str] = Field(
        None,
        description="Optional detailed description of the item",
        examples=["Apple MacBook Pro with M4 chip, 16GB RAM, 512GB SSD"],
    )
    price: float = Field(
        ...,
        ge=0,
        description="Unit price in USD",
        examples=[1999.99],
    )
    quantity: int = Field(
        ...,
        ge=0,
        description="Number of units currently in stock",
        examples=[25],
    )
    available: bool = Field(
        ...,
        description="Whether the item is currently available for purchase (quantity > 0)",
        examples=[True],
    )

    model_config = {
        "json_schema_extra": {
            "example": {
                "id": "ITEM-001",
                "name": "MacBook Pro M4",
                "category": "Electronics",
                "description": "Apple MacBook Pro with M4 chip, 16GB RAM, 512GB SSD",
                "price": 1999.99,
                "quantity": 25,
                "available": True,
            }
        }
    }


class ErrorResponse(BaseModel):
    """Standard error response body."""

    code: str = Field(..., description="Machine-readable error code", examples=["ITEM_NOT_FOUND"])
    message: str = Field(..., description="Human-readable error message", examples=["Inventory item not found"])

    model_config = {
        "json_schema_extra": {
            "example": {
                "code": "ITEM_NOT_FOUND",
                "message": "Inventory item with id 'ITEM-999' was not found.",
            }
        }
    }
