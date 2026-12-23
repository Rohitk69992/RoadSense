# 20 — Caching and Performance

- **Model caching:** `vision.Runtime` caches one immutable warmed `onnxruntime.InferenceSession` in memory keyed by `(model_id, file_mtime_ns)` with bounded threading (`intra_op_num_threads=2`, `inter_op_num_threads=1`).
- **Database pooling:** `psycopg_pool.ConnectionPool(min_size=1, max_size=8, max_waiting=16, timeout=4)` with `statement_timeout=8000`, `lock_timeout=3000`, and `UTC` session timezone.
- **No Redis required:** Single-host local workload executes `sessions` count queries in `p50 0.31 ms` and `overview` in `p50 17.59 ms`; introducing Redis would add unjustified operational complexity.
- **Measured benchmarks:** See `31_PERFORMANCE_BENCHMARKS.csv` (real uncontended CPU/PG measurements from `verify.py --model --benchmark`).
