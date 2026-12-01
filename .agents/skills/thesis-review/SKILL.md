---
name: thesis-review
description: 审查研究生论文的文献支持、研究对象、统计独立单位、模拟标记、跨章一致性及 JSON 证据门。
---
逐条核查实际来源、原文位置、研究对象、统计口径、数值、适用边界和结论。引用真实性与语义支持分别判断。复算关键结果；模拟数据明确标记；审查控制组、实验记录、摘要与结论一致性。证据采用 ENGINE_GUIDE.md 的 JSON 契约，真实审核后登记支持关系与指纹，不自动批准。执行 python -m scripts.quality_gate evidence . literature/evidence.json --strict，保留结果、退出码、具体失败与修订。严重问题不能用总分抵消。自动规则只检查登记的结构和内容契约，不能证明独立同行评审或学术合规。

本版允许一个自然段绑定多个来源。按 ENGINE_GUIDE.md 为每份来源记录支持该段的具体原句 supported_text、原文 quote、定位、对象范围和外推限制；检查每个引用编号与各自来源匹配。审查指纹绑定全部来源，任一修改重新审查。阅读 thesis-writer/references/revision-fidelity.md 的保真要求，逐项检查语言修改是否改变科学命题；机器锚点不是语义蕴含判断。
