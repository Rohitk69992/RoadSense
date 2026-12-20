# Automated Test Execution Report

Generated: `2026-12-20T09:53:50+00:00`

| Metric | Value |
| --- | --- |
| Command | pytest tests/data_quality/test_quality_pipeline.py -v |
| Exit code | 0 |
| Passed | 19 |
| Failed | 0 |
| Skipped | 0 |
| Duration (s) | 4.8 |

## Test Suite Coverage

Covers path safety, deterministic IDs, image decode/blank/corrupt/EXIF, YOLO 5-field & 9-field polygon & VOC XML parsers, malformed inputs, cross-representation checks, non-silent box repair logging, negative semantics, exact & near-dup (incl. horizontal flip) detection, BKTree exact recall, leakage graph & external eval isolation, deterministic split proposal, letterbox/tiling math, checkpoint recovery, atomic writes, single-writer lock, and report reconciliation.
