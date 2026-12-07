# BOLT 主线初步审查

## 审查基线

- Commit: `249c0fc18a453e69d8e016e1283377a7c4847074`
- Date: `2026-11-17`

## 已确认的基本块布局能力

`bolt/lib/Passes/BinaryPasses.cpp` 中的 `--reorder-blocks` 已支持：

- `none`
- `reverse`
- `normal`
- `branch-predictor`
- `cache`
- `cache+`（已弃用并映射到 `ext-tsp`）
- `ext-tsp`
- `cluster-shuffle`

因此，简单增加一种 ExtTSP 包装或重新命名现有策略不构成新优化。

## 已确认的基本块对齐能力

`bolt/lib/Passes/Aligner.cpp` 和 `bolt/lib/Utils/CommandLineOpts.cpp` 已提供：

- `--align-blocks`
- `--block-alignment=<N>`
- 隐藏选项 `--align-blocks-threshold`
- 隐藏选项 `--align-blocks-min-size`

现有实现的核心规则是：

1. 仅处理具有有效 profile 且 CFG 简单的函数；
2. 以“基本块执行次数 / 函数执行次数”作为热度门槛；
3. 避免对高频 fall-through 目标进行可能无益的对齐；
4. 对所有通过条件的基本块使用同一个固定对齐边界；
5. 单个基本块的填充上限取 `alignment - 1` 与块大小的较小值。

## 当前可见空白

在上述基线的 BOLT Pass、选项和测试中，暂未发现以下机制：

- 面向整个函数或二进制的对齐填充预算；
- 根据热度和预期收益动态选择不同对齐宽度；
- 对候选基本块进行收益/代价排序后再分配 padding；
- 与 profile 可靠度联动的保守回退策略。

以上只能作为候选研究空间，不能仅凭关键词检索就认定创新。锁定方案前还需检查相关提交、issue、论文以及相邻 LLVM 组件。

## 相关实现的区别

主线 BinaryEmitter.cpp 已有 --pad-funcs-before，可人为在函数前添加指定数量的 padding。它用于函数级布局控制，与本项目按 profile 对函数内基本块分配受限 padding 预算的策略不同。不能将“新增 padding”本身作为创新点。

相关 LLVM 讨论 https://discourse.llvm.org/t/rfc-lld-feature-for-controlling-for-code-size-dependent-measurement-bias/83334 指出布局扰动会改变观测性能。这要求实验固定公共布局选项、报告离散程度，并避免仅根据单次最快运行判断优化有效。

## 2026-11-02 之后的 BOLT 提交检查

已拉取并检查从 2026-11-02 到基线日期的 BOLT 相关提交。期间的主要变化集中在：

- instrumentation 的批量指令插入和原子区域保护；
- AArch64 分支松弛与 PC-relative 引用修复；
- RISC-V 冷跳转桩及 ELF 标志处理；
- 异常展开、vtable、veneer 和日志文字修复。

该时间段内未发现针对“预算约束的自适应基本块对齐”的实现提交。后续仍需继续检查早期历史、开放 PR、issue 和论文，不能把这次时间窗口检查当作最终创新性证明。

## 2026年11月24日补充检索

通过GitHub连接器检索llvm/llvm-project中的PR，查询包括 `"align-blocks"`、`"BOLT" "padding" "budget"` 和 `"BOLT" "alignment" "threshold"`，每次返回最多10项。第二组查询未返回结果。与本项目较接近的返回项包括：

- [PR 204902](https://github.com/llvm/llvm-project/pull/204902)：将既有对齐选项集中并通过BinaryContext传递，属于接口整理。
- [PR 210634](https://github.com/llvm/llvm-project/pull/210634)：bolt-align将两个二进制的函数位置尽量对齐，以控制测量中的布局差异，目标不同。
- [PR 227324](https://github.com/llvm/llvm-project/pull/227324)：JITLink分配地址时遵守块对齐，属于发射正确性修复。

这些返回项未描述按函数内累计填充预算、以taken-entry密度排序分配基本块对齐的策略。该结论限于固定基线源码和已查看的检索结果，不能扩大为所有论文或所有历史实现中从未出现过此类方法。本项目的区别点应表述为对所审查BOLT主线的策略扩展，而不是宣称提出全新组合优化算法。

## 检索记录表

| 日期 | 范围 | 查询词或检查对象 | 结果摘要 | 判断 |
|---|---|---|---|---|
| 2026-11-17 至 2026-11-24 | 固定基线源码 `249c0fc18a453e69d8e016e1283377a7c4847074` | `--reorder-blocks`、`--align-blocks`、`--align-blocks-threshold`、`--align-blocks-min-size`、`--pad-funcs-before` | 已确认现有热度筛选、固定边界对齐、单块上限和函数级 padding 能力 | 未发现函数内累计预算与候选排序机制 |
| 2026-11-02 至 2026-11-17 | BOLT 相关提交窗口 | instrumentation、AArch64 分支松弛、RISC-V 冷跳转桩、展开与日志修复 | 主要变化不涉及预算约束对齐 | 该窗口未发现同机制提交 |
| 2026-11-24 | GitHub PR 检索 | 三组查询合并结果，具体查询见前节 | 返回 PR 204902、210634、227324 等 | 分别为选项整理、二进制对齐与 JITLink 发射修复，目标不同 |
| 2026-11-24 | GitHub PR 检索 | `BOLT padding budget` | 未返回结果 | 未发现直接同名词条 |
| 2026-11-24 | GitHub PR 检索 | `BOLT alignment threshold` | 返回若干与选项或阈值相关的条目 | 未见函数内预算分配策略 |
| 2026-11-24 | 公开讨论 | LLVM Discourse 布局测量偏差 RFC 83334 | 提示布局扰动会影响观测性能 | 用于约束实验方法，不作为本项目创新证据 |

说明：以上记录来自已执行的源码阅读和 PR 检索，查询条数受检索接口返回上限约束。结论仍限定为“所审查主线与所列检索结果中未见相同机制”，不宣称覆盖全部论文、历史版本或未公开实现。

