# 参考文献著录：固定 CSL 样式预览（v0.5.0）

## 标准选择

国家标准 GB/T 7714-2025 于2025-12-02发布，2026-07-01实施，全部代替 GB/T 7714-2015。来源：https://openstd.samr.gov.cn/bzgk/std/newGbInfo?hcno=C6CE52E55AC09B9C79A20AEA77CEDD14 。具体学校如有过渡要求或补充规范，应以当前适用的正式模板为准。国家标准平台未公开完整正文，本工具不声称通过全条款认证。

不重复编写著录规则：采用 Zotero/CSL 公开样式库中的 GB/T 7714-2015、2025 中文顺序编码制样式。固定上游提交 92058423c6cc23b030b5de741ac89a3a90194225，样式内标明 CC BY-SA 3.0，保持不修改、不捆绑，运行时只从固定公共 URL 获取并核查 Git blob SHA-1，记录 SHA-256 和许可。上游：https://github.com/citation-style-language/styles/tree/92058423c6cc23b030b5de741ac89a3a90194225 ；样式目录：https://www.zotero.org/styles?q=7714 。第三方样式独立按其许可使用。Pandoc/citeproc 为可选本地依赖，不要求账号或 API Key，不上传论文。无网络时可提供同一版本的本地 .csl；哈希不同则拒绝，不悄悄使用其他规则。

## 输入

在已初始化私人论文工作区填写 literature/references.csl.json。输入为按确认的既有编号顺序排列的 CSL JSON 数组，每项有稳定 id、type、原题名、真实作者、issued、相应出版字段。姓名以 family/given 或 literal 保存，不根据姓氏猜名。以下是真实题录示例的一部分，作者应按来源补全，不能把“等”作为真实作者字段：

    [
      {"id":"vaswani_preprint","type":"article","title":"Attention Is All You Need","author":[{"family":"Vaswani","given":"Ashish"},{"family":"Shazeer","given":"Noam"},{"family":"Parmar","given":"Niki"},{"family":"Uszkoreit","given":"Jakob"},{"family":"Jones","given":"Llion"},{"family":"Gomez","given":"Aidan N."},{"family":"Kaiser","given":"Lukasz"},{"family":"Polosukhin","given":"Illia"}],"issued":{"date-parts":[[2017,6,12]]},"publisher":"arXiv","URL":"https://arxiv.org/abs/1706.03762","accessed":{"date-parts":[[2026,12,1]]},"language":"en"}
    ]

引用日期应填写实际访问日。示例来源为 arXiv 公共记录；正式出版与预印本是不同版本，按实际阅读版本著录。支持常见期刊、图书/析出文献、会议、学位论文、报告、标准、网页、数据集、预印本的保守 CSL 输入子集。作者、年份和关键字段缺失时要求补充，不自动编造。对无责任者作品、特殊出版状态、学校自定义样式等尚未全面支持；必要时通过学校规范人工处理。

## 生成与检查

本地安装可信 Pandoc（含 citeproc，建议先查看 pandoc --version），再运行：

    python -m scripts.bibliography literature/references.csl.json review/bibliography-01 --standard 2025 --project .

必须明确选择 2015 或 2025。首次调用只会下载固定样式文件，不向外部发送题录或正文；离线传 --style-file 指定同版本本地 CSL。目标目录必须不存在。

输出：
- references.preview.txt：按给定顺序生成的编号著录，每条一行。
- bibliography-report.json：样式版本与哈希、稳定 ID 到编号映射、实际引用首次出现顺序、未定义及未使用编号、警告、人工审查标记。

项目扫描中英文摘要及章节，接受 [1][2] 形式，重复引用保留原号；范围 [1-3] 与合并标记 [1,2] 暂不支持。首次出现顺序与已确认编号不一致时报告失败，不自动改号。正式摘要能否出现引用、编号起点等服从学校要求。仅执行格式预览不等于真实题录核验。先运行 LITERATURE.md 的公开核验并阅读用户提供的原文。作者确认后再将预览合入正式 literature/references.txt，更新来源记录的 reference_entry 并重新审查指纹。原文件永不自动覆盖。当前 Word 生成器支持普通数字编号文本，不完整保留 CSL 富文本、斜体和上标；著者-出版年制、注释制及复杂学校差异仍需适配。

## Zotero 交换

可选的 Zotero CSL JSON 导入/导出与后续本地 API 方案见 [ZOTERO_INTEGRATION.md](ZOTERO_INTEGRATION.md)。参考独立公开城市气候测试的题录样例。当前仅支持确认过的 CSL 输入子集，未验证真实 Zotero 桌面往返，不能自动重编号或批准引用。
