# Genetic Algorithm-Based Network Traffic Capture Optimization System

This project is an end-to-end prototype that learns packet capture strategies with a Genetic Algorithm instead of relying on static protocol and port filters. It includes a Flask backend, a browser-based dashboard, offline PCAP support, optional live capture, and a REST API designed for local or ngrok-exposed deployment.

## What it does

- Optimizes capture strategies over `protocol`, `port_min`, `port_max`, and `sampling_rate`
- Evaluates strategies against real or synthetic traffic using:
  - packet count
  - flow count
  - protocol diversity
  - port entropy
  - total bytes captured
- Balances data usefulness against resource cost with a weighted multi-objective fitness score
- Exposes results through a modern dashboard and REST endpoints

## Architecture

### Backend

- `app.py`: Flask app and REST routes
- `network_capture_optimizer/traffic.py`: offline PCAP loading, optional live sniffing, demo traffic generation
- `network_capture_optimizer/features.py`: strategy filtering, feature extraction, and fitness scoring
- `network_capture_optimizer/genetic.py`: GA initialization, selection, crossover, mutation, and evolution loop
- `network_capture_optimizer/service.py`: background run orchestration and state management

### Frontend

- `static/index.html`
- `static/styles.css`
- `static/app.js`

The dashboard is served directly by Flask for a zero-build local workflow. It also supports a configurable API base URL so a separate cloud frontend can call the same backend over an ngrok HTTPS tunnel.

## REST API

### `POST /start`

Starts a background optimization run.

Example payload:

```json
{
  "mode": "offline",
  "pcap_path": "C:\\captures\\sample.pcap",
  "packet_limit": 900,
  "generations": 18,
  "population_size": 24,
  "elite_count": 3,
  "mutation_rate": 0.22
}
```

Notes:

- `mode` can be `offline` or `live`
- if `pcap_path` is omitted in `offline` mode, the backend uses generated demo traffic
- `interface` and `timeout` are used in `live` mode

### `GET /results`

Returns the current run status plus the best strategy and metrics found so far.

### `GET /fitness`

Returns per-generation best and average fitness values for charting.

### `GET /health`

Returns backend health and optimizer status.

## Local run

```powershell
python -m pip install -r requirements.txt
python app.py
```

Open [http://127.0.0.1:5000](http://127.0.0.1:5000).

## ngrok integration

Expose the Flask backend:

```powershell
ngrok http 5000
```

Use the generated HTTPS URL as the dashboard API base URL. This is the same URL a Lovable-hosted frontend would call.

## Live capture notes

Live mode depends on local interface permissions. On many systems, packet sniffing requires elevated privileges. If live capture is blocked, use offline mode with a PCAP file or the built-in demo dataset.

## Testing

```powershell
python -m pytest
```

## Academic framing

This implementation is suitable for:

- final-year project demos
- research prototypes
- cybersecurity visualization demos

It demonstrates adaptive traffic selection with an interpretable chromosome and a measurable evolutionary search loop, while staying simple enough to extend with streaming capture, anomaly scoring, IDS integration, or WebSocket updates later.
