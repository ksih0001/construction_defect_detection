import glob, os, sys
import numpy as np
from ultralytics import YOLO

VAL_IMG = "/Users/sky/fyp/code/Yolo/crack_ft/data/images/validation"
VAL_LBL = "/Users/sky/fyp/code/Yolo/crack_ft/data/labels/validation"
IOU_T, CONF = 0.5, 0.25


def xywh_to_xyxy(b):
    x, y, w, h = b
    return np.array([x - w / 2, y - h / 2, x + w / 2, y + h / 2])


def iou(a, b):
    ix0, iy0 = max(a[0], b[0]), max(a[1], b[1])
    ix1, iy1 = min(a[2], b[2]), min(a[3], b[3])
    inter = max(0, ix1 - ix0) * max(0, iy1 - iy0)
    ua = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / ua if ua > 0 else 0.0


def evaluate(weights):
    model = YOLO(weights)
    tp = fp = fn = 0
    for img in sorted(glob.glob(f"{VAL_IMG}/*.jpg")):
        lbl = f"{VAL_LBL}/{os.path.splitext(os.path.basename(img))[0]}.txt"
        gts = []
        if os.path.exists(lbl):
            for line in open(lbl):
                p = line.split()
                if len(p) == 5:
                    gts.append(xywh_to_xyxy([float(v) for v in p[1:]]))
        r = model.predict(img, conf=CONF, verbose=False, imgsz=640)[0]
        h, w = r.orig_shape
        preds = [] if r.boxes is None else [[b[0] / w, b[1] / h, b[2] / w, b[3] / h] for b in r.boxes.xyxy.tolist()]
        matched = set()
        for pb in preds:
            pb = np.array(pb)
            best, bi = 0.0, -1
            for i, g in enumerate(gts):
                if i in matched:
                    continue
                v = iou(pb, g)
                if v > best:
                    best, bi = v, i
            if best >= IOU_T:
                tp += 1
                matched.add(bi)
            else:
                fp += 1
        fn += len(gts) - len(matched)
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return tp, fp, fn, precision, recall, f1


if __name__ == "__main__":
    for w in sys.argv[1:]:
        tp, fp, fn, p, r, f1 = evaluate(w)
        print(f"{w}\n  TP={tp} FP={fp} FN={fn}  precision={p:.3f} recall={r:.3f} F1={f1:.3f}", flush=True)
