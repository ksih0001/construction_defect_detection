import copy
import sys
import time

import segmentation_models_pytorch as smp
import torch
import torch.nn as nn
from torch.utils.data import DataLoader, Subset

sys.path.insert(0, "/Users/sky/fyp/code/dacl10k-toolkit-master")
from dacl10k.dacl10kdataset import Dacl10kDataset
from dacl10k import utils as dacl_utils

DATA_DIR = "/Users/sky/fyp/dataset/dacl10k_v2_devphase"
IMG_SIZE = (512, 512)
BATCH_SIZE = 4
NUM_EPOCHS = 2
LR = 1e-4
SAMPLE_TRAIN = 1500
SAMPLE_VAL = 300

CONCRETE_CLASSES = [
    "Crack", "ACrack", "Wetspot", "Efflorescence", "Rockpocket", "Hollowareas",
    "Cavity", "Spalling", "Graffiti", "Weathering", "Restformwork",
    "ExposedRebars", "WConccor",
]
TARGET_LIST = dacl_utils.TARGET_LIST
CLASS_INDICES = [TARGET_LIST.index(c) for c in CONCRETE_CLASSES]
NUM_CLASSES = len(CONCRETE_CLASSES)

device = torch.device("mps" if torch.backends.mps.is_available() else "cpu")
print("device:", device)


class SubsetMaskDataset(torch.utils.data.Dataset):
    def __init__(self, base_dataset, class_indices):
        self.base = base_dataset
        self.class_indices = class_indices

    def __len__(self):
        return len(self.base)

    def __getitem__(self, idx):
        img, mask = self.base[idx]
        return img, mask[self.class_indices, :, :]


def multilabel_iou(logits, targets, threshold=0.5, eps=1e-7):
    preds = (torch.sigmoid(logits) > threshold).float()
    dims = (0, 2, 3)
    intersection = (preds * targets).sum(dim=dims)
    union = preds.sum(dim=dims) + targets.sum(dim=dims) - intersection
    present = union > 0
    if present.sum() == 0:
        return torch.tensor(0.0)
    return ((intersection[present] + eps) / (union[present] + eps)).mean()


def main():
    train_full = Dacl10kDataset("train", DATA_DIR, resize_mask=IMG_SIZE, resize_img=IMG_SIZE, normalize_img=True)
    val_full = Dacl10kDataset("validation", DATA_DIR, resize_mask=IMG_SIZE, resize_img=IMG_SIZE, normalize_img=True)
    train_ds = Subset(SubsetMaskDataset(train_full, CLASS_INDICES), range(SAMPLE_TRAIN))
    val_ds = Subset(SubsetMaskDataset(val_full, CLASS_INDICES), range(SAMPLE_VAL))
    train_loader = DataLoader(train_ds, batch_size=BATCH_SIZE, shuffle=True, num_workers=0)
    val_loader = DataLoader(val_ds, batch_size=BATCH_SIZE, shuffle=False, num_workers=0)

    model = smp.FPN(encoder_name="efficientnet-b4", encoder_weights="imagenet",
                    in_channels=3, classes=NUM_CLASSES, activation=None).to(device)
    criterion = nn.BCEWithLogitsLoss()
    optimizer = torch.optim.Adam(model.parameters(), lr=LR)

    best_miou, best_wts = 0.0, copy.deepcopy(model.state_dict())
    t0 = time.time()
    for epoch in range(NUM_EPOCHS):
        print(f"Epoch {epoch}/{NUM_EPOCHS - 1}", flush=True)
        model.train()
        running = 0.0
        for imgs, masks in train_loader:
            imgs, masks = imgs.to(device), masks.to(device).float()
            optimizer.zero_grad()
            loss = criterion(model(imgs), masks)
            loss.backward()
            optimizer.step()
            running += loss.item() * imgs.size(0)
        print(f"train Loss: {running / len(train_ds):.4f}", flush=True)

        model.eval()
        val_loss, val_miou = 0.0, 0.0
        with torch.no_grad():
            for imgs, masks in val_loader:
                imgs, masks = imgs.to(device), masks.to(device).float()
                logits = model(imgs)
                val_loss += criterion(logits, masks).item() * imgs.size(0)
                val_miou += multilabel_iou(logits, masks).item() * imgs.size(0)
        val_loss /= len(val_ds)
        val_miou /= len(val_ds)
        print(f"val Loss: {val_loss:.4f} mIoU: {val_miou:.4f}", flush=True)
        if val_miou > best_miou:
            best_miou, best_wts = val_miou, copy.deepcopy(model.state_dict())

    elapsed = time.time() - t0
    print(f"Sample run: {elapsed:.0f}s for {SAMPLE_TRAIN} train + {SAMPLE_VAL} val images")
    print(f"Estimated full epoch (6935 train + 975 val): {elapsed * (6935 + 975) / (SAMPLE_TRAIN + SAMPLE_VAL) / 60:.0f} min")
    torch.save(best_wts, "/Users/sky/fyp/code/dacl10k-toolkit-master/fpn_sample.pth")


if __name__ == "__main__":
    main()
