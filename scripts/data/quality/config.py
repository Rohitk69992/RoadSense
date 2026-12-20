"""Configuration loading, validation, deterministic IDs, and path safety utilities."""
from __future__ import annotations

import hashlib
import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_CONFIG_PATH = REPO_ROOT / "configs" / "dataset_quality.yaml"

IMAGE_EXTENSIONS = frozenset({".jpg", ".jpeg", ".png", ".bmp", ".tif", ".tiff", ".webp"})
REQUIRED_TOP_KEYS = (
    "schema_version",
    "random_seed",
    "paths",
    "resources",
    "sources",
    "image_quality",
    "annotation_validation",
    "duplicates",
    "object_analysis",
    "visualization",
    "split_proposal",
)
REQUIRED_SOURCE_KEYS = (
    "name",
    "version",
    "role",
    "directory",
    "expected_images",
    "annotation_format",
    "license",
    "class_map",
)


class ConfigError(ValueError):
    """Raised when dataset_quality.yaml is invalid or unsafe."""


def safe_resolve_under(base: Path, rel: str | Path) -> Path:
    """Resolve a relative path under base, rejecting traversal or absolute escapes."""
    rel_path = Path(rel)
    if rel_path.is_absolute():
        raise ConfigError(f"Expected relative path, got absolute path: {rel!r}")
    base_resolved = base.resolve()
    candidate = (base_resolved / rel_path).resolve()
    if not candidate.is_relative_to(base_resolved):
        raise ConfigError(f"Path escapes allowed root {base_resolved}: {rel!r}")
    return candidate


def rel_posix(path: Path, root: Path = REPO_ROOT) -> str:
    """Return a normalized repository-relative POSIX path string."""
    return path.resolve().relative_to(root.resolve()).as_posix()


def stable_sample_id(dataset_id: str, relative_image_path: str) -> str:
    """Deterministic cross-platform sample identifier derived from source + rel path."""
    norm = relative_image_path.replace("\\", "/")
    digest = hashlib.sha256(f"{dataset_id}::{norm}".encode("utf-8")).hexdigest()[:12]
    return f"{dataset_id}_{digest}"


def canonical_json_hash(obj: Any) -> str:
    """Compute SHA-256 of canonical sorted JSON representation."""
    payload = json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def load_config(config_path: Path | None = None, repo_root: Path | None = None) -> dict[str, Any]:
    """Load and validate dataset quality YAML configuration."""
    root = (repo_root or REPO_ROOT).resolve()
    cfg_path = (config_path or (root / "configs" / "dataset_quality.yaml")).resolve()
    if not cfg_path.is_file():
        raise ConfigError(f"Configuration file not found: {cfg_path}")
    raw = yaml.safe_load(cfg_path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ConfigError("Configuration root must be a mapping")
    for key in REQUIRED_TOP_KEYS:
        if key not in raw:
            raise ConfigError(f"Missing required config key: {key}")
    if not isinstance(raw["sources"], dict) or not raw["sources"]:
        raise ConfigError("sources must be a non-empty mapping")
    for sid, scfg in raw["sources"].items():
        for req in REQUIRED_SOURCE_KEYS:
            if req not in scfg:
                raise ConfigError(f"Source {sid} missing required key: {req}")
        if scfg["role"] not in ("primary_development", "external_evaluation"):
            raise ConfigError(f"Source {sid} has invalid role: {scfg['role']}")
        # Validate relative path safety
        safe_resolve_under(root, scfg["directory"])
    for pkey, pval in raw["paths"].items():
        safe_resolve_under(root, pval)
    if raw["resources"]["max_workers_4k"] < 1 or raw["resources"]["max_workers_standard"] < 1:
        raise ConfigError("Worker counts must be >= 1")
    return raw


@dataclass(frozen=True)
class RuntimePaths:
    """Resolved runtime directory paths."""

    repo_root: Path
    data_root: Path
    quality_root: Path
    manifests_dir: Path
    fingerprints_dir: Path
    review_dir: Path
    cache_dir: Path
    quarantine_dir: Path
    checkpoints_dir: Path
    logs_dir: Path
    reports_dir: Path

    @classmethod
    def from_config(cls, cfg: dict[str, Any], repo_root: Path = REPO_ROOT) -> "RuntimePaths":
        p = cfg["paths"]
        return cls(
            repo_root=repo_root.resolve(),
            data_root=safe_resolve_under(repo_root, p["data_root"]),
            quality_root=safe_resolve_under(repo_root, p["quality_root"]),
            manifests_dir=safe_resolve_under(repo_root, p["manifests_dir"]),
            fingerprints_dir=safe_resolve_under(repo_root, p["fingerprints_dir"]),
            review_dir=safe_resolve_under(repo_root, p["review_dir"]),
            cache_dir=safe_resolve_under(repo_root, p["cache_dir"]),
            quarantine_dir=safe_resolve_under(repo_root, p["quarantine_dir"]),
            checkpoints_dir=safe_resolve_under(repo_root, p["checkpoints_dir"]),
            logs_dir=safe_resolve_under(repo_root, p["logs_dir"]),
            reports_dir=safe_resolve_under(repo_root, p["reports_dir"]),
        )

    def ensure_dirs(self) -> None:
        for d in (
            self.quality_root,
            self.manifests_dir,
            self.fingerprints_dir,
            self.review_dir,
            self.cache_dir,
            self.quarantine_dir,
            self.checkpoints_dir,
            self.logs_dir,
            self.reports_dir,
        ):
            d.mkdir(parents=True, exist_ok=True)


def check_free_disk(path: Path, min_bytes: int) -> tuple[bool, int]:
    """Return (has_enough_space, free_bytes) on the filesystem containing path."""
    import shutil

    target = path if path.exists() else path.parent
    while not target.exists() and target != target.parent:
        target = target.parent
    usage = shutil.disk_usage(target)
    return usage.free >= min_bytes, usage.free
