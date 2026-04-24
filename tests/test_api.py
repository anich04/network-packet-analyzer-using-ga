import time

from app import create_app
from network_capture_optimizer.service import OptimizationService


def _wait_for_completion(client, timeout_seconds: float = 4.0) -> dict[str, object]:
    deadline = time.time() + timeout_seconds
    while time.time() < deadline:
        payload = client.get("/results").get_json()
        if payload["status"] != "running":
            return payload
        time.sleep(0.05)
    raise AssertionError("Timed out waiting for optimization run to complete.")


def test_health_endpoint_reports_ok() -> None:
    app = create_app(OptimizationService())
    app.testing = True
    client = app.test_client()

    response = client.get("/health")
    payload = response.get_json()

    assert response.status_code == 200
    assert payload["status"] == "ok"


def test_dashboard_assets_are_served() -> None:
    app = create_app(OptimizationService())
    app.testing = True
    client = app.test_client()

    root_response = client.get("/")
    css_response = client.get("/styles.css")
    js_response = client.get("/app.js")

    assert root_response.status_code == 200
    assert b"GA Network Capture Optimizer" in root_response.data
    assert css_response.status_code == 200
    assert js_response.status_code == 200


def test_start_endpoint_runs_optimization_to_completion() -> None:
    app = create_app(OptimizationService())
    app.testing = True
    client = app.test_client()

    start_response = client.post(
        "/start",
        json={
            "mode": "offline",
            "packet_limit": 180,
            "generations": 3,
            "population_size": 8,
            "elite_count": 2,
            "mutation_rate": 0.2,
        },
    )
    assert start_response.status_code == 202

    result_payload = _wait_for_completion(client)
    fitness_payload = client.get("/fitness").get_json()

    assert result_payload["status"] == "completed"
    assert result_payload["best_strategy"]["protocol"] in {"TCP", "UDP", "BOTH"}
    assert result_payload["best_metrics"]["packet_count"] > 0
    assert len(fitness_payload["history"]) == 3
