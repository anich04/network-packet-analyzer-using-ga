from __future__ import annotations

from datetime import UTC, datetime
from threading import Lock, Thread
from uuid import uuid4

from network_capture_optimizer.genetic import GeneticAlgorithmConfig, run_genetic_algorithm
from network_capture_optimizer.models import FeatureMetrics, GenerationRecord, StrategyEvaluation
from network_capture_optimizer.traffic import capture_live_packets, load_offline_packets


class OptimizationService:
    def __init__(self) -> None:
        self._lock = Lock()
        self._state: dict[str, object] = {
            "status": "idle",
            "run_id": None,
            "mode": None,
            "source": None,
            "started_at": None,
            "completed_at": None,
            "error": None,
            "best_evaluation": None,
            "baseline_metrics": None,
            "history": [],
            "config": None,
        }

    def start(self, payload: dict[str, object]) -> dict[str, object]:
        with self._lock:
            if self._state["status"] == "running":
                raise RuntimeError("An optimization run is already in progress.")

            mode = str(payload.get("mode", "offline")).lower()
            if mode not in {"offline", "live"}:
                raise ValueError("mode must be 'offline' or 'live'")

            run_id = str(uuid4())
            started_at = datetime.now(UTC).isoformat()
            self._state = {
                "status": "running",
                "run_id": run_id,
                "mode": mode,
                "source": None,
                "started_at": started_at,
                "completed_at": None,
                "error": None,
                "best_evaluation": None,
                "baseline_metrics": None,
                "history": [],
                "config": payload,
            }

        worker = Thread(target=self._execute_run, args=(run_id, payload), daemon=True)
        worker.start()
        return {"status": "running", "run_id": run_id, "started_at": started_at}

    def _update_progress(
        self,
        run_id: str,
        generation: GenerationRecord,
        best_evaluation: StrategyEvaluation,
    ) -> None:
        with self._lock:
            if self._state["run_id"] != run_id:
                return
            history = list(self._state["history"])
            history.append(generation)
            self._state["history"] = history
            self._state["best_evaluation"] = best_evaluation

    def _complete_run(
        self,
        run_id: str,
        *,
        source: dict[str, str] | None = None,
        baseline_metrics: FeatureMetrics | None = None,
        best_evaluation: StrategyEvaluation | None = None,
        error: str | None = None,
    ) -> None:
        with self._lock:
            if self._state["run_id"] != run_id:
                return
            self._state["status"] = "failed" if error else "completed"
            self._state["source"] = source or self._state["source"]
            self._state["baseline_metrics"] = baseline_metrics or self._state["baseline_metrics"]
            self._state["best_evaluation"] = best_evaluation or self._state["best_evaluation"]
            self._state["error"] = error
            self._state["completed_at"] = datetime.now(UTC).isoformat()

    def _execute_run(self, run_id: str, payload: dict[str, object]) -> None:
        mode = str(payload.get("mode", "offline")).lower()
        packet_limit = max(40, int(payload.get("packet_limit", 900)))
        timeout = max(1, int(payload.get("timeout", 8)))

        try:
            if mode == "live":
                packets, source = capture_live_packets(
                    interface=payload.get("interface") or None,
                    packet_limit=packet_limit,
                    timeout=timeout,
                )
            else:
                packets, source = load_offline_packets(
                    pcap_path=payload.get("pcap_path") or None,
                    packet_limit=packet_limit,
                )

            config = GeneticAlgorithmConfig.from_payload(payload)
            best_evaluation, history, baseline = run_genetic_algorithm(
                packets,
                config,
                progress_callback=lambda generation, best: self._update_progress(run_id, generation, best),
            )
            if not history:
                raise RuntimeError("Optimization history is empty.")
            self._complete_run(
                run_id,
                source=source,
                baseline_metrics=baseline,
                best_evaluation=best_evaluation,
            )
        except Exception as exc:  # pragma: no cover - exercised via API tests
            self._complete_run(run_id, error=str(exc))

    def _serialize_result(self) -> dict[str, object]:
        best_evaluation = self._state["best_evaluation"]
        baseline_metrics = self._state["baseline_metrics"]
        history = self._state["history"]
        return {
            "status": self._state["status"],
            "run_id": self._state["run_id"],
            "mode": self._state["mode"],
            "source": self._state["source"],
            "started_at": self._state["started_at"],
            "completed_at": self._state["completed_at"],
            "error": self._state["error"],
            "best_strategy": best_evaluation.strategy.to_dict() if best_evaluation else None,
            "best_metrics": best_evaluation.metrics.to_dict() if best_evaluation else None,
            "best_fitness": round(best_evaluation.fitness, 6) if best_evaluation else None,
            "normalized_scores": best_evaluation.normalized_scores if best_evaluation else None,
            "baseline_metrics": baseline_metrics.to_dict() if baseline_metrics else None,
            "generations_completed": len(history),
            "fitness_history_available": bool(history),
            "config": self._state["config"],
        }

    def get_results(self) -> dict[str, object]:
        with self._lock:
            return self._serialize_result()

    def get_fitness(self) -> dict[str, object]:
        with self._lock:
            history = [item.to_dict() for item in self._state["history"]]
            return {
                "status": self._state["status"],
                "run_id": self._state["run_id"],
                "history": history,
            }

    def get_health(self) -> dict[str, object]:
        with self._lock:
            return {
                "status": "ok",
                "optimizer_status": self._state["status"],
                "active_run_id": self._state["run_id"],
            }
