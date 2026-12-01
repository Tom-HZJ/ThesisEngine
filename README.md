# ThesisEngine

中文硕博科研与论文写作工作流 · **v0.5.2-public-baseline**

面向 Codex 的项目级 Skills、科研证据、中文学术写作、参考文献及 Word/PDF 质量检查。项目的核心验收对象是实际论文写作质量，而不是测试数量、机械字数或界面。当前为开发预览，不是经独立验证的通用学位论文系统。

## 快速开始

需要 Git、Python 3.10+。文档生成还需 LibreOffice Writer 和中文字体（建议 Noto CJK），CSL 著录预览可选 Pandoc/citeproc。

```sh
git clone https://github.com/Tom-HZJ/ThesisEngine.git
cd ThesisEngine
python -m pip install -r requirements.txt
python -m scripts.doctor
python -m scripts.demo ../thesis-demo --render
python scripts/init_project.py ../my-thesis
```

建议使用独立 Python 虚拟环境。目标目录不得已存在。Windows 可使用 py -3，macOS/Linux 可使用 python3。先检查明确标注为模拟的演示，再在 Codex 打开独立 my-thesis 目录，阅读 START_CODEX.md。不要在源码仓库内写个人论文。

## 核心能力

- 五个项目级 Skills：论文总控、文献研究、中文写作、学术审查、排版。
- 公开 Crossref、DataCite、Europe PMC 题录核验，无必填账号/API Key；全文由用户合法提供，本地导入。
- JSON 多来源证据台账、题录和正文引用关联、保真修订。
- 固定 GB/T 7714-2015/2025 CSL 数字编码样式；Zotero 可选 CSL JSON 交换。
- 基础 DOCX/PDF 实际渲染、自动目录与分页核验；原稿只读盘点。
- 独立对照实验准备及评审汇总程序，尚无正式独立论文质量结果。

## 使用文献功能

在初始化后的私人论文工作区：

```sh
python -m scripts.literature_catalog discover "urban surface temperature" --limit 5 --output literature/candidates.json
python -m scripts.literature_catalog verify literature/reference-metadata.json --output literature/metadata-report.json
python -m scripts.intake_pdf literature/pdf-intake-manifest.json intake/papers-01
python -m scripts.bibliography literature/references.csl.json review/bibliography-01 --standard 2025 --project .
```

按院校当前规范选择引用样式；题录匹配不代表语义支持。公开检索仅发送可公开的题录及查询词，不发送私人原文或未发表数据。格式化输出是预览，不自动修改正式参考文献。详见 [文献指南](docs/LITERATURE.md)、[著录指南](docs/BIBLIOGRAPHY.md)、[Zotero 集成方案](docs/ZOTERO_INTEGRATION.md)。

## 质量主线与测试

[主线路线图](ROADMAP.md) · [公开独立测试任务](benchmarks/public-urban-climate/) · [正式写作对照实验协议](docs/WRITING_BENCHMARK.md) · [快速入门](docs/QUICK_START_CODEX.md)。

```sh
python -m unittest discover -s tests -v
```

日常开发分支使用 `work/**`；CI 规则及临时网络故障处理见 [CI 指南](docs/CI.md)。真实回归结果按当前 Git 提交在 [Actions](https://github.com/Tom-HZJ/ThesisEngine/actions) 查看。软件回归使用独立合成夹具和公开题录，写作测试仅使用单独选定的公开资料，不使用用户的私人论文。独立 Codex 多组写作、评审、复杂图表公式脚注及各校正式格式仍待验证。历史工程数据不能当作本提交的学术验收。

## 开源与隐私

本项目自研代码、Skills 及项目原创文档按 AGPL-3.0-or-later 开源：[LICENSE](LICENSE) · [第三方许可与声明](NOTICE.md)。第三方文件各自遵守其原许可。开源授权不包含用户论文、实验、未发表资料、第三方出版物和个人附件。详见 [公开测试与隐私规则](docs/PRIVACY.md)。请从 main 重新克隆干净的公开开发基线，不将本地旧历史合并或推回公共仓库。原稿、研究资料、导入及评审报告均保留在私人工作区。
