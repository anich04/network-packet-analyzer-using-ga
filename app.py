from __future__ import annotations

from flask import Flask, jsonify, request
from flask_cors import CORS

from network_capture_optimizer.service import OptimizationService


def create_app(service: OptimizationService | None = None) -> Flask:
    app = Flask(__name__, static_folder="static", static_url_path="")
    CORS(app, resources={r"/*": {"origins": "*"}})
    app.config["OPTIMIZATION_SERVICE"] = service or OptimizationService()

    @app.get("/")
    def index() -> object:
        return app.send_static_file("index.html")

    @app.get("/health")
    def health() -> object:
        optimizer_service: OptimizationService = app.config["OPTIMIZATION_SERVICE"]
        return jsonify(optimizer_service.get_health())

    @app.post("/start")
    def start() -> object:
        optimizer_service: OptimizationService = app.config["OPTIMIZATION_SERVICE"]
        payload = request.get_json(silent=True) or {}
        try:
            response = optimizer_service.start(payload)
            return jsonify(response), 202
        except RuntimeError as exc:
            return jsonify({"status": "running", "error": str(exc)}), 409
        except ValueError as exc:
            return jsonify({"status": "invalid", "error": str(exc)}), 400

    @app.get("/results")
    def results() -> object:
        optimizer_service: OptimizationService = app.config["OPTIMIZATION_SERVICE"]
        return jsonify(optimizer_service.get_results())

    @app.get("/fitness")
    def fitness() -> object:
        optimizer_service: OptimizationService = app.config["OPTIMIZATION_SERVICE"]
        return jsonify(optimizer_service.get_fitness())

    return app


app = create_app()


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=False, use_reloader=False)
