# Inventory Service

FastAPI service that owns stock per warehouse, checks availability, reserves inventory for orders (including multi-line orders), and records Kafka-shaped facts in a Postgres **outbox** table. The **Order** service calls this API over REST.

The HTTP contract is defined in [`open-api-specs.yaml`](open-api-specs.yaml). Interactive docs are served at `/docs` when the app is running.

---

## Technology stack

| Layer | Technology |
|-------|------------|
| Language | Python **3.12** (required) |
| Framework | FastAPI 0.115 |
| ASGI server | Uvicorn |
| Validation | Pydantic v2 |
| Database | Neon Postgres via SQLAlchemy + psycopg 3 |
| Testing | pytest + FastAPI `TestClient` |
| Container | Docker multi-stage image + Docker Compose |

---

## Project structure

```
nSahilDevli-Inventory-Service/
├── app/
│   ├── main.py              # FastAPI app, health, router wiring
│   ├── db.py                # Neon engine and session
│   ├── models.py            # SQLAlchemy tables
│   ├── schemas.py           # Request/response Pydantic models
│   ├── service.py           # Domain logic (atomic batches)
│   ├── events.py            # Outbox writes (inventory.stock.*)
│   ├── errors.py            # Problem + 422 handler
│   └── routers/             # /api/v1/warehouses|inventory|reservations
├── tests/                   # API tests + assertions helpers
├── open-api-specs.yaml      # OpenAPI 3.1 contract
├── requirements.txt
├── Dockerfile
├── docker-compose.yml
├── .env.example
└── README.md
```

---

## Prerequisites

- **Python 3.12** — Python 3.13+ or 3.14 may fail to install pinned `pydantic` wheels locally.
- A **Neon** Postgres database and connection string (pooler URL with `sslmode=require` is fine).
- **Docker** and **Docker Compose** (optional, for containerized run/deploy).

---

## Configuration

1. Copy the environment template:

   ```bash
   cp .env.example .env
   ```

2. Set your Neon URL in `.env` (never commit `.env`; it is gitignored):

   ```bash
   NEON_DB_CONNECTION_STRING=postgresql://USER:PASSWORD@HOST/neondb?sslmode=require
   ```

3. Configure Kafka connectivity in `.env`:

  ```bash
  KAFKA_BOOTSTRAP_SERVERS=localhost:9092
  KAFKA_STOCK_TOPIC=inventory.stock.events
  KAFKA_LOW_STOCK_TOPIC=inventory.stock.low
  KAFKA_CONSUMER_GROUP_ID=inventory-service
  KAFKA_OUTBOX_BATCH_SIZE=100
  KAFKA_OUTBOX_POLL_INTERVAL_SECONDS=1.0
  ```

3. On first startup the service runs `create_all` and creates:

  - `warehouses`, `stock_positions`, `reservations`, `reservation_lines`, `inventory_events`

### Kafka topics

Create topics (example uses a local Kafka container name `kafka`):

```bash
docker exec -it kafka kafka-topics --bootstrap-server localhost:9092 --create --if-not-exists --topic inventory.stock.events --partitions 3 --replication-factor 1
docker exec -it kafka kafka-topics --bootstrap-server localhost:9092 --create --if-not-exists --topic inventory.stock.low --partitions 3 --replication-factor 1
```

`inventory.stock.events` carries created/updated/adjusted/reserved/released/deducted events.
`inventory.stock.low` carries low-stock transition events.

The app rewrites `postgresql://` to `postgresql+psycopg://` for the psycopg 3 driver.

---

## Run locally

From the service directory:

```bash
cd nSahilDevli-Inventory-Service

python3.12 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate

pip install -r requirements.txt
```

### Development (auto-reload)

```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8001
```

### Production-style (no reload)

```bash
uvicorn app.main:app --host 0.0.0.0 --port 8001 --workers 1
```

### Run the outbox publisher

The API writes events to Postgres outbox rows in the same DB transaction as inventory changes.
Run the publisher loop as a separate process:

```bash
python -m app.kafka.run_outbox_publisher
```

This process reads unpublished rows, publishes to Kafka, and marks them as published only after Kafka confirms delivery.

| URL | Purpose |
|-----|---------|
| http://localhost:8001 | API base (`/api/v1/...`) |
| http://localhost:8001/docs | Swagger UI |
| http://localhost:8001/redoc | ReDoc |
| http://localhost:8001/openapi.json | Generated OpenAPI |
| http://localhost:8001/health | Liveness (`{"status":"ok"}`) |

### Smoke check

```bash
curl -s http://localhost:8001/health
curl -s -X POST http://localhost:8001/api/v1/warehouses \
  -H 'Content-Type: application/json' \
  -d '{"warehouses":[{"warehouseId":"WH-01","name":"East"}]}'
```

---

## Testing

Tests exercise the **real Neon database** through HTTP. Each test runs inside a **transaction that rolls back** at the end, so data created in tests does not accumulate in Neon.

### Run the full suite

```bash
source .venv/bin/activate
pytest tests/ -v
```

### Run a single module

```bash
pytest tests/test_reservations.py -v
```

### What gets validated

| Helper | Location | Checks |
|--------|----------|--------|
| `assert_json_response` | `tests/assertions.py` | HTTP status, JSON content-type, Pydantic schema |
| `assert_problem` | `tests/assertions.py` | 404/409/422 Problem body |
| `events_for` | `tests/assertions.py` | Rows in `inventory_events` (outbox) |

| Test file | Coverage |
|-----------|----------|
| `test_health.py` | `/health` |
| `test_warehouses.py` | Create, duplicate 409, delete blocked by stock |
| `test_inventory.py` | Positions, list, delete when non-empty |
| `test_availability.py` | Single GET + basket POST |
| `test_adjustments.py` | Receipt, conflict when below `reserved` |
| `test_reservations.py` | Reserve, idempotency, release, commit, 20-line order |
| `test_events.py` | Outbox payload shape |

If `NEON_DB_CONNECTION_STRING` is missing, the suite **skips at collection** with a clear message.

---

## Build (Docker image)

Build from the service root:

```bash
docker build -t inventory-service:latest .
```

The image:

- Uses **Python 3.12-slim**, multi-stage install of dependencies
- Runs as non-root user `appuser`
- Exposes port **8001**
- Defines a `HEALTHCHECK` on `GET /health`

---

## Deploy

### Docker Compose (recommended for local / single-host)

Compose builds the image, loads `.env`, and maps port 8001:

```bash
docker compose up -d --build
```

Verify:

```bash
docker compose ps
docker compose logs -f inventory-service
curl -s http://localhost:8001/health
```

Stop:

```bash
docker compose down
```

### Plain `docker run`

After `docker build`, pass the Neon URL at runtime (do not bake secrets into the image):

```bash
docker run -d \
  --name inventory-service \
  -p 8001:8001 \
  --env-file .env \
  inventory-service:latest
```

### Deploying to a host or cloud

Typical steps:

1. Build and push `inventory-service:latest` to your registry.
2. Run the container with **`NEON_DB_CONNECTION_STRING`** set in the platform’s secret store (same variable name as local).
3. Expose **8001** (or put a reverse proxy in front and target the container port).
4. Point load balancer health checks at **`GET /health`** on that port.
5. Ensure Neon allows connections from the deployment network (Neon IP allowlist or public access with TLS).

Kafka broker access is required for the outbox publisher process. If Kafka is unavailable, the API still accepts writes and stores events in `inventory_events`; publisher retries with backoff.

---

## Consuming Inventory events from other services

- Subscribe to `inventory.stock.events` for core stock and reservation facts.
- Subscribe to `inventory.stock.low` for threshold transitions.
- Use `eventId` for de-duplication in consumers (at-least-once delivery).
- Do not assume ordering across different keys.

Quick verification command:

```bash
docker exec -it kafka kafka-console-consumer --bootstrap-server localhost:9092 --topic inventory.stock.events --from-beginning
```

---

## API overview

All routes are under **`/api/v1`**. Batches support 1–100 items unless noted.

| Area | Methods | Notes |
|------|---------|--------|
| Warehouses | `POST`, `GET`, `PUT`, `DELETE` | Batch create/rename/delete |
| Inventory | `POST`, `GET`, `PUT`, `DELETE` | Positions; PUT changes `reorderPoint` only |
| Availability | `GET`, `POST .../availability` | Basket check for multi-item orders |
| Adjustments | `POST .../adjustments` | Signed `delta` + `reason` |
| Reservations | `POST`, `DELETE`, `POST .../commit` | `Idempotency-Key` on create |

Example: reserve stock for an order line:

```bash
curl -s -X POST http://localhost:8001/api/v1/reservations \
  -H 'Content-Type: application/json' \
  -H 'Idempotency-Key: order-8841-reserve' \
  -d '{
    "orderId": "ORD-8841",
    "lines": [
      {"productId": "PROD-101", "warehouseId": "WH-01", "quantity": 2}
    ]
  }'
```

---

## Troubleshooting

| Issue | What to do |
|-------|------------|
| `NEON_DB_CONNECTION_STRING is not set` | Create `.env` from `.env.example` and set the variable |
| `ModuleNotFoundError: psycopg2` | Use the provided `app/db.py` URL rewrite; reinstall `requirements.txt` |
| pydantic build errors on install | Recreate venv with **`python3.12`**, not 3.14 |
| Tests skip immediately | Ensure `.env` exists and pytest is run from this directory |
| Port already in use | Change host mapping in compose or run uvicorn on another port |

---

## Security notes

- Keep **`.env`** out of version control; use platform secrets in production.
- The connection string grants full DB access to this service schema—rotate credentials if leaked.
- Order → Inventory calls are assumed **internal**; add auth at the gateway if exposing publicly.