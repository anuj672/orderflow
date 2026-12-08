
import os
import time
import socket
import logging

from contextlib import asynccontextmanager
from decimal import Decimal
from uuid import UUID

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

load_dotenv()

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("orderflow")

pool = ConnectionPool(
    kwargs={
        "host": os.getenv("DB_HOST", "localhost"),
        "port": int(os.getenv("DB_PORT", "5432")),
        "dbname": os.getenv("DB_NAME", "orderflow"),
        "user": os.getenv("DB_USER", "orderflow_admin"),
        "password": os.environ["DB_PASSWORD"],
        "connect_timeout": 5,
        "row_factory": dict_row,
        "options": "-c statement_timeout=5000"
    },
    min_size=2,
    max_size=10,
    timeout=5,
    open=False
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    pool.open()
    logger.info("Database connection pool started")
    try:
        yield
    finally:
        pool.close()


app = FastAPI(
    title="OrderFlow Claims API",
    version="1.0.0",
    lifespan=lifespan
)


class Claim(BaseModel):
    customer_id: str = Field(max_length=100)
    policy_number: str = Field(max_length=100)
    claim_type: str = Field(max_length=50)
    description: str = ""
    amount: Decimal = Field(ge=0, max_digits=12, decimal_places=2)


@app.middleware("http")
async def log_requests(request: Request, call_next):
    start = time.perf_counter()
    response = await call_next(request)

    duration = (time.perf_counter() - start) * 1000

    logger.info(
        "method=%s path=%s status=%s duration_ms=%.2f",
        request.method,
        request.url.path,
        response.status_code,
        duration
    )

    response.headers["X-Instance-ID"] = socket.gethostname()
    return response


@app.get("/health")
def health():
    return {
        "status": "healthy",
        "instance": socket.gethostname()
    }


@app.get("/ready")
def readiness():
    try:
        with pool.connection() as conn:
            conn.execute("SELECT 1")

        return {"status": "ready"}

    except Exception:
        logger.exception("Database readiness check failed")
        return JSONResponse(
            status_code=503,
            content={"status": "unavailable"}
        )


@app.get("/claims")
def get_claims():
    with pool.connection() as conn:
        return conn.execute(
            "SELECT * FROM claims "
            "ORDER BY created_at DESC LIMIT 100"
        ).fetchall()


@app.get("/claims/{claim_id}")
def get_claim(claim_id: UUID):
    with pool.connection() as conn:
        result = conn.execute(
            "SELECT * FROM claims WHERE claim_id = %s",
            (claim_id,)
        ).fetchone()

    if not result:
        raise HTTPException(
            status_code=404,
            detail="Claim not found"
        )

    return result


@app.post("/claims", status_code=201)
def create_claim(claim: Claim):
    with pool.connection() as conn:
        result = conn.execute(
            """
            INSERT INTO claims (
                customer_id,
                policy_number,
                claim_type,
                description,
                amount
            )
            VALUES (%s, %s, %s, %s, %s)
            RETURNING *
            """,
            (
                claim.customer_id,
                claim.policy_number,
                claim.claim_type,
                claim.description,
                claim.amount
            )
        ).fetchone()

    return result
