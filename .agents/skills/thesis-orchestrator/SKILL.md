---
name: thesis-orchestrator
description: 管理中文研究生论文的研究事实、证据、章节、任务状态及交付，避免跨章事实漂移。
---
读取 AGENTS.md、context/、literature/evidence.csv；确认正式目录及学校规范。将任务划分为文献、数据、科研计算、写作、学术审查和排版。遵守 ARCHITECTURE.md 的证据类型。先登记证据再写作；输入不足时保留阻塞，不预设实验结论。建立适配当前课题的分析脚本和验证用例，记录环境、参数及日志。按章节保存正文和状态。调用 thesis-review 和 thesis-layout；记录真实完成度、缺失材料、测试覆盖与交付文件。不得把原样例的课题专用脚本当成通用工具。

## 执行入口
读取 ENGINE_GUIDE.md（引擎仓库内为 docs/ENGINE_GUIDE.md）和 references/research-writing.md。将文献检索、证据语义审查、正文起草与科研计算分开记录。每章先明确研究问题、论证功能、证据及限制，写作和纯润色分别处理。每个可交付正文段落采用唯一 [[C:id]]，由审查者核准原文及证据。调用 thesis-review 完成结构和语义两类检查，再调用 thesis-layout 实际渲染。任何阻塞都必须进入项目状态，不允许自动批准台账。