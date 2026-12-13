"""Resume the YOLO26n crack segmentation run on a single CUDA GPU."""
import argparse
import csv
import hashlib
import json
import shutil
from pathlib import Path, PurePosixPath
from tempfile import TemporaryDirectory
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parent
SNAPSHOT = ROOT / "epoch12"
RUN = ROOT / "run"
DATA = ROOT / "datasets"
SPLITS = {"training": 22158, "validation": 3277}
WEIGHTS_SHA = "dd857087a4d6b11d0b4279946e77fdbffc276ba0fa235512f57eaa2df1016da6"
ZIP_SHA = "94acba1e098ee7ca4e979415f3c79158e63ec229107111cb7513723ffaaf5438"


def verify(path, expected):
    sha = hashlib.sha256()
    with path.open("rb") as file:
        for block in iter(lambda: file.read(8 * 1024 * 1024), b""):
            sha.update(block)
    if sha.hexdigest() != expected:
        raise SystemExit(f"SHA-256 mismatch. Check the file or upload again: {path}")


def check_history(folder, completed):
    with (folder / "results.csv").open(newline="", encoding="utf-8") as file:
        epochs = [int(row["epoch"]) for row in csv.DictReader(file)]
    if epochs != list(range(1, completed + 1)):
        raise SystemExit(f"History and checkpoint disagree in {folder}. Check results.csv before resuming.")


def members(archive):
    entries = {}
    for item in archive.infolist():
        parts = PurePosixPath(item.filename).parts
        if len(parts) != 5 or parts[:2] != ("YOLO26_Project", "datasets") or item.is_dir():
            continue
        kind, split, name = parts[2:]
        if split not in SPLITS or name.startswith(".") or "\\" in name:
            continue
        if kind == "image" and name.endswith(".png"):
            kind = "images"
        elif kind != "labels" or not name.endswith(".txt"):
            continue
        relative = Path(kind, split, name)
        if relative in entries:
            raise SystemExit(f"Duplicate dataset file: {relative}")
        entries[relative] = item
    for split, expected in SPLITS.items():
        images = {p.stem for p in entries if p.parent == Path("images", split)}
        labels = {p.stem for p in entries if p.parent == Path("labels", split)}
        if len(images) != expected or images != labels:
            raise SystemExit(f"Expected {expected} paired images and labels in {split}.")
        print(f"{split}: {len(images)} pairs")
    return entries


def prepare(zip_path, check_only):
    verify(zip_path, ZIP_SHA)
    with ZipFile(zip_path) as archive:
        entries = members(archive)
        if check_only:
            return
        if not DATA.exists():
            print("Extracting images and labels...", flush=True)
            with TemporaryDirectory(dir=ROOT) as stage:
                for relative, item in entries.items():
                    target = Path(stage) / relative
                    target.parent.mkdir(parents=True, exist_ok=True)
                    with archive.open(item) as src, target.open("wb") as dst:
                        shutil.copyfileobj(src, dst)
                Path(stage).rename(DATA)
        else:
            for relative, item in entries.items():
                if not (DATA / relative).is_file() or (DATA / relative).stat().st_size != item.file_size:
                    raise SystemExit(f"Missing or changed file: {DATA / relative}")
    config = DATA / "data_crack.yaml"
    config.write_text(f"path: {json.dumps(str(DATA))}\ntrain: images/training\n"
                      "val: images/validation\nnc: 1\nnames: [crack]\n", encoding="utf-8")
    return config


def train(config):
    import torch
    import ultralytics
    from ultralytics import YOLO

    if ultralytics.__version__ != "8.4.231" or not torch.cuda.is_available():
        raise SystemExit("Use ultralytics 8.4.231 and a CUDA-enabled PyTorch environment on the GPU VM.")
    if not RUN.exists():
        shutil.copytree(SNAPSHOT, RUN)
    checkpoint = RUN / "weights" / "last.pt"
    if not checkpoint.is_file():
        raise SystemExit(f"Missing checkpoint: {checkpoint}")
    model = YOLO(str(checkpoint))
    ckpt = model.ckpt or {}
    completed = ckpt.get("epoch", -1) + 1
    if not (12 <= completed < 50 and ckpt.get("optimizer") and
            ckpt.get("train_args", {}).get("epochs") == 50 and model.task == "segment"):
        raise SystemExit("Finished or invalid checkpoint. Refusing to start a new training run.")
    check_history(RUN, completed)

    def verify_resume(trainer):
        if trainer.start_epoch != completed or trainer.epochs != 50 or Path(trainer.save_dir).resolve() != RUN:
            raise RuntimeError("Unexpected start epoch, training length or output directory. Training halted.")

    print(f"Resuming epoch {completed + 1}/50 on {torch.cuda.get_device_name(0)}")
    model.add_callback("on_train_start", verify_resume)
    model.train(resume=True, data=str(config), save_dir=str(RUN), device=0)
    print(f"Output: {RUN}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--zip", type=Path, default=ROOT.parent / "YOLO26_Project.zip")
    parser.add_argument("--check-only", action="store_true", help="Verify source files without extracting or training.")
    args = parser.parse_args()
    for name in ("last.pt", "best.pt"):
        verify(SNAPSHOT / "weights" / name, WEIGHTS_SHA)
    check_history(SNAPSHOT, 12)
    print(f"Checking dataset: {args.zip}", flush=True)
    config = prepare(args.zip, args.check_only)
    if args.check_only:
        print("Snapshot and dataset checks passed. No training started.")
    else:
        train(config)


if __name__ == "__main__":
    main()
