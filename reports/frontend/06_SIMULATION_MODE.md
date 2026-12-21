# Simulation mode

Run npm run dev from frontend. The header indicates Simulation. Switch sources there or use the development toggle in Settings. A reload restores the development default. Production builds omit the fixture import and switch. A failed API call shows an offline notice and Retry.

1. Start Live Drive with Simulated road. The first sample appears after two seconds. Pause clears overlays. Stop adds a simulated trip, bounded events and acknowledgements to memory.
2. Select Browser camera to test permissions separately. It never consumes sample events. No microphone or local recording is requested.
3. Select a playable clip in Video Analysis. Simulate analysis creates three synthetic timeline positions at one quarter, one half and three quarters of its duration. No pixels are analyzed. The panel labels these results and the export marks its source.
4. Inspect fictional event locations around Bengaluru. The tile imagery is real OpenStreetMap data. Marker coordinates are synthetic. New simulated drive events have no GPS.
5. Test acknowledgement and preference validation. Simulation never sends email, activates hardware or stores an address.

## Analytics provenance

The dev registry uses the six candidate names from the repository at b52942a. Only EXP-001-LOCAL-CONT has measured values from the common evaluation row in reports/local_training/11_COMPARATIVE_EVALUATION.md. Dataset naming follows configs/dataset_training.yaml. Values include mAP50 0.42411, mAP50–95 0.19735, size-specific AP 0.01338/0.12622/0.18886, recall 0.38069, FNR 0.61931, negative-image FPR 0.07333, 15.83 ms and 63.18 FPS. Recall and FNR use the 0.25 threshold. Precision, F1 and model size are unavailable for this comparison. Training-epoch and alternate evaluator numbers are excluded.

YOLO11x, YOLO26x, RF-DETR Large, D-FINE Large and RF-DETR 2XL have no supplied comparison results. Their states reflect the checked-out report. No candidate is selected. Production reads the registry from FastAPI.
