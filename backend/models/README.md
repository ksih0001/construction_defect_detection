# RC1841 concrete defect segmentation

[`rc1841_m_spalling.pt`](rc1841_m_spalling.pt) is a YOLO26m-seg checkpoint for three concrete surface defects. Training began with the best checkpoint from a 50-epoch, crack-only YOLO26m-seg run. The three-class training run used a new output configuration and restarted at epoch 1.

| ID | Weight label | Inspection UI label | Test mask AP50 |
| --- | --- | --- | ---: |
| 0 | `crack` | Crack | 83.57% |
| 1 | `rebar_corrosion` | Corrosion | 81.68% |
| 2 | `spalling` | Spalling | 46.81% |

The three-class mean mask AP50 was 70.89% on validation and 70.69% on test using 640-pixel inputs. Each split has 128 images and just 14 images containing spalling. At confidence 0.25 and mask IoU ≥ 0.50, the model missed all three small spalling regions under 1% of image area on the test split. Review results manually, particularly for small defects and exposed rebar.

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

- File size in bytes is 54,526,941.
- SHA-256 is `769524435e8f3eec91ea98352543d7a46c276e394042cfe46d96c8b5555d756f`.
- The selected weight combines 75% of the preceding three-class model and 25% of the first spalling fine-tuning epoch. Later high-resolution and crop experiments did not meet validation criteria.
- Training data came from Jiehui Wang, [Reinforced concrete structure segmentation dataset 1841, V1](https://doi.org/10.17632/yfhwfcrfmk.1), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). We filtered and deduplicated images, grouped related scenes, merged labels and converted annotations to YOLO polygons. Related studies include [Wang & Ueda (2025)](https://doi.org/10.1002/suco.202400722) and [Wang et al. (2025)](https://doi.org/10.1007/s13349-025-01020-x).
- The checkpoint metadata identifies [Ultralytics AGPL-3.0](https://ultralytics.com/license).
