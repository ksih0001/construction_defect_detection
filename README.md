# Construction defect detection

This branch provides one [YOLO26m-seg checkpoint](backend/models/rc1841_m_spalling.pt) for concrete cracks, rebar corrosion and spalling. See the [model guide](backend/models/README.md) for inference, evaluation results and the SHA-256 checksum.

The [research directory](code/) includes the earlier single-class crack dataset, scripts and experiment metrics. Its bounding-box annotations belong to the earlier experiments. The current checkpoint is epoch 50 of a joint fine-tuning run on YOLO26_Seg and RC1841. The filename is unchanged for backend compatibility.

The previous [training snapshot](https://github.com/ksih0001/construction_defect_detection/tree/e2465cc85b73e76440e4c3597c562db397064a64/YOLO26_GCP_E12) and [YOLO runs](https://github.com/ksih0001/construction_defect_detection/tree/e2465cc85b73e76440e4c3597c562db397064a64/code/Yolo) remain available in Git history.
