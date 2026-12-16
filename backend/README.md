# 混凝土表面缺陷检测后端（PCS-S01 接口兼容）

本目录是 `construction_defect_detection` 项目的 Web 后端，接口与提供的 PCS-S01 前端完全一致，前端文件已放在 `web/`。后端提供账号、会话、批次上传、异步检测、标注预览和 PDF 报告，并接入仓库中已训练好的 YOLO 裂缝检测权重。

## 快速开始

```bash
cd backend
chmod +x run.sh
./run.sh                    # 默认 http://127.0.0.1:8765
./run.sh --no-browser --port 9000
```

Windows：`run.cmd`（或用 `py -3.12 -m venv .venv` 手动建环境后运行 `python app.py`）。

依赖：`numpy`、`Pillow`、`reportlab`。压缩包里已附带 crack 权重 `models/best.pt`；要用 YOLO 模式再装可选依赖：

```bash
.venv/bin/python -m pip install ultralytics
```

不装也没关系：默认 `auto` 会自动退回 `rules`，界面和报告都能正常跑。

## 换成最新的模型

当前用的是 **YOLO26m-seg 三类别模型**（`models/rc1841_m_spalling.pt`，来自 `YOLO26` 分支，crack / rebar_corrosion / spalling，详见 `models/README.md`）。三类都由模型检测，`auto` 会自动切到 `yolo` 模式，不再用颜色规则。启动时按 `rc1841_m_spalling.pt` → `crack_seg.pt` → `best.pt` 的顺序找权重。有新权重时：

1. 用同样的文件名覆盖 `backend/models/rc1841_m_spalling.pt`
2. 重启后端（Ctrl+C 后重新运行 `./run.sh`）。模型只在启动时加载一次
3. 打开 `http://127.0.0.1:8765/api/detector` 确认 `model` 路径和 `classes`

也可以不覆盖，直接指定路径：`./run.sh --model /path/to/best.pt`。

- 分割模型（`-seg`）会在结果图上画半透明 mask，检测模型只画框，两种都支持
- 训练中途保存的 `last.pt` / `best.pt` 也能直接用（文件会大一些）
- 如果新模型是三类别（crack / spalling / corrosion），hybrid 模式会自动全部交给模型，不再用颜色规则

## 检测模式

仓库里的权重（`code/Yolo/yolov8_crack_detection/best.pt` 等，压缩包里已复制到 `backend/models/best.pt`）都是**单类别 `crack`** 模型，而前端支持裂缝 / 剥落 / 锈蚀三类。因此提供三种模式：

| 模式 | 裂缝 | 剥落 / 锈蚀 | 说明 |
| --- | --- | --- | --- |
| `rules` | 规则筛查 | 规则筛查 | 无第三方 ML 依赖，评分不是概率 |
| `yolo` | YOLO 模型 | 不检测 | 纯模型置信度，适合评估 crack 权重 |
| `hybrid`（默认，有可用权重时） | YOLO 模型 | 规则筛查 | 三类都能显示，结果含 `source` 字段区分来源 |

通过环境变量或命令行切换：

```bash
PCS_MODE=yolo ./run.sh
./run.sh --mode hybrid --model ../code/Yolo/crack_ft/runs/yolo26_15/weights/best.pt
./run.sh --mode rules        # 不加载模型
```

若权重缺失或 `ultralytics` 未安装，`auto` 会自动退化为 `rules`，服务不会中断。换成三类别（crack / spalling / corrosion）权重后，`hybrid` 会自动用模型接管三类，不再跑规则。类别名通过 `ALIASES` 映射（`rust`→`Corrosion` 等）。

## 接口契约

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/` | 静态前端 |
| POST | `/api/register` `/api/login` `/api/logout` | 注册 / 登录 / 退出，Cookie 会话 |
| GET | `/api/me` | 当前用户与检测模式 |
| GET | `/api/detector` | 当前检测器配置（调试用） |
| POST | `/api/jobs` | 创建批次 `{total: 1..200}` |
| POST | `/api/jobs/<id>/upload?name=<文件名>` | 上传单张图片，原图请求体 |
| GET | `/api/jobs/<id>` | 批次进度与结果 |
| GET | `/api/jobs/<id>/photo/<photo-id>` | 标注预览 JPEG |
| GET | `/api/jobs/<id>/report` | 下载 PDF 报告 |

POST 需带 `X-PCS: 1` 和同源 `Origin` 头；服务只监听 `127.0.0.1`。

## 数据与限制

- SQLite 数据库：`data/inspections.db`；密码用 PBKDF2-HMAC-SHA256 + 随机盐保存，会话 12 小时。
- 每张原图处理完即删除，只保留标注预览；记录 7 天后清理，未传完的批次 1 小时后清理。
- 单张 ≤ 20 MB、≤ 3200 万像素、短边 ≥ 96 px；每批 ≤ 200 张、≤ 1 GB。
- 规则筛查与当前裂缝模型都只给出候选区域，**必须人工复核**，不能用于结构安全判定。

## 文件

| 文件 | 用途 |
| --- | --- |
| `app.py` | HTTP 服务与路由 |
| `storage.py` | SQLite、账号、任务队列、过期清理 |
| `detector.py` | 图像校验、规则筛查、YOLO 推理、标注 |
| `reports.py` | PDF 报告 |
| `config.py` | 路径与环境变量 |
| `web/` | 前端静态文件（来自提供的 PCS-S01 压缩包） |
| `tests/` | 单元测试与 HTTP 契约测试 |

## 测试

```bash
cd backend
.venv/bin/python -m unittest discover -s tests -v
```

环境变量：`PCS_MODE`、`PCS_MODEL`、`PCS_WEB`、`PCS_DB`。


## 发布到网上（Google Cloud Run）

`Dockerfile` 打包整个网站和三类别模型。已部署在 Google Cloud Run（项目 `pcs-s01-demo`，区域 `asia-southeast1`）：
https://pcs-s01-1058739324017.asia-southeast1.run.app

更新线上版本：

```bash
R=asia-southeast1; IMG=$R-docker.pkg.dev/pcs-s01-demo/web/pcs-s01:vN   # 每次换一个新版本号
docker build --platform linux/amd64 -t $IMG .
gcloud auth print-access-token | docker login -u oauth2accesstoken --password-stdin https://$R-docker.pkg.dev
docker push $IMG
gcloud run deploy pcs-s01 --image $IMG --region $R --project pcs-s01-demo
```

- `PCS_BIND=0.0.0.0` 和 `PORT` 让服务器在容器里对外监听；`PCS_PUBLIC_HOST`（逗号分隔）列出允许的 HTTPS 域名，其他域名一律 403。本机运行方式不变。
- 服务开了 `--no-cpu-throttling`：照片在后台线程分析，没有它分析会卡住。最多 1 个实例，无人访问时自动关停。
- 数据库用 Litestream 持久化：`start.sh` 启动时先从 Cloud Storage 存储桶 `gs://pcs-s01-demo-db` 恢复 `data/inspections.db`，运行中每秒把改动同步回去（见 `litestream.yml`）。所以更新版本或无人访问关停后，账号和记录都还在；7 天自动清理照旧。
- 存储桶由环境变量 `LITESTREAM_REPLICA=gcs://pcs-s01-demo-db/inspections.db` 指定，Cloud Run 的默认服务账号有该桶的 `storage.objectAdmin` 权限。不设这个变量时只运行网站本身，本机开发不受影响。
- 必须保持最多 1 个实例：SQLite 只能有一个写入者。
- Hugging Face Docker Space 现在需要 PRO 订阅，所以没用。
