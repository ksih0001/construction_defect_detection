# 在 Google Cloud 继续训练 YOLO26n-seg 裂缝分割模型

训练已完成 12/50 轮。使用本包的 `resume.py` 从第 13 轮续训，最多再跑 38 轮，保留原有的早停设置 `patience=20`。原始模型、日志和参数保存在 `epoch12/`，新结果写入 `run/`。

## 需要上传的两个文件

- `YOLO26_GCP_E12.zip` 包含训练代码、原 Colab 笔记本、两个模型、日志和参数。
- `YOLO26_Project.zip` 是原始数据集，大小为 7,458,204,881 字节。保留原压缩包和原文件名。

把两个文件放在同一台 Google Cloud Linux GPU 虚拟机的同一目录中，建议使用持久磁盘。若先上传至 Cloud Storage，先将两个 ZIP 复制到虚拟机的磁盘。建议为压缩包、解压数据和训练结果预留至少 30 GB 可用空间。以下命令在虚拟机终端运行。

## 运行

在已配置 NVIDIA 驱动、CUDA 版 PyTorch 和 torchvision 的 Python 环境里，从两个 ZIP 所在的目录运行。原 Colab 使用 Ultralytics 8.4.231、PyTorch 2.14.1+cu130 和 Tesla T4。

```bash
python3 -m zipfile -e YOLO26_GCP_E12.zip .
cd YOLO26_GCP_E12
python3 -c "import torch; assert torch.cuda.is_available(), 'CUDA unavailable'; print(torch.__version__, torch.cuda.get_device_name(0))"
python3 -m pip install -r requirements.txt
python3 -u resume.py
```

首次启动应显示 `Resuming epoch 13/50`。脚本会校验权重和数据集的 SHA-256，解压 22,158 对训练文件和 3,277 对验证文件，把 `image` 目录转换为 `images`，生成单类别 `crack` 的 `datasets/data_crack.yaml`。原 ZIP 内的 `data.yaml` 不适用。若仅想核对输入文件，可单独执行 `python3 resume.py --check-only`，这一步无需 GPU 或训练依赖。数据包另存时使用 `python3 -u resume.py --zip /实际路径/YOLO26_Project.zip`。

## 查看结果和中断恢复

- 训练前的备份位于 `epoch12/weights/last.pt` 和 `epoch12/weights/best.pt`。两者哈希一致，第 12 轮也是当前最佳轮次。断点内的轮次从 0 计数，`epoch=11` 对应已完成第 12 轮。
- 首次运行复制备份到 `run/`。中断后保留整个目录，在同一个目录再次执行 `python3 -u resume.py`，脚本会读取 `run/weights/last.pt`。不要同时启动两份训练。若日志与权重的轮次不一致，脚本会停止供检查。
- 用 `run/results.csv` 查看历史指标。训练结束后，保留 `run/weights/best.pt` 做预测，备份整个 `run/` 后再释放云资源。脚本不会自动上传结果或关闭虚拟机。
- `source/yolo26-sep.ipynb` 是从 Colab 下载的原笔记本，`epoch12/args.yaml` 是原始参数。它们含有 Colab 的 Drive 挂载路径，仅供查阅。虚拟机入口为 `resume.py`。

[原 Colab 笔记本](https://colab.research.google.com/drive/1rwN3t-qqu8mDmg0uwhuAbb2-fG6xWVIm#scrollTo=l1xyiVgmDEf_) · [原 Drive 训练目录](https://drive.google.com/drive/folders/1MNTNgsD1zzSlUrVIEB6tZ2b7sdxbwPEZ) · [Ultralytics 8.4.231 的续训参数处理](https://github.com/ultralytics/ultralytics/blob/v8.4.231/ultralytics/engine/trainer.py#L1002-L1046)
