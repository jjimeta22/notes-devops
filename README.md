# Notes API

A small notes service (Python, Flask) used to demonstrate a delivery pipeline.

| Phase | Tool |
|---|---|
| Packaging | Docker and Docker Compose |
| Deployment (CI/CD) | GitHub Actions |
| Monitoring | Prometheus and Grafana |
| Logging (bonus) | Grafana Loki, with Grafana Alloy as the log collector |

## Endpoints

| Method | Path | Description |
|---|---|---|
| GET | `/health` | Application status |
| GET | `/notes` | List notes |
| POST | `/notes` | Create a note: `{"title": "...", "body": "..."}` |
| DELETE | `/notes/<id>` | Delete a note |

`/metrics` is also exposed for Prometheus. A note titled `crash` raises a deliberate
error, to demonstrate error logs and alerts. Notes are kept in memory.

## Architecture

```mermaid
flowchart LR
    Dev[Developer] -->|git push| GH[GitHub]
    GH --> CI[GitHub Actions: build, test, package]
    CI -->|image| GHCR[Container Registry]
    User[Traffic script] -->|HTTP| App[Notes API]
    Prom[Prometheus] -->|scrapes /metrics| App
    App -->|JSON logs on stdout| Docker[Docker]
    Alloy[Grafana Alloy] -->|reads| Docker
    Alloy -->|pushes| Loki
    Grafana -->|queries| Prom
    Grafana -->|queries| Loki
```

## Run it

Requires Docker with Compose.

```bash
cp .env.example .env              # then put your name and student ID in .env
docker compose up -d --build
python3 scripts/traffic.py        # generate requests, warnings and errors
```

| Service | URL |
|---|---|
| App | http://localhost:8000/health |
| Prometheus | http://localhost:9090 |
| Grafana (admin / admin) | http://localhost:3000 |

In Grafana, open **Dashboards → Notes App**. The alert is under **Alerting → Alert rules**.

To search logs, open **Explore**, choose **Loki**, and try:

```
{service="app"}
{service="app", level="error"}
{service="app"} |= "note created"
```

Stop everything with `docker compose down`.

## Tests

```bash
pip install -r requirements-dev.txt
pytest
```

## Pipeline

`.github/workflows/ci.yml` runs build, test and package on pushes to `main` and on
pull requests. On `main`, the image is also pushed to GitHub Container Registry.
