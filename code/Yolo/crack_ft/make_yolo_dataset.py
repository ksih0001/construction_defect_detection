import json, glob, os, random
from PIL import Image
SRC = "/Users/sky/fyp/dataset/dacl10k_v2_devphase"
OUT = "/Users/sky/fyp/code/Yolo/crack_ft/data"
CRACK_LABELS = {"Crack", "ACrack"}
N_TRAIN, N_VAL = 1500, 300
random.seed(0)

def convert(split, n):
    ann_dir = f"{SRC}/annotations/{split}"
    files = sorted(glob.glob(f"{ann_dir}/*.json"))
    random.shuffle(files)
    kept = 0
    os.makedirs(f"{OUT}/images/{split}", exist_ok=True)
    os.makedirs(f"{OUT}/labels/{split}", exist_ok=True)
    for jf in files:
        if kept >= n:
            break
        d = json.load(open(jf))
        W, H = d["imageWidth"], d["imageHeight"]
        lines = []
        for s in d["shapes"]:
            if s["label"] not in CRACK_LABELS:
                continue
            xs = [p[0] for p in s["points"]]; ys = [p[1] for p in s["points"]]
            x0, x1, y0, y1 = max(0, min(xs)), min(W, max(xs)), max(0, min(ys)), min(H, max(ys))
            if x1 - x0 < 2 or y1 - y0 < 2:
                continue
            lines.append(f"0 {(x0+x1)/2/W:.6f} {(y0+y1)/2/H:.6f} {(x1-x0)/W:.6f} {(y1-y0)/H:.6f}")
        if not lines:
            continue
        img = d["imageName"]
        src_img = f"{SRC}/images/{split}/{img}"
        if not os.path.exists(src_img):
            continue
        Image.open(src_img).convert("RGB").resize((640, 640)).save(f"{OUT}/images/{split}/{img}")
        open(f"{OUT}/labels/{split}/{os.path.splitext(img)[0]}.txt", "w").write("\n".join(lines) + "\n")
        kept += 1
    return kept

tr = convert("train", N_TRAIN)
va = convert("validation", N_VAL)
open("/Users/sky/fyp/code/Yolo/crack_ft/data.yaml", "w").write(
    f"path: {OUT}\ntrain: images/train\nval: images/validation\nnames:\n  0: crack\n")
print("train images:", tr, "val images:", va)
