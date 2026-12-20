# RoadSense — Local Hardware Capability Report

Source: `artifacts/profiling/hardware_report.json` (dynamically probed `2026-12-20T16:30:53+00:00`)

| Component | Detected Value |
| --- | --- |
| Operating System | Microsoft Windows 11 Home Single Language, 64-bit (`10.0.26300`) |
| CPU | AMD Ryzen 5 5600H with Radeon Graphics (`AMD64`, **6 physical cores / 12 logical threads**) |
| System RAM | **13.86 GiB** usable (`2.26–5.68 GiB` free during run checks) |
| Virtual Memory | 25.86 GiB total (`5.34 GiB` free at initial probe) |
| Shared GPU Memory (Windows WDDM) | ~6.93 GiB pageable host RAM (**NOT dedicated VRAM**) |
| Primary Storage (`C:\`) | 474.72 GiB total, **83.32–83.51 GiB free** after `.venv_yolo` + pretrained weights |
| Discrete GPU | **NVIDIA GeForce RTX 3050 Laptop GPU** |
| Compute Capability | **`8.6` (Ampere)** — FP16, BF16, TF32 supported |
| NVIDIA Driver / CUDA UMD | `617.14` / CUDA UMD `13.4` |
| Dedicated GPU VRAM | **4,096 MiB (4.00 GiB)** (`3,965 MiB` free at idle) |
| GPU Power / Idle Temp | Max limit `85.0 W` / idle `9.27 W` / idle `47°C` (`P0`) |
| Active Secondary GPU | AMD Radeon(TM) Graphics (`31.0.21921.13001`, 2 GiB display) |

## Critical Hardware Notes
- **WDDM shared memory cliff verified empirically:** When `YOLO11x @ 960px, batch=2` hit `4,303.6 MiB` (above 4 GiB dedicated VRAM), step time exploded **15×** (`247 ms -> 3,722 ms/step`). When `YOLO26x @ 960px, batch=2` hit `4,764.5 MiB`, step time exploded **17×** (`285 ms -> 4,809 ms/step`). Our `3,584 MiB` VRAM safety budget rejects spillover configurations automatically.
- **4K JPEG I/O discovery:** HRP4K images are full **3840×2160** JPEGs (`cv2` 4-thread decode = `59.3 img/s` vs PIL 1-thread = `10.5 img/s`).
- **Thermal monitoring limitation:** GPU temperature (`nvidia-smi`) alone does not monitor laptop CPU package or VRM temperatures; OEM thermal protections remain untouched.
