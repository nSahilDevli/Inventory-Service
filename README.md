# Inventory Management Service

A lightweight **Inventory Management REST API** built with **FastAPI** and **Python**.  
Designed for demo and learning purposes — no external database required; data lives in memory.

---

## Technology Stack

| Layer | Technology |
|---|---|
| Language | Python 3.12 |
| Framework | FastAPI 0.115 |
| ASGI Server | Uvicorn |
| Validation | Pydantic v2 |
| Testing | pytest + FastAPI TestClient (httpx) |
| Container | Docker + Docker Compose |
| API Spec | OpenAPI 3.0 |

---

## Project Structure

```
inventory-service/
├── app/
│   ├── __init__.py      # Package marker
│   ├── main.py          # FastAPI app & route handlers
│   ├── models.py        # Pydantic models (InventoryItem, ErrorResponse)
│   └── mock_data.py     # In-memory sample records
├── tests/
│   ├── __init__.py
│   └── test_inventory.py  # pytest test suite
├── Dockerfile           # Multi-stage, non-root production image
├── docker-compose.yml   # One-command service startup
├── .dockerignore
├── .gitignore
├── requirements.txt
└── README.md
```

---

## API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/api/v1/inventory` | List all inventory items |
| `GET` | `/api/v1/inventory/{item_id}` | Get a single item by ID |
| `GET` | `/health` | Service health check |
| `GET` | `/docs` | Swagger UI |
| `GET` | `/openapi.json` | Raw OpenAPI 3.0 specification |

### Sample `curl` commands

```bash
# List all items
curl http://localhost:8000/api/v1/inventory

# Get a specific item
curl http://localhost:8000/api/v1/inventory/ITEM-001

# Trigger a 404
curl http://localhost:8000/api/v1/inventory/ITEM-999

# Health check
curl http://localhost:8000/health
```

---

## Running Locally (without Docker)

**Prerequisites:** Python 3.12+

```bash
# 1. Navigate into the project directory
cd inventory-service

# 2. Create and activate a virtual environment
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Start the development server
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

The service is now available at **http://localhost:8000**.

---

## Running with Docker

```bash
# Build the image
docker build -t inventory-service:latest .

# Run the container
docker run -d \
  --name inventory-service \
  -p 8000:8000 \
  inventory-service:latest

# View logs
docker logs -f inventory-service

# Stop and remove
docker stop inventory-service && docker rm inventory-service
```

---

## Running with Docker Compose

```bash
# Start (build + run in background)
docker compose up -d --build

# View logs
docker compose logs -f

# Stop and remove containers
docker compose down

# Stop, remove containers AND the image
docker compose down --rmi all
```

---

## Swagger UI & OpenAPI Spec

| Resource | URL |
|----------|-----|
| Swagger UI | http://localhost:8000/docs |
| OpenAPI JSON | http://localhost:8000/openapi.json |

---

## Running Tests

```bash
# From the inventory-service/ directory (with venv active)
pytest tests/ -v
```

---

## Sample Inventory Data

The service ships with **7 pre-loaded items**:

| ID | Name | Category | Price | In Stock |
|----|------|----------|-------|----------|
| ITEM-001 | MacBook Pro M4 | Electronics | $1,999.99 | ✅ |
| ITEM-002 | Sony WH-1000XM5 Headphones | Electronics | $349.99 | ✅ |
| ITEM-003 | Ergonomic Office Chair | Furniture | $459.00 | ❌ |
| ITEM-004 | Python Crash Course (3rd Ed.) | Books | $35.99 | ✅ |
| ITEM-005 | Standing Desk (Electric, 60-inch) | Furniture | $699.00 | ✅ |
| ITEM-006 | Logitech MX Master 3S Mouse | Electronics | $99.99 | ✅ |
| ITEM-007 | USB-C Hub 10-in-1 | Accessories | $79.99 | ✅ |

---

## Docker Details

| Property | Value |
|----------|-------|
| Image name | `inventory-service:latest` |
| Exposed port | `8000` |
| Base image | `python:3.12-slim` |
| Run as non-root | ✅ (`appuser`) |
| Health check | `GET /health` every 30 s |
