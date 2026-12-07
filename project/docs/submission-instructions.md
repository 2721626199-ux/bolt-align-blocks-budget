# 提交内容与复现

实验结论：正式2%预算配置将大工作集合成微基准的代码体积减少17.52%。两个真实库负载与两个非目标控制输入的可执行代码保持官方版本不变。计时未检出一致方向效应：frontend-large 81轮重测的中位区间为[0.99841, 1.00258]，均值区间[0.9940, 1.0183]仍含1，1%–2%的均值差异不确定；也未证明该策略优于直接关闭对齐。三项补充实验（真实库门槛扫描、偏斜负载迭代数修正、81轮统计功效重测）的方法与结果见BOLT补充实验报告.docx，修订后的结论已并入设计报告。

docker-image.tar.gz 是已构建并检查的 linux/amd64 镜像。该镜像构建于2026-11-24，不包含2026-12-06的三项补充实验；补充实验只使用镜像内现成工具，原始数据在评测目录 results/ 下（打包提交时收入 sources-and-evidence.zip），复现命令见project/README.md。导入后可直接执行负载校验：

    docker load -i docker-image.tar.gz
    docker run --rm --platform linux/amd64 bolt-course:submission

镜像内 /project/prepared 含原始、官方BOLT、新策略三套负载及训练profile，/project/evidence 含原始计时数据、统计结果、环境和正确性报告。默认命令核对实际二进制哈希和三组输出，不会将新测量冒充原实验结果。

如需对包内相同二进制重新计时，可在创建空目录 results 后运行以下命令。输出写入该目录；Docker引擎和宿主机应保持空闲。CPU编号需位于容器允许的范围内，以下使用0。

    docker run --rm --platform linux/amd64 -v "$PWD/results:/project/results" bolt-course:submission python3 scripts/benchmark.py prepared/manifest.json --output results/repeat --repeats 15 --cpu 0 --with-placebo

该命令只重复计时。若要从源码重新编译、采集profile和运行全部实验，请按源码包README操作。重新测量值可能因主机与虚拟机环境而变化。

sources-and-evidence.zip 含源码patch、构建工程、带校验值的第三方源码归档、脚本、原始证据和已测二进制。完整重建流程见解压后的 project/README.md。

bolt-optimization.patch 另以独立文件提供，可直接在指定LLVM主线commit上检查并应用；源码包内保留同一份副本。

设计与实验说明见 design-report.docx。性能结论仅适用于报告所述环境和输入。硬件PMU未暴露的虚拟机没有硬件缓存/分支计数器结果，不以零值代替。

SHA256SUMS 用于核验以上文件。较大的镜像归档可通过网盘随源码与文档一起提交。
