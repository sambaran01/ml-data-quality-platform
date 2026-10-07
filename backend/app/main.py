"""HTTP application entry point."""

from fastapi import FastAPI

from app.api.contracts import router as contracts_router
from app.api.datasets import router as datasets_router

app = FastAPI(title="ML Data Quality Gate")
app.include_router(datasets_router)
app.include_router(contracts_router)


@app.get("/health")
def health() -> dict[str, str]:
    """Report that the API process is ready to serve requests."""
    return {"status": "healthy"}
