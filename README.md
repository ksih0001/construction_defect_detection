# construction_defect_detection

Construction surface defect detection project.

- `code/` — research code and trained models (YOLO crack detectors, DACL10K toolkit, BGCrack, etc.).
- `backend/` — local web backend for concrete surface inspection. It serves the PCS-S01 compatible front-end, handles accounts, batch uploads, asynchronous analysis and PDF reports, and can use the repository's YOLO crack weights. See [`backend/README.md`](backend/README.md) for setup and API details.
