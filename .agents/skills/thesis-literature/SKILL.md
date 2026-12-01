---
name: thesis-literature
description: 中文硕博论文的公共题录检索、DOI/PMID/题名核验、用户原文导入及实际阅读记录。处理综述、参考文献或待核验题录时使用。
---
# 文献身份核验与用户原文

先读 LITERATURE.md（源码仓库为 docs/LITERATURE.md）。默认不需要数据库账户、API Key 或全文购买。只将可公开的题名、DOI、PMID、研究关键词发送到 Crossref、DataCite、Europe PMC。未发表材料、原文、个人数据不发送给公共检索服务。使用 scripts.literature_catalog discover 查找候选；使用 verify 检查 reference-metadata.json。题名、DOI 和可选作者/年份严格匹配；无 DOI 需要唯一准确匹配且有作者与年份，只有相似题名不能批准。保留数据库来源、查询日期、候选记录、冲突、网络失败和更正提示；没有结果不等于文献虚假。必要时借助公开期刊、高校网页人工补充，遵守访问政策，不要求登录，不自动抓取受限全文。

用户自行合法获取需要深入研究的 PDF。填写 pdf-intake-manifest.json，使用 scripts.intake_pdf 在私人目录复制原文、登记 SHA-256 和首页身份信号。FULLTEXT_AVAILABLE 不等于已读；IDENTITY_CANDIDATE 不等于文件身份最终确认。不能用 PDF 中出现的 DOI 或题名直接证明它是目标论文。需实际核对首页、出版版本及正文位置。根据当前任务阅读所需原文，记录阅读范围，未提供的原文标记待补。

本模块自动任务仅核验题录及身份信号，不执行全文 RAG、自动语义裁决或学术批准。写作需要证据时，使用真正读取的原文和用户材料建立 evidence.json，按现有 thesis-review 和 ENGINE_GUIDE.md 审查；缺失原文时不要编写其未证实的结果。保留原文、引用编号、出处、实际阅读范围与限制。仅把实际取得的内容纳入论文，作者及导师负责最后核对。

著录阶段阅读 BIBLIOGRAPHY.md。按学校现行规范选择 GB/T 7714-2025 或 2015 数字编码样式，填写 references.csl.json，使用可选 Pandoc/citeproc 生成参考文献预览。题录原字段、DOI 和引用编号不能由模型补造；先检查首次出现顺序及重复来源，再由作者核对预览。正式 references.txt 改动时同步重新审查证据台账绑定，不能自动重签。
