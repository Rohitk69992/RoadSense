import csv
import hashlib
import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from psycopg import connect
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from core import cfg
from vision import Yolo


def snapshot(c, registry):
    for row in csv.DictReader(registry.open(encoding="utf-8-sig")):
        fields = [
            "dataset_version",
            "dataset_fingerprint",
            "git_commit",
            "image_resolution",
            "training_mode",
            "epochs_target",
            "epochs_completed",
            "training_duration_sec",
            "val_map50",
            "val_map50_95",
            "val_precision",
            "val_recall",
            "val_f1",
            "peak_gpu_memory_gib",
            "updated_at",
        ]
        info = {k: row[k] or None for k in fields}
        info["best_present"] = bool(
            row["best_checkpoint_path"] and Path(row["best_checkpoint_path"]).is_file()
        )
        c.execute(
            """insert into experiments(name,architecture,status,snapshot) values(%s,%s,%s,%s)
        on conflict(name) do update set status=excluded.status,snapshot=excluded.snapshot,imported=now()""",
            (row["experiment_id"], row["model_architecture"], row["status"], Jsonb(info)),
        )
        yield row


def install(c, registry, experiment, checksum, graph):
    row = {r["experiment_id"]: r for r in snapshot(c, registry)}[experiment]
    if (
        row["status"] != "COMPLETE"
        or row["training_mode"] != "FULL_FINE_TUNE"
        or not row["model_architecture"].lower().startswith("yolo11")
        or not row["val_map50_95"]
    ):
        raise ValueError("No supported completed validation")
    if (
        hashlib.sha256(Path(row["best_checkpoint_path"]).read_bytes()).hexdigest() != checksum
        or len(graph) != 64
        or not all(ch in "0123456789abcdef" for ch in graph.lower())
    ):
        raise ValueError("Check approval inputs")
    n = int(row["image_resolution"])
    model = Yolo(dict(size=n, digest=graph))
    r = c.execute(
        """insert into models(experiment,digest,checkpoint,size,bytes) values(%s,%s,%s,%s,%s)
    on conflict(digest) do update set digest=excluded.digest returning id""",
        (experiment, graph, checksum, n, (cfg.storage / (graph + ".onnx")).stat().st_size),
    ).fetchone()
    if not c.execute("select 1 from deployments").fetchone():
        c.execute("insert into deployments(model) values(%s)", (r["id"],))
    print("Verified", model.device)


if __name__ == "__main__":
    load_dotenv(".local/dev.env")
    with connect(os.environ["RS_ADMIN"], row_factory=dict_row) as db:
        install(db, Path(sys.argv[1]), *sys.argv[2:])
