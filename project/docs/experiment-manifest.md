# 性能实验输入格式

使用 scripts/benchmark.py 加载 JSON，commands 必须是参数数组。

    {"workloads": [{"name": "real-workload", "cwd": "/absolute/data/path",
      "commands": {
        "original": ["/path/to/original", "test-input"],
        "baseline": ["/path/to/baseline", "test-input"],
        "candidate": ["/path/to/candidate", "test-input"]}}]}

示例只说明格式，不是已完成的真实实验。三个程序必须已使用相同 profile 和公共 BOLT 选项生成；训练输入和测试输入分开。输入应使单次测量足够长，减少启动开销影响。

运行：python3 scripts/benchmark.py manifest.json --output results/raw/run01 --cpu 2 --with-placebo

脚本先检查三组 stdout 和退出码，再以固定种子随机轮换顺序测量，默认 15 轮。输出逐次 runs.jsonl 和汇总 summary.json，包括中位耗时、观测范围、配对加速比以及 bootstrap 区间。需要非确定性输出的应用应改为专用语义校验器，不能跳过正确性检查。脚本不提供 PMU 数据，必须另行在实际 Linux 主机采样并保存事件支持情况。

--with-placebo 增加第四个标签，实际运行的仍是同一个官方BOLT二进制，用于估计环境噪声。若同一个程序也出现明显“加速”，则需要重新测量或缩小性能结论，不能把相似量级的策略差异解释成稳定收益。原始数据同时保存子进程CPU时间，辅助识别调度噪声；CPU时间也不是硬件事件计数。
