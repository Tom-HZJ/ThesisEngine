# dev.1 质量关卡：运行与输入契约

这不是自动科研评审器或 Word 生成器。程序执行确定性规则，报告 `passed`、`errors`、`metrics`、`human_review_required: true`。退出码 0 仅表示当前机器规则通过，1 表示失败或输入/依赖异常。保留日志并修复，不允许把空模板或未执行检查认作完成。

## 证据审查

在新论文工作区（不在公开源码仓库）运行：

```sh
python scripts/quality_gate.py evidence . literature/evidence.json
```

证据检查只用 Python 标准库。证据文件使用 UTF-8；PDF/Excel 原件应另存，生成保留出处、版本、具体页码/表格/段落位置的文本记录，并在人工审查时比对原件。文件必须位于项目内，登记原始字节的 SHA-256。CSV 可作工作索引，机器审查以 evidence.json 为准。真实研究不可用下列模拟样本替代。

**演示数据（完全人工构造）**：`literature/source.txt` 内容为 `Synthetic fixture: reference group A has 10 records.`。用以下命令得到实际文件哈希：

```sh
python -c "import hashlib; from pathlib import Path; print(hashlib.sha256(Path('literature/source.txt').read_bytes()).hexdigest())"
```

填写 evidence.json（将 SHA256_FROM_COMMAND 替换为实际值，示例不是有效科研证据）：

```json
{
  "sources": [
    {
      "id": "S1",
      "file": "literature/source.txt",
      "sha256": "SHA256_FROM_COMMAND",
      "kind": "SYNTHETIC",
      "scope": "group A",
      "locator": "synthetic fixture"
    }
  ],
  "claims": [
    {
      "id": "C1",
      "chapter": "chapters/01.md",
      "text": "【模拟】A组包含10条记录。",
      "kind": "SYNTHETIC",
      "scope": "group A",
      "source": "S1",
      "quote": "group A has 10 records.",
      "locator": "line 1",
      "support": "direct",
      "reviewer": "fixture author"
    }
  ]
}
```

正文源文件 `chapters/01.md`：

```md
# 第一章 演示
【模拟】A组包含10条记录。 [[claim:C1]]
```

- 实际使用时，每行登记一条待核关键主张，ID 为英文字母、数字、下划线或连字符。章节文件为 chapters/ 下的直接 Markdown 文件；每个 ID 仅出现一次；文本与台账严格匹配。保留源文件标记，生成交付副本时删除标记。正文引用及参考文献著录仍需人工核验。
- 来源和主张类型须一致：PUBLISHED、REFERENCE、MEASURED、COMPUTED、SYNTHETIC；scope 是独立审查后统一的研究对象/范围 ID。模拟主张必须带【模拟】，data/simulated 路径不得宣称真实来源。PROPOSED 必须带【拟议】，BLOCKED 不允许通过。
- locator 记录 DOI、数据库编号、实际文件出处或引用定位。quote 必须在源文本中确实存在。support=direct 和 reviewer 代表已经有人实际审查支持关系，不是程序推断出的结论。间接或不支持的主张要修订、限定或保持阻塞。
- unmarked_lines 只计数未标记非空正文行，不判断是否含有未登记主张。程序无法发现所有漏登事实、伪造 DOI、同时篡改台账和来源、错误填写 support、统计错误或引用语义错配。作者和独立审查者必须继续核验。自动检查通过不能代表学术合规。

## 实际渲染 PDF 排版检查

用学校批准的模板生成 Word，更新目录并通过 Word/LibreOffice 实际渲染为 PDF。先确认独立的标题清单、级别、目录顺序及页码规范；不要从待验收 PDF 提取“预期”答案。

```sh
python -m pip install -r requirements-layout.txt
python scripts/quality_gate.py layout output/thesis.pdf context/layout-profile.json
```

layout-profile.json 示例（按实际论文调整）：

```json
{
  "cover_pages": 1,
  "front_titles": ["摘要", "ABSTRACT"],
  "toc_title": "目录",
  "header_pt": 80,
  "footer_pt": 69,
  "headings": [
    {"text": "第一章 引言", "level": 1},
    {"text": "1.1 研究背景", "level": 2},
    {"text": "第二章 方法", "level": 1},
    {"text": "参考文献", "level": 1}
  ]
}
```

目前仅支持可提取文字的 PDF、单行点线引导符目录（正文标题 1-3 级，标题文本唯一）、预先确认的前置部分、连续大写罗马数字前置页码与正文从 1 开始的连续阿拉伯数字。页眉/页脚裁切尺寸使用 PDF point；先根据正式模板确认页眉页脚区域，不能裁掉正文。支持目录自然跨页，不支持双面印刷故意留白、扫描件、长标题跨行、其他页码方案或图形目录；需扩展配置和测试，不能擅改院校要求来通过检查。

检查包括：封面无页脚、正文无空白文本页、目录标题唯一无“续”、摘要及章各自起页、目录与正文分离、前置及正文页码连续、所有预期目录条目顺序及页码匹配实际标题所在页面。Word 原生目录域、字体、公式、图表、行距、页眉页脚样式、图形页及逐页视觉审查不属于此程序的保证范围。

PDF 依赖 PyMuPDF 1.26.7 单独安装，未在本仓库捆绑。该项目采用 AGPL/商业双许可（https://github.com/pymupdf/PyMuPDF）；发布分发方式和本仓库许可证须在正式发布前核查。

## 回归

源码仓库运行 `python -m pip install -r requirements-layout.txt` 和 `python -m unittest discover -s tests -v`。独立测试生成合成 PDF，原课题及原始论文只在本地离线复测，不推送。
