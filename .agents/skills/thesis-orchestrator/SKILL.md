---
name: thesis-orchestrator
description: 管理中文研究生论文研究事实、证据、章节、任务状态及交付；协助新用户启动、诊断和恢复。
---
先读取 AGENTS.md、ENGINE_GUIDE.md、context/、literature/evidence.json，确认学校规范和正式目录。执行 python -m scripts.doctor，原生 Skill 加载和字体另行确认。新用户先用独立合成演示验证环境。唯一机器台账为 JSON，旧 CSV 工作区须备份后迁移。按任务调用 thesis-literature、thesis-writer、thesis-review、thesis-layout；科研计算按学科适配。先登记真实证据再写作，缺失材料记录阻塞。按章节保存正文、术语、进度、错误、审查版本及下一步。严格证据门、实际 PDF 渲染、独立语义与人工审查均不能跳过。不得虚构数据、结论、测试或声称原生多技能调度已经验证。

写作阶段重点采用 thesis-writer 的章节论证、学科规则及修订保真参考。先对具体段落的材料和论证质量验收，再生成文档。参考文献格式由学校规范决定，阅读 BIBLIOGRAPHY.md，保留预览和作者确认。不得以工程测试数或机械字数作为学术质量评分。
