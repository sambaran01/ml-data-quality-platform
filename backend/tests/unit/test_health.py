import asyncio

from app.main import app
from httpx import ASGITransport, AsyncClient


def test_health_returns_healthy_status() -> None:
    async def request_health() -> tuple[int, dict[str, str], str]:
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://testserver") as client:
            response = await client.get(
                "/health", headers={"X-Request-ID": "12627a5a-1431-474f-a9ac-b81001540ae4"}
            )
        return response.status_code, response.json(), response.headers["x-request-id"]

    status_code, payload, request_id = asyncio.run(request_health())

    assert status_code == 200
    assert payload == {"status": "healthy"}
    assert request_id == "12627a5a-1431-474f-a9ac-b81001540ae4"
