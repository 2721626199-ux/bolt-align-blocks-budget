LLVM BOLT 课程项目（一）：预算约束基本块对齐
整理日期：2026年12月7日

一、老师要求的三项交付
1. bolt-optimization.patch：正式代码补丁。
2. docker-image.tar.gz：已构建并验证的linux/amd64镜像，包含官方与修改版llvm-bolt、测试负载、训练profile和测试脚本。
3. design-report.docx：最新版设计文档，包含问题描述、优化设计、实现细节、实验验证和局限性。

二、复核附件
sources-and-evidence.zip：固定版本构建工程、负载源码与第三方归档及许可、测试与统计脚本、已测程序、profile、原始计时、正确性报告和参数对照。另附上游与修改版关键源码对照，以及2026年12月6日三项补充实验的原始数据（results/下：真实库门槛扫描、16次迭代偏斜负载、81轮统计功效重测）。
SHA256SUMS：当前目录文件的SHA256清单（清单自身除外）。

三、导入并检查Docker镜像
在本提交目录运行：
  docker load -i docker-image.tar.gz
  docker run --rm --platform linux/amd64 bolt-course:submission

默认入口检查15个主实验程序的哈希、退出码与输出一致性；这一步不重新计时。镜像内/project/prepared为原始、官方优化和修改版程序，/project/evidence为原始测量和正确性证据。

如需对镜像内相同程序重新计时，在本目录运行：
  mkdir -p results
  docker run --rm --platform linux/amd64 -v "$PWD/results:/project/results" bolt-course:submission python3 scripts/benchmark.py prepared/manifest.json --output results/repeat --repeats 15 --cpu 0 --with-placebo

CPU编号需属于容器允许的集合，新测量与历史数据分开保存。完整源码重建及补充偏斜负载实验，见sources-and-evidence.zip解压后的project/README.md。完整LLVM构建需要网络与足够资源。

四、版本与实验结论
LLVM主线固定commit：249c0fc18a453e69d8e016e1283377a7c4847074，提交日期2026年11月17日。
正式选项：--align-blocks --align-blocks-budget-percent=2；默认最小函数尺寸16384字节，新策略默认关闭。
13类Linux正确性检查与6组新增上游风格测试命令已通过，未声称整个LLVM/BOLT测试集通过。
主实验在目标合成微基准上将.text*从37472降至30907字节，减少17.52%；另外四组输入的可执行段与官方版本相同。
计时未证明稳定提速。81轮重测把frontend-large的配对中位加速比区间收紧到[0.99841, 1.00258]，中位效应在±0.26%以内，可排除3%量级的差异；均值1.00762的区间[0.9940, 1.0183]仍包含1，1%–2%的均值差异未定，且38轮候选更快、43轮更慢。
真实库门槛扫描：sqlite在8KiB门槛首次出现56个候选，.text仅减少0.040%；zstd在16、8、4、2KiB四档均无候选，门槛归零后为34个候选、减少0.295%。
补充偏斜负载在默认门槛下候选为0，已确认是官方严格大于8倍热度筛选边界所致；内层迭代由8改为16后候选1536个、.text减少16.72%，21轮计时仍未检出提速（中位0.9988，区间[0.9853, 1.0142]）。适用、不适用与未验证负载的清单见设计文档第九章。

五、文档和证据版本
正式设计文档以本目录design-report.docx为准（2026年12月7日修订，含有效与无效负载清单、三项补充实验数据）。Docker工具与正式补丁未变，镜像未因后续实验或文档整理重新构建；镜像内旧说明不包含后来新增的偏斜负载实验。三项补充实验只使用镜像内现成工具，未重建BOLT，原始数据在sources-and-evidence.zip的results/下，复现命令见解压后的project/README.md。本次整理未重建镜像，也未重跑主实验。

六、提交方式
本项目已发布于GitHub（2026年12月7日）：

- 仓库（源码、补丁、设计文档、提交说明、校验清单）：https://github.com/2721626199-ux/bolt-align-blocks-budget
- 镜像与证据包（Release附件）：https://github.com/2721626199-ux/bolt-align-blocks-budget/releases/tag/v1.0.0

教师要求于2026年12月20日之前提交，提交链接即上述仓库地址。网盘备份如另有需要，可将本目录完整压缩包上传后另附分享链接；正文以仓库与Release为准。
