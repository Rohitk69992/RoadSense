"""Offline only. Supply a reviewed local RoadSense best checkpoint, its expected sha256, and resolution."""

import hashlib
import io
import os
import sys
from pathlib import Path


def convert():
    source, digest, size = sys.argv[1:]
    n = int(size)
    raw = Path(source).read_bytes()
    if hashlib.sha256(raw).hexdigest() != digest.lower() or n % 32 or not 32 <= n <= 1280:
        sys.exit("Invalid digest or resolution")
    out = Path(".local").resolve()
    os.chdir(out)
    os.environ.update(
        CUDA_VISIBLE_DEVICES="-1",
        YOLO_CONFIG_DIR=str(out),
        YOLO_AUTOINSTALL="false",
        YOLO_OFFLINE="true",
        OMP_NUM_THREADS="1",
    )
    import torch
    from torch.nn import BatchNorm2d, Conv2d, Identity, MaxPool2d, ModuleList, Sequential, SiLU, Upsample
    from ultralytics.nn.modules import Concat, Conv, Detect, DWConv
    from ultralytics.nn.modules.block import C2PSA, DFL, SPPF, Attention, Bottleneck, C3k, C3k2, PSABlock
    from ultralytics.nn.tasks import DetectionModel

    torch.set_num_threads(1)
    with torch.serialization.safe_globals(
        [
            SiLU,
            Conv2d,
            Sequential,
            Identity,
            MaxPool2d,
            ModuleList,
            BatchNorm2d,
            Upsample,
            DWConv,
            Detect,
            C2PSA,
            Conv,
            PSABlock,
            C3k,
            Attention,
            Bottleneck,
            Concat,
            C3k2,
            SPPF,
            DFL,
            DetectionModel,
        ]
    ):
        ck = torch.load(io.BytesIO(raw), map_location="cpu", weights_only=True)
    model = (ck.get("ema") or ck["model"]).float().eval()
    print(model.names)
    if (
        type(model) is not DetectionModel
        or list(model.names.values())[0].lower() != "pothole"
        or len(model.names) != 1
    ):
        sys.exit("Unexpected model")
    head = model.model[-1]
    head.export = True
    head.format = "onnx"
    head.dynamic = False
    sample = torch.zeros(1, 3, n, n)
    with torch.inference_mode():
        print("Output", model(sample).shape)
        tmp = out / "candidate.tmp"
        torch.onnx.export(
            model,
            sample,
            str(tmp),
            opset_version=17,
            dynamo=False,
            input_names=["image"],
            output_names=["detections"],
            external_data=False,
        )
        target = out / (hashlib.sha256(tmp.read_bytes()).hexdigest() + ".onnx")
        tmp.replace(target)
        print(target.stem)


if __name__ == "__main__":
    convert()
