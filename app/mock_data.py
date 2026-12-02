"""
In-memory mock inventory data.
In a real service this would be replaced by a database query layer.
"""

from app.models import InventoryItem

# ---------------------------------------------------------------------------
# Sample inventory records
# ---------------------------------------------------------------------------
MOCK_INVENTORY: list[InventoryItem] = [
    InventoryItem(
        id="ITEM-001",
        name="MacBook Pro M4",
        category="Electronics",
        description="Apple MacBook Pro with M4 chip, 16 GB RAM, 512 GB SSD. Perfect for professionals.",
        price=1999.99,
        quantity=25,
        available=True,
    ),
    InventoryItem(
        id="ITEM-002",
        name="Sony WH-1000XM5 Headphones",
        category="Electronics",
        description="Industry-leading noise-cancelling over-ear wireless headphones with 30-hour battery life.",
        price=349.99,
        quantity=60,
        available=True,
    ),
    InventoryItem(
        id="ITEM-003",
        name="Ergonomic Office Chair",
        category="Furniture",
        description="High-back mesh ergonomic chair with lumbar support, adjustable armrests and seat height.",
        price=459.00,
        quantity=0,
        available=False,  # out of stock
    ),
    InventoryItem(
        id="ITEM-004",
        name="Python Crash Course (3rd Edition)",
        category="Books",
        description="A hands-on, project-based introduction to programming in Python by Eric Matthes.",
        price=35.99,
        quantity=200,
        available=True,
    ),
    InventoryItem(
        id="ITEM-005",
        name="Standing Desk (Electric, 60-inch)",
        category="Furniture",
        description="Electric height-adjustable standing desk with memory presets and cable management tray.",
        price=699.00,
        quantity=15,
        available=True,
    ),
    InventoryItem(
        id="ITEM-006",
        name="Logitech MX Master 3S Mouse",
        category="Electronics",
        description="Advanced wireless mouse with ultra-fast MagSpeed scrolling and 8K DPI sensor.",
        price=99.99,
        quantity=120,
        available=True,
    ),
    InventoryItem(
        id="ITEM-007",
        name="USB-C Hub 10-in-1",
        category="Accessories",
        description="10-in-1 USB-C docking station with 4K HDMI, USB-A 3.0, SD/microSD card readers and 100 W PD.",
        price=79.99,
        quantity=85,
        available=True,
    ),
]

# Build a lookup dictionary keyed by item ID for O(1) access
INVENTORY_BY_ID: dict[str, InventoryItem] = {item.id: item for item in MOCK_INVENTORY}
