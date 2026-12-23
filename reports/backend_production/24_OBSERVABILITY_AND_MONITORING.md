# 24 — Observability and Monitoring

- **Structured logs:** JSON entries with UUID `X-Request-ID`, HTTP method, status code, and measured latency (`ms`). Exception logs record only `{request, error: type(exc).__name__}`.
- **Health probes:**
  - `GET /health/live`: verifies event loop is active.
  - `GET /health/ready`: runs real DB query for deployed model + ONNX `runtime.ready()` + fresh worker heartbeat (`<= 30 s`); returns `503` when degraded.
- **Owner telemetry (`GET /api/v1/owner`):** CPU %, RSS, available memory, free disk, `nvidia-smi` GPU utilization/memory (read-only), DB connection pool stats, request count/RPS/error count/median ms (bounded `deque(maxlen=2048)`), active sessions, job counts by status/error, worker heartbeats, audit tail, and real PostgreSQL `percentile_cont([0.5, 0.95, 0.99])` inference latency per model & kind.
- **Deferred:** OpenTelemetry OTLP export / Prometheus scraping can be added when multi-host deployment justifies external collectors.
