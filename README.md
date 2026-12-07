# LLVM BOLT 预算约束基本块对齐

课程项目（一）提交仓库。在固定的 LLVM BOLT 主线上增加函数内基本块对齐的填充预算：保留上游的热度与 fall-through 筛选，对大函数按「非顺序进入次数 / 预留字节数」的比值分配对齐机会，小函数继续沿用上游策略。新选项默认关闭，不使用时不改变官方行为。

## 交付物

| 内容 | 位置 | 说明 |
|---|---|---|
| 设计文档 | [`design-report.docx`](design-report.docx) | 唯一正式报告，含问题、设计、实现、实验与局限 |
| 设计文档纯文本 | [`design-report_纯文本.txt`](design-report_纯文本.txt) | 由报告导出，便于检索与 diff |
| 源码补丁 | [`bolt-optimization.patch`](bolt-optimization.patch) | 基于固定 commit 的正式补丁 |
| Docker 镜像 | [Releases v1.0.0](https://github.com/2721626199-ux/bolt-align-blocks-budget/releases/tag/v1.0.0) | `docker-image.tar.gz`，273 MB，linux/amd64 |
| 源码与证据包 | [Releases v1.0.0](https://github.com/2721626199-ux/bolt-align-blocks-budget/releases/tag/v1.0.0) | `sources-and-evidence.zip`，14.7 MB，含构建工程、负载、profile、原始计时与三项补充实验数据 |
| 校验清单 | [`SHA256SUMS`](SHA256SUMS) | 上表 5 项的 SHA256 |
| 交付说明 | [`README_提交说明.txt`](README_提交说明.txt) | 教师要求的三项交付与导入步骤 |

镜像和证据包体积超出仓库常规托管范围，放在 Release 附件中，与仓库同一页面。

## 快速验证

```sh
docker load -i docker-image.tar.gz
docker run --rm --platform linux/amd64 bolt-course:submission
```

默认入口校验 15 个主实验程序的 SHA256、退出码与输出一致性，不重新计时。`/project/prepared` 是原始、官方优化与新策略三套程序及 profile，`/project/evidence` 是测量、正确性、环境与开发数据。导入后无需编译 LLVM 即可检查作业。

重新计时（CPU 编号须属于容器允许集合，新结果与历史数据分开保存）：

```sh
mkdir -p results
docker run --rm --platform linux/amd64 -v "$PWD/results:/project/results" \
  bolt-course:submission python3 scripts/benchmark.py prepared/manifest.json \
  --output results/repeat --repeats 15 --cpu 0 --with-placebo
```

## 关键结果

基线为 LLVM `main` commit `249c0fc18a453e69d8e016e1283377a7c4847074`（2026-11-17）。平台为 Docker Desktop 的 Linux x86-64 虚拟机。正式选项：`--align-blocks --align-blocks-budget-percent=2`，最小函数尺寸默认 16384 字节。

- **代码体积**：frontend-large 的 `.text*` 从 37472 降至 30907 字节，减少 **17.52%**；SQLite、Zstandard、memory-control、frontend-small 四组的全部可执行段与官方版本**逐字节一致**。
- **运行时间**：五组负载的配对中位加速比 95% 区间均包含 1，**未检出一致方向的效应**。frontend-large 81 轮重测把中位区间收紧到 [0.99841, 1.00258]（中位效应在 ±0.26% 以内，可排除 3% 量级差异），但均值 1.00762 的区间 [0.9940, 1.0183] 仍含 1，38 轮更快、43 轮更慢。
- **对照组**：完全关闭基本块对齐只比官方少 30525 字节，比 2% 预算还少 382 字节；21 轮计时同样无法与官方区分。因此这些数据既不支持「稳定提速」，也不支持「该策略优于直接关闭对齐」。
- **真实库门槛扫描**：sqlite 在 8 KiB 门槛首次出现 56 个候选，`.text` 仅减少 0.040%–0.053%；zstd 在 16/8/4/2 KiB 四档均无候选，门槛归零后为 34 个候选、减少 0.295%。比 frontend-large 低两个数量级。
- **补充偏斜负载**：默认门槛下候选为 0，已确认是官方「严格大于 8 倍」热度筛选的边界问题，而非 16 KiB 尺寸保护；内层迭代由 8 改为 16 后候选 1536 个、`.text` 减少 16.72%，21 轮计时仍未检出提速（中位 0.9988，区间 [0.9853, 1.0142]）。

正确性通过、代码体积收益与运行时间收益是三个独立结论。13 类 Linux 端到端检查与 6 组新增上游风格用例通过，不声称整个 LLVM/BOLT 测试集通过。

## 适用与不适用

- **有效**：有有效 profile、热代码不小于 16 KiB，函数内有多个执行次数超过函数入口 8 倍的 taken-entry 基本块；填充越密集、前端取指越受限，空间收益越大。
- **收益可忽略**：热点块未过 8 倍门槛；热点分散在大量小函数；以数据访存或后端计算为主（memory-control 全部可执行段与官方一致）。
- **未验证**：物理机、非 x86-64 平台，以及 profile 与真实输入偏差较大的场景。

详述见设计文档第九章。

## 仓库结构

```
.
├── README.md                  本文件
├── README_提交说明.txt         交付说明与导入步骤
├── design-report.docx         正式设计报告
├── design-report_纯文本.txt     报告纯文本版
├── bolt-optimization.patch    正式补丁
├── SHA256SUMS                 五项交付物的校验值
├── project/                   构建工程：Dockerfile、脚本、负载、文档、补丁
└── source-reference/          上游原版与修改版关键源码对照
```

`project/` 是可直接构建的工程，自身另有 [README](project/README.md) 说明构建与各实验入口；其中少量 `../../` 相对路径指向原始提交目录，在本仓库中对应根目录的同名文件（设计报告、镜像、证据包）。完整数据在 Release 的 `sources-and-evidence.zip` 内，目录结构为 `project/`、`prepared/`、`evidence/`、`results/`、`source-reference/`。

## 从固定源码重建

```sh
cd project
docker build --platform linux/amd64 -f docker/Dockerfile -t bolt-course:prototype .
docker run --rm --platform linux/amd64 bolt-course:prototype
mkdir -p results
docker run --rm --platform linux/amd64 -v "$PWD/results:/project/results" \
  bolt-course:prototype python3 scripts/prepare-experiments.py \
  --output results/reproduction --budget 2
docker run --rm --platform linux/amd64 -v "$PWD/results:/project/results" \
  bolt-course:prototype python3 scripts/benchmark.py \
  results/reproduction/manifest.json --output results/reproduction-timings \
  --repeats 15 --cpu 0 --with-placebo
```

构建工程先获取并核验固定 commit，构建官方工具，再检查并应用补丁，构建修改版并运行检查。完整构建需要网络与足够资源；负载源码归档已随包保存并校验，无需再次下载。

## 许可与来源

- 上游：<https://github.com/llvm/llvm-project>，LLVM 许可全文见 `project/docs/third-party-licenses/LLVM.txt`。
- 负载使用 SQLite 3.54.1 与 Zstandard 1.5.7 官方源码归档，来源与许可见 `project/docs/third-party-sources.md`。
- 相对所审查 BOLT 基线的机制区别与检索范围见 `project/docs/02-mainline-audit.md`，不宣称已穷尽论文与全部历史方案。
