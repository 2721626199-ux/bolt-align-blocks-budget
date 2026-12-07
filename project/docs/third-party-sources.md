# 测试负载的第三方来源

## SQLite 3.54.1

- 官方归档：https://www.sqlite.org/2026/sqlite-amalgamation-3540100.zip
- SHA256：0a9c8e34352dad46006aa82836d5383bff9dc6bc9ce5a60553c05aa30e6ad1f9
- 许可：SQLite 公开领域声明，保留归档内的原始声明。
- 使用方式：将未修改的 sqlite3.c 与 workloads/sqlite-driver.c 编译为同一个 ELF，测试内存数据库建表、索引和分组查询。该驱动是项目自建，数据库实现来自上游。

## Zstandard 1.5.7

- 上游：https://github.com/facebook/zstd/tree/v1.5.7
- 归档：https://codeload.github.com/facebook/zstd/tar.gz/refs/tags/v1.5.7
- SHA256：37d7284556b20954e56e1ca85b80226768902e2edabd3b649e9e72c0c9012ee3
- 许可：归档包含 LICENSE/COPYING，按上游 BSD/GPL 双重许可条款使用，保留全部原始许可。
- 使用方式：以自建驱动调用上游压缩和解压 API，每次执行检查解压数据与输入逐字节一致。

## 负例

workloads/memory-control.c 是自建合成负载，不是第三个真实应用。它通过依赖指针追踪增加内存访问开销，用来检验适用边界。报告必须区分这三类负载，不能将合成负例描述成生产应用。

## 指令工作集控制实验

workloads/frontend-pressure.cpp 为自建的受控微基准。它在一个函数内展开多个数据相关的小循环，使用不同常数避免被折叠为相同代码。编译时关闭循环展开，使基本块填充的空间代价更容易观察。large 与 small 使用不同数量的循环位置，但调整外层轮数使总内层迭代次数一致。

这两个输入用于比较较大与较小的活跃指令工作集，不能冒充两个真实应用。早期开发实验同时训练两条路径；最终实验分别训练large与small，独立测试改变种子和循环次数。结果必须结合真实库负载和内存访问负例解释。

## LLVM工具许可

提交工程与镜像中的 docs/third-party-licenses/LLVM.txt 保存固定版本的LLVM许可文本。补丁中的LLVM源码文件保留Apache 2.0 with LLVM Exceptions声明。

## 复现原则

供应商归档一并保存在 workloads/vendor，实验准备脚本校验 SHA256 后再使用，后续实验不需要在线获取这些源码。最终镜像必须包含这些归档和驱动。基准不要求使用最新库版本；LLVM BOLT 则严格固定在项目指定的主线 commit。
