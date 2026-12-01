# ThesisEngine 开发约束
- 本仓库是通用模板及工具的源码仓库，不存放用户论文、实验数据、密钥或受限文献。
- 新论文使用 `python scripts/init_project.py <仓库之外的新目录>`；不要在源码仓库中写作。
- 修改不得破坏学术诚信、证据追踪、真实计算、双质量门原则。
- 不得伪造回归、Codex 调度或院校合规结果。每次修改执行 `python -m unittest discover -s tests -v`。
- 第三方授权未核查前不得复制第三方 Skills 或未经授权的材料。
- dev.1 质量关卡契约见 docs/QUALITY_GATE.md；先安装已审查的可选 PDF 依赖再跑全量测试。不得用缺失依赖或人为修改测试期望值掩盖失败。

## Public-source privacy gate
Before any commit, review staged paths and contents. Never commit user-provided manuscripts, screenshots, thesis outlines, names, unpublished research, derived drafts, private paths, hashes of private documents, or case-specific logs. A public paper may inform an independently chosen benchmark only with source links, usage rights and recorded provenance. Do not treat permission to process a user's research privately as permission to publish. Only project-authored code/docs and independently designed public-source or synthetic fixtures may enter the public repository. Keep user-specific work entirely outside this repository. Do not merge obsolete pre-cleanup branches or archives back into public history. Consult docs/PRIVACY.md and NOTICE.md. Original project code is AGPL-3.0-or-later; check third-party notices and licenses before reusing code.
