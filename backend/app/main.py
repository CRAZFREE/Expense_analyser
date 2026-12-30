"""Local application entry point."""
from fastapi import FastAPI

app = FastAPI(title="Expense Analyser", version="0.1.0")


@app.get("/api/v1/health")
def health() -> dict[str, str]:
    """Return service liveness without exposing financial data."""
    return {"status": "ok"}
