# Concrete defect segmentation · YOLO26m-seg

[`rc1841_m_spalling.pt`](rc1841_m_spalling.pt) contains the epoch 50 inference weights from the joint YOLO26_Seg and RC1841 run. The backend filename is unchanged. The run started from the [previous RC1841 checkpoint](https://github.com/ksih0001/construction_defect_detection/blob/6562d22d74e2cda9659ae10765a2fc7d8082be3f/backend/models/rc1841_m_spalling.pt), trained for 30 epochs, then resumed for 20 more using the full optimizer state.

## Evaluation

The mixed validation set contains 789 images. Epoch 50 reached 61.77% mask mAP50 and 34.70% mask mAP50–95. It ranked first in epochs 31–50. Epoch 16 retained the highest mask mAP50 across all 50 epochs at 61.89%.

| ID | Weight label | Inspection UI label | YOLO26_Seg test mask AP50 | RC1841 test mask AP50 |
| --- | --- | --- | ---: | ---: |
| 0 | `crack` | Crack | 50.24% | 83.45% |
| 1 | `rebar_corrosion` | Corrosion | No labels | 78.09% |
| 2 | `spalling` | Spalling | 64.00% | 49.52% |
| | **Mask mAP50** | | **57.12%** | **70.36%** |

YOLO26_Seg uses 662 test images at 512 pixels. RC1841 uses 128 test images at 640 pixels, with only 19 spalling instances. Each mean covers the classes annotated in that dataset. Review small defects and exposed rebar manually.

## Run from the repository root

Install `ultralytics==8.4.231` in the inference environment. The checkpoint includes its class names. Inference requires no training images or dataset YAML.

```python
from ultralytics import YOLO

model = YOLO("backend/models/rc1841_m_spalling.pt")
result = model.predict("photo.jpg", imgsz=640, conf=0.25, verbose=False)[0]
print(result.names)
print(result.boxes)
if result.masks is not None:
    print(result.masks.xy)
```

For the inspection backend, set `PCS_MODEL=models/rc1841_m_spalling.pt` and `PCS_MODE=yolo`. The detector must map `rebar_corrosion` to `Corrosion`. Verify all three labels and an empty `rule_classes` list at `/api/detector` after signing in.

## Reproducibility

- File size in bytes is 54,528,419.
- SHA-256 is `380a19ea52ecfaf937048039eca75e0640ebe87049efa51cb034ec681616271d`.
- Training used 5,299 YOLO26_Seg images and 607 RC1841 images at 512 pixels. YOLO26_Seg label 1 (spalling) was remapped to ID 2 to preserve ID 1 for rebar corrosion.
- RC1841 data came from Jiehui Wang, [Reinforced concrete structure segmentation dataset 1841, V1](https://doi.org/10.17632/yfhwfcrfmk.1), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). We filtered and deduplicated images, grouped related scenes, merged labels and converted annotations to YOLO polygons. Related studies include [Wang & Ueda (2025)](https://doi.org/10.1002/suco.202400722) and [Wang et al. (2025)](https://doi.org/10.1007/s13349-025-01020-x).
- The checkpoint metadata identifies [Ultralytics AGPL-3.0](https://ultralytics.com/license).
