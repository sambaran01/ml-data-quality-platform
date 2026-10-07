def test_metrics_endpoint_exposes_http_and_database_metrics(api_client):
    api_client.get("/health")

    response = api_client.get("/metrics")

    assert response.status_code == 200
    assert "datagate_http_requests_total" in response.text
    assert 'path="/health"' in response.text
    assert "datagate_http_request_duration_seconds_bucket" in response.text
    assert "datagate_quality_runs_total" in response.text
    assert "datagate_quality_failures_total" in response.text
    assert "datagate_worker_processing_seconds_bucket" in response.text
    assert "datagate_outbox_queue_depth" in response.text
    assert "datagate_open_incidents" in response.text
