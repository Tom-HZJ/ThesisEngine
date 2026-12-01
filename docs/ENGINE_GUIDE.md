# 整合版引擎契约

本版唯一机器证据台账为 literature/evidence.json。旧 CSV 分支与旧 [[C:...]] 标记不兼容；先完整备份并初始化新工作区，再迁移资料与逐项重新审查，不能自动继承批准。不将任何旧的私人科研材料或历史样例复制到公共工程。

## 输入

- context/document.json：title 及可选 style（font、heading_font、western_font、body_pt、line_pt、top_cm、bottom_cm、left_cm、right_cm）。默认是通用样稿，不是学校认证模板。
- context/layout-profile.json：由作者确认的唯一标题列表与级别，含末尾一级“参考文献”；确认封面一页、中文及英文摘要、目录、罗马数字前置页码及阿拉伯数字正文页码。按学校规范调整，当前生成器只支持此类型。header_pt/footer_pt 为 PDF 裁切点数，不能遮挡正文。
- context/abstract_zh.md、context/abstract_en.md、chapters/*.md：UTF-8，每行一个自然段，行末唯一 [[claim:ID]]；每章仅一个开头一级标题，可使用二三级标题。标题顺序与确认的 profile 一致。
- literature/references.txt：每行一个连续编号条目，[1] ...；允许单来源或按下述新契约绑定多个来源；使用 [1][2] 等各自编号，不支持范围和作者年份引用。
- literature/reference-metadata.json：Crossref 核验输入，是编号、doi、title、first_author、year 对象的数组。
- literature/evidence.json：来源数组 sources 和主张数组 claims。源文件必须在工作区内，是 UTF-8 实际取得的证据文本，保留原件位置及来源。来源对象字段 id、file、sha256、kind、scope、locator；引用时另需 reference_number 和 reference_entry（与参考文献行严格一致）。主张字段 id、chapter、text、kind、scope、source、quote、locator、support、reviewer、prohibited_extension、review_sha256。source 绑定来源 id；quote 必须在源文件中存在。真实阅读和审查后才能填写 support=direct、reviewer，并通过 scripts.quality_gate.review_fingerprint(claim,source) 计算指纹。不得自动批准未审内容。见 docs/QUALITY_GATE.md 的旧示例（需补充上述严格字段）；可先用合成 demo 查看完整契约。

证据类型 PUBLISHED、REFERENCE、MEASURED、COMPUTED、SYNTHETIC。模拟文件在 data/simulated/，模拟段落明确带【模拟】。PROPOSED、BLOCKED 不允许通过严格交付门。指纹用于检测内容变化，不认证身份。所有引用、研究方法与结论仍须实际语义审查。

## 运行

在已初始化工作区：

```sh
python -m pip install -r requirements.txt
python -m scripts.doctor
python -m scripts.literature literature/reference-metadata.json
python -m scripts.quality_gate evidence . literature/evidence.json --strict
python -m scripts.build_thesis . output/draft-01
```

题录检查单独报告，不会在生成器里自动联网；题录匹配不证明引文支持或已排除撤稿。网络不可用、无 DOI、更新提示要明确人工复核。生成器先执行严格证据门，实际 LibreOffice 渲染，核验 PDF 书签与独立标题列表，迭代目录页码直至收敛，再执行 PDF 布局门。输出目录必须不存在；生成后保留 Word、PDF 与两类报告。禁止覆盖已有文件。

本版不自动完成专业科研计算、学术语义评审、独立同行盲审、学校模板全部规范、复杂图表公式脚注或 Word/WPS 原生验收。真实论文须继续逐页检查与作者/导师确认。不要将完整研究资料上传公开 GitHub。

## v0.4.0 文献研究与原文提供

阅读 LITERATURE.md；旧 scripts.literature 命令保留用于兼容，新的 scripts.literature_catalog 支持公开题录检索及 DOI/PMID/无 DOI 文献核验。它输出报告，不自动修改 evidence.json，不自动把题录匹配当成正文语义批准。全文由用户合法获取后使用 scripts.intake_pdf 在私人目录复制并检查身份信号；由实际阅读者确认对应关系并读取相关原文，之后按照既有证据契约登记出处与支持范围。

## v0.5.0 多来源自然段（向后兼容）

旧单来源行保持不变。一个自然段确有多个文献来源时，保留原主来源字段并增加 supported_text（精确匹配正文中由主来源支持的片段，包含对应编号）和 additional_evidence 数组。数组每项包含 source、scope、quote、locator、support、supported_text、prohibited_extension；支持关系必须由真实审查者核对。各来源须存在于 sources，类型同一、scope 与该来源一致；每条编号与对应正式著录绑定。模拟和真实来源不得混在同一自然段内。多个编号写作 [1][2]，不支持合并/范围。

对于多来源行，review_fingerprint(row, [primary_source, additional_source_1, ...]) 按登记顺序绑定全部来源元数据。旧行继续使用 review_fingerprint(row, primary_source)。修改来源、锚点、引文或正式著录需重新审查。程序只检查已登记片段、编号、对象与来源哈希，不会推断语义。多来源必须执行 --strict；不能用旧宽松模式绕过。

参考文献格式阅读 BIBLIOGRAPHY.md，先使用 CSL 预览，核对首次引用顺序及题录，禁止自动覆盖正式 references.txt 或批量重签。学术中文写作阅读 thesis-writer 的 references 目录，先检查论证质量和数据保真再进入文档生成。
