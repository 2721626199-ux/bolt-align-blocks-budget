# LLVM BOLT 预算约束基本块对齐

本项目在固定的 LLVM BOLT 主线上增加函数内基本块对齐填充预算。它保留上游热度和 fall-through 筛选，对大函数按非顺序进入次数与预留字节数的比值分配对齐机会，小函数继续使用上游策略。新选项默认关闭。

## 基线和实现

- 上游：<https://github.com/llvm/llvm-project>
- 固定 main commit：`249c0fc18a453e69d8e016e1283377a7c4847074`
- 提交日期：2026年11月17日，晚于作业指定的2026年11月2日下限。
- 补丁：`patches/bolt-optimization.patch`
- 主选项：`--align-blocks-budget-percent=P`，0保持上游行为，1到100启用预算，必须同时开启 `--align-blocks`。
- 保护门槛：`--align-blocks-budget-min-function-size=16384`，小于该热代码尺寸的函数完整沿用上游策略；0关闭尺寸保护。
- 验证平台：Linux x86-64。未将未测试的架构描述为已验证平台。

## 已验证内容

Linux实际执行的13类端到端检查全部通过，包含默认关闭、预算不足/充足、候选竞争、小函数保护、无profile、错误参数、并行一致性、可重复性与无重定位路径。新增上游风格汇编用例的6组RUN命令也全部通过；这不等价于整个LLVM/BOLT测试集通过。

实验包含SQLite 3.54.1和Zstandard 1.5.7两个真实库，以及内存访问负例、指令工作集large和small三个合成控制输入。不能把后三者称为三个生产应用。训练与测试输入分离，主实验每个变体15轮，随机交错执行，并加入同一官方二进制的重复标签作为噪声对照。

最终2%预算配置中，large的 `.text*` 代码从37472降为30907字节，减少17.52%；其余四组的全部可执行段与官方版本完全一致。代码体积与程序文件大小是不同指标，减少填充不等价于证明提速。运行时间、区间、官方参数对照及局限性以随包设计报告和原始数据为准。

## 直接使用提交镜像

在交付目录中运行：

```sh
docker load -i docker-image.tar.gz
docker run --rm --platform linux/amd64 bolt-course:submission
```

镜像默认核验已测二进制的SHA256、退出码和三组输出。`/project/prepared` 保存原始、官方优化和新策略三套程序及profile；`/project/evidence` 保存测量、正确性、环境和开发数据。导入后无需编译LLVM即可检查作业。

若要重新计时，创建空的results目录并运行：

```sh
mkdir -p results
docker run --rm --platform linux/amd64 -v "$PWD/results:/project/results" bolt-course:submission python3 scripts/benchmark.py prepared/manifest.json --output results/repeat --repeats 15 --cpu 0 --with-placebo
```

CPU编号必须属于容器允许的集合。重测时保持宿主机空闲，并将新结果与原始证据分开保存。虚拟机计时不能替代物理机上的硬件事件测量。

## 从固定源码重建

在解压后的project目录中运行：

```sh
docker build --platform linux/amd64 -f docker/Dockerfile -t bolt-course:prototype .
docker run --rm --platform linux/amd64 bolt-course:prototype
mkdir -p results
docker run --rm --platform linux/amd64 -v "$PWD/results:/project/results" bolt-course:prototype python3 scripts/prepare-experiments.py --output results/reproduction --budget 2
docker run --rm --platform linux/amd64 -v "$PWD/results:/project/results" bolt-course:prototype python3 scripts/benchmark.py results/reproduction/manifest.json --output results/reproduction-timings --repeats 15 --cpu 0 --with-placebo
```

构建工程先获取并核验固定commit，构建官方工具，再检查并应用patch，构建修改版并运行检查。完整源码构建需要网络；负载源码归档已随包保存并校验SHA256，无需再次下载。

两套BOLT工具均以O1和开启断言的相同设置构建，以适应4GiB虚拟机；被测应用统一以O2编译。没有比较BOLT工具自身的处理性能。当前Docker Desktop没有硬件cpu PMU，实验使用BOLT插桩profile，未伪造缺失的缓存或分支事件数据。

## 其他实验入口

- `scripts/prepare-ablation.py`：使用相同ELF和profile生成官方对齐设置与1%/5%预算的对照。
- `scripts/collect-environment.py`：记录处理器、工具版本、Linux与PMU可用性。
- `scripts/test-alignment.py`：完整的13类正确性检查。
- `scripts/test-upstream-case.sh`：运行新增汇编用例的全部RUN组。
- `scripts/start-linux-build.py`、`scripts/run-linux-pipeline.py`：本项目使用的后台断点构建和实验管理入口，可保留对象文件与已完成阶段。

## 补充偏斜负载验证

保留 `workloads/frontend-skewed.cpp`、`scripts/prepare-skewed.py` 和 `scripts/report-statistics.py`，用于复现已执行的轻量对照。准备脚本现仅生成交付镜像工具支持的7个策略变体，`--legacy`保留兼容，默认行为同样是legacy；不需要地址感知草案补丁。

首批结果在评测目录 `04_已测程序与实验数据/evidence/supplementary/skewed-legacy-20261124`，原始数据未重跑、未删除不利轮次。默认配置0个候选；后续修正实验确认这是官方“严格大于8倍”热度筛选的边界问题，而不是16 KiB尺寸保护。该批15轮计时未检出稳定差异，不能用于判断地址感知方案的优劣。

2026-12-06的三项补充实验不重建BOLT，只使用镜像内现成的两套工具，原始数据在评测目录 `results/` 下：

- `guard-scan-20261206`：真实库五档门槛扫描。sqlite在8 KiB门槛出现56个候选，.text减少0.040%–0.053%；zstd直到门槛归零才出现34个候选，减少0.295%。
- `skewed-iter16-20261206`：内层迭代由8改为16后候选1536个，.text由96096降至80032字节（-16.72%）；21轮配对计时仍未检出提速（中位0.9988，区间[0.9853, 1.0142]）。
- `power-81-20261206`：frontend-large 81轮重测，中位0.99948、区间[0.99841, 1.00258]，均值区间[0.9940, 1.0183]仍含1。

三项实验的方法与完整结果见评测目录 `BOLT补充实验报告.docx`，修订后的四条结论已并入设计报告。提交镜像未重建，镜像内的旧说明不包含这批补充实验。

准备新一轮轻量实验时，在本project目录创建单独输出目录，可通过宿主机挂载使用镜像工具，例如（复现16次迭代批次）：

```sh
mkdir -p results
docker run --rm --platform linux/amd64 -v "$PWD:/work:ro" -v "$PWD/results:/results" -w /work bolt-course:submission python3 scripts/prepare-skewed.py --legacy --iterations 16 --train-rounds 1000 --test-rounds 10000 --output /results/skewed-new
```

该命令重新准备程序和profile，不自动计时。后续沿用scripts/benchmark.py与report-statistics.py，保持新结果和历史记录分开。镜像内的工具和初次交付文档未变；最新报告以评测目录02_设计文档为准。地址感知草案与未采用说明已移出当前目录留档，不属于正式补丁。

每次准备实验都使用新的输出目录，避免profile累积。开发版patch保存在 `patches/history/budget-v1.patch`；开发与最终测试采用不同输入，不将二者耗时直接相减计算修订收益。

## 评测目录中的交付位置

- `patches/bolt-optimization.patch`：已测正式补丁。
- `../../05_Docker镜像/docker-image.tar.gz`：可直接导入的镜像。
- `../../02_设计文档/design-report.docx`：唯一正式设计报告（本仓库根目录的文件名为 `设计文档.docx`，内容相同）。
- `../../04_已测程序与实验数据`：程序、profile、原始计时和验证证据。
- `../../01_作业题目`、`../../06_教师课堂材料`：题目与教师资料。
- 评测目录顶层的`SHA256SUMS`：当前全部文件校验清单。

LLVM许可见 `docs/third-party-licenses/LLVM.txt`，负载来源与许可见 `docs/third-party-sources.md`。项目相对所审查BOLT基线的机制区别和检索范围见 `docs/02-mainline-audit.md`，不宣称已穷尽全球论文与全部历史方案。
