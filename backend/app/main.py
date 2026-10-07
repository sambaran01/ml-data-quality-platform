"""HTTP application entry point."""

from fastapi import FastAPI

app = FastAPI(title="ML Data Quality Gate")


@app.get("/health")
def health() -> dict[str, str]:
    """Report that the API process is ready to serve requests."""
    return {"status": "healthy"}
