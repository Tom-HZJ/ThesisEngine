# 可执行引擎使用指南（v0.3.1-dev）

## 从已有模板迁移
先备份论文工作区。新版本的初始化器不会覆盖旧工作区；创建新工作区再按字段迁移，旧证据行不能自动批准。当前支持 UTF-8 单行自然段、三个标题级别（每章一个一级标题）、中英文摘要和数字编号参考文献；复杂表格、图片、公式、脚注、学校专用封面、长标题换行尚未实现，遇到不支持结构应停止并定制，不得删除内容以通过验收。

## 1. 填写研究材料
- context/layout.json：题目和通用样式（非任何学校认证模板）；可配置字体、字号、行距与边距。
- context/abstract_zh.md、context/abstract_en.md：独立摘要。
- chapters/01.md、02.md 等：每个正文段落一行，末尾加唯一标识 `[[C:claim01]]`；标题使用 #、##、###，标题不得重复。
- literature/references.txt：每条参考文献一行，形如 `[1] 作者. 题名...`；正文采用单条编号 `[1]`，暂不支持范围与作者年份制。
- literature/evidence.csv：每个段落对应一行；所有路径使用相对工作区的路径。source 必须指向实际可读、已合法取得的本地证据文件；locator 记录原文位置、DOI/网址或数据定位。scope、allowed_claim、prohibited_extension 用于记录支持条件、段落原文（含引用号、不含标记）及不得外推的范围。kind 支持 PUBLISHED、REFERENCE、MEASURED、COMPUTED、SYNTHETIC；模拟源必须位于 data/simulated/，模拟段落必须明确写“模拟”或 synthetic。PROPOSED/BLOCKED 等尚未完成事项暂不能通过此严格交付门。

## 2. 审查与指纹
逐项比较实际原文/数据与段落，核查文献存在性、版本及语义支持、研究对象、单位、统计和引用编号对应关系。由实际审查人确认后才填 APPROVED、reviewer；source_sha256 是本地源文件的 SHA-256。Python 的 engine.evidence.review_fingerprint(row) 接收 CSV DictReader 的一行字典，返回 reviewed_sha256；除该指纹自身外，所有规定字段均被绑定。修改已批准段落、源文件或台账字段后须重新审查，不允许自动批量批准或重签。指纹不是数字签名，不能认证审查人身份；引用题录对应和文献语义真实性仍需人工/独立审查，不能仅依靠编号存在检查。

在工作区运行：

```sh
python -m engine.evidence .
```

退出码 0 表示结构契约通过，不等于文献语义正确或论文盲审通过。非 0 先修复，不要修改测试期望绕过。

## 3. 实际排版
安装 Python 依赖与 LibreOffice（soffice 必须可从 PATH 调用），配置中文字体（推荐 Noto CJK）。

```sh
python -m pip install -r requirements.txt
python -m engine.layout . output/draft-01
```

output/draft-01 必须是新目录。程序先执行证据门，真实渲染并迭代目录页码，成功后写出 thesis.docx、thesis.pdf、evidence.json、layout.json。目录只出现一个标题、前置罗马数字、正文从 1 开始、章节独立起页、目录条目逐项对照真实 PDF 页码和 PDF 书签。若分页不稳定或无法核验则失败，不报告通过。人工逐页视觉复核、Word/WPS 原生打开与院校规范确认仍是独立验收项。

## 安全与授权
不要公开个人工作区。未提供合法来源和实验材料不得伪造。Python 依赖和 LibreOffice 各自按上游许可证使用；PyMuPDF 有 AGPL/商业许可选项，分发及商业集成前核查授权义务。本仓库自身正式许可证仍待维护者确认。此版本不自动下载安装第三方 Skills，也不进行文献下载或模型调用。
