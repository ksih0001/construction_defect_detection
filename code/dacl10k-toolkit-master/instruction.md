# Check the dacl10k FPN training run (every 10 minutes)

Goal: monitor the Colab run of `fyp` (https://colab.research.google.com/drive/1JWGLb6NlQaACp1mqNZwQEwSAtB2GvZ51) in the Claude browser pane.

Each check:
1. Take a screenshot and read the status bar (Executing time, or disconnected).
2. Use get_page_text to read the output of the training cell (cell [19] or the last running cell).
3. Report only:
   - the latest `train Loss` / `val Loss` / `mIoU` lines, and which epoch
   - any traceback or error text
   - whether the runtime disconnected
4. If there is an error, fix it yourself and re-run:
   - Read the traceback, make the smallest code change in the notebook that fixes it (for example lower BATCH_SIZE on CUDA out of memory, or num_workers=0 on a DataLoader crash), then re-run from the affected cell down.
   - Keep the training goal: 13 concrete classes, FPN with EfficientNet-B4, NUM_EPOCHS = 3 unless a fix requires otherwise.
   - Do not delete any files on Drive, and do not change the dataset.
   - Report what you changed and why in one or two lines.
5. If training finished (`Training complete` and `Best val mIoU` printed), report the result and stop the schedule.
6. If nothing changed since the last check, reply briefly and schedule the next check.

Do not sign in, enter credentials, or accept Drive permissions. If a permission dialog appears, report it and wait.

Known state at setup (2026-10-10):
- Runtime: Tesla T4, GPU active.
- Epoch 0 running with num_workers=0 (earlier crash was RAM from num_workers=2).
- No errors so far.
- Weights save to /content/drive/MyDrive/fyp/ only after all 3 epochs.
