# ThesisEngine architecture

| 层级 | 责任 | 可追溯产物 |
|---|---|---|
| 总控 | 确认学校规范、研究目标、目录、事实、状态 | AGENTS.md、context/、进度记录 |
| 文献与数据 | 公开题录核验、用户合法提供原文、证据定位与阅读状态 | reference-metadata.json、evidence.json、本地原件 |
| 科研工具 | 按学科实际计算、统计、绘图 | 脚本、版本、参数、日志、结果 |
| 写作 | 学术论证、专业语言、自然段多来源关联、跨章一致性 | chapters/*.md、统一术语与引用 |
| 学术门 | 证据归属、统计口径、数据/语义保真、引用关系 | 审查记录、待核事项 |
| 文档门 | 原生 Word 目录、实际 PDF 渲染、分页及目录核验 | DOCX/PDF、质量报告 |
| 人工验收 | 作者、导师及独立评审核实 | 实际评分、修订及最终验收 |

五个项目级 Skills：thesis-orchestrator、thesis-literature、thesis-writer、thesis-review、thesis-layout。唯一机器证据输入为 JSON；旧 CSV 工作区迁移须备份及重新审查。

证据类型：PUBLISHED（公开研究）、REFERENCE（参考数据）、MEASURED（真实测量）、COMPUTED（实际计算）、SYNTHETIC（明确模拟）、PROPOSED（拟议）、BLOCKED（阻塞）。后两类不伪装成已完成结果。题录存在、原文取得、阅读范围及引用语义批准相互独立。

写作首先考虑研究问题与证据层级，再处理学术语言和格式；保留修改前后版本，不以字数或工程测试数衡量学术质量。多来源自然段采用 ENGINE_GUIDE.md 的附加证据契约。引用著录采用固定公开 CSL 样式和本地 Pandoc/citeproc；Zotero 为可选互操作。正式生成前经作者核验题录、阅读相关原文、审查证据，不自动批准。复杂文档、原生 Word/WPS 和实际独立专家评审仍需验证。

公开开发与用户论文工作区严格隔离，公开测试使用独立选择的出版资料或合成输入。未经单独授权的任何真实学生资料，包括题目、目录、派生案例、截图、哈希和日志，不进入公共源码、测试、CI、Issue、PR 或 Release。详见 docs/PRIVACY.md。自研代码 AGPL-3.0-or-later，第三方文件保留原许可。
