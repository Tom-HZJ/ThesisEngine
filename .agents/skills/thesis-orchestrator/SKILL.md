---
name: thesis-orchestrator
description: 管理中文研究生论文的研究事实、证据、章节、任务状态及交付，避免跨章事实漂移。
---
读取 AGENTS.md、context/、literature/evidence.csv；确认正式目录及学校规范。将任务划分为文献、数据、科研计算、写作、学术审查和排版。遵守 ARCHITECTURE.md 的证据类型。先登记证据再写作；输入不足时保留阻塞，不预设实验结论。建立适配当前课题的分析脚本和验证用例，记录环境、参数及日志。按章节保存正文和状态。调用 thesis-review 和 thesis-layout；记录真实完成度、缺失材料、测试覆盖与交付文件。不得把原样例的课题专用脚本当成通用工具。
