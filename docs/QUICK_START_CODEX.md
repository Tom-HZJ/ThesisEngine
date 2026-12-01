# Codex 使用与故障处理

## 0. 先体验，再导入个人资料

在本地终端或让 Codex 执行：

```sh
git clone https://github.com/Tom-HZJ/ThesisEngine.git
cd ThesisEngine
python -m pip install -r requirements.txt
python -m scripts.doctor
python -m scripts.demo ../thesis-demo --render
```

需要 Python 3.10+、LibreOffice Writer、中文字体。依赖建议安装在单独虚拟环境。Python 命令因系统而异：Windows 可尝试 py -3，macOS/Linux 可尝试 python3。不自动修改系统配置，不要求 GitHub 写入权限。诊断程序只检测依赖存在性，不能证明字体或 Codex 原生 Skills 已加载。实际渲染由 demo 验证。

演示通过后，检查 ../thesis-demo/output/demo/thesis.pdf 和 thesis.docx、layout-report.json、evidence-report.json。演示完全模拟，不要把它作为正式论文使用。

旧版使用者请重新克隆 main，而不是把此前的仓库历史合并到当前版本。私人研究工作区与原稿单独保存，不要推送到公共仓库。

## 1. 初始化自己的项目

```sh
python scripts/init_project.py ../my-thesis
```

在 Codex 打开新建的 my-thesis，而不是 ThesisEngine 源码目录。读取 START_CODEX.md；先列出实际可识别的 Skills、学校要求、已有材料和阻塞项，不直接生成不存在的实验结果。旧工作区先备份，创建新的 JSON 工作区迁移，不能把 CSV 和 JSON 台账混用。

## 2. 可以直接发给 Codex 的指令

请按照项目 START_CODEX.md、ENGINE_GUIDE.md、AGENTS.md 和 .agents/skills 工作。首先检查我的操作系统、Python、LibreOffice、中文字体、项目文件以及 Skills 是否实际可调用。先验证模拟示例，再保护并导入我的论文材料。使用 evidence.json 为唯一机器审查台账，按我确认的目录和学校规范组织章节。真实数据和模拟材料严格分离。禁止编造科研结果、文献和审查记录。保留原稿，保存失败证据，定位根因，不通过就修复或明确阻塞。

## 3. 常见故障

| 现象 | 优先核查 |
|---|---|
| Python 找不到 | python --version / python3 --version / py -3 --version，选择 Python 3.10+ |
| No module named docx 或 fitz | 确认当前 Python 环境，再用该解释器安装 requirements.txt |
| LibreOffice not found | 安装 LibreOffice Writer，确认 soffice 可执行；doctor 也检查常见 Windows/macOS 路径 |
| 中文乱码或版式不同 | 核对实际安装字体，先看模拟 PDF；不要将字体存在检测当作视觉验收 |
| 目标目录已存在 | 选择一个全新的目标路径，禁止覆盖 |
| evidence gate 失败 | 保存 JSON 错误码，按 ENGINE_GUIDE.md 修复源文件、引用、标记或审查记录；禁止伪造批准 |
| ambiguous_legacy_ledger | 备份旧 CSV 工作区，重新初始化 JSON 工作区；重新核验迁移材料 |
| Crossref 403/429/超时 | 未核验；按合法来源人工复核或稍后重新执行，不假报成功 |
| Codex 没识别 Skills | 核对当前打开目录与 .agents/skills；未原生加载时可显式阅读规则，但必须注明未验证原生调度 |
| 目录/章节检查失败 | 保持确认后的标题清单，检查真实渲染，不可反向修改期望结果绕过错误 |

## 4. 反馈

请提供操作系统、Python 版本、Git 提交 SHA、实际执行命令、完整脱敏错误及 doctor 输出。仓库是公开的：不要在 Issue 中上传个人论文、未发表实验数据、账号、密钥和完整私有路径；必要时用人工构造的最小复现样例。可在 https://github.com/Tom-HZJ/ThesisEngine/issues 提交软件问题，或把脱敏错误发给维护者。

## 5. 当前边界

这是纯文本、三级标题及独立数字编号引用的基础生成器。复杂表格、图片、公式、脚注、特殊院校模板尚待实现；请保留原内容并明确阻塞。PDF 的机器验收不是 Word/WPS 原生验收、论文盲审或学校合规证明。

## 已有论文
先读 docs/INTAKE.md（新工作区内为 INTAKE.md），备份和只读盘点，不自动覆盖或转换原稿。

## 文献核验和论文 PDF

新用户无需申请数据库账号或 API Key。先根据 LITERATURE.md 运行公开题录查询；无法找到时保留未核验状态，由 Codex 通过公开期刊/高校页面补充查找。用户自己合法获取需要阅读的 PDF，填写 manifest 后进行本地导入。不得自动下载受限全文，也不得把上传或首篇匹配当作全文阅读完成。现有论文材料、私人查询及导入报告不得提交公开仓库。

## 学术写作与引用著录

先读 thesis-writer/references 的学科、章节、保真规则；将证据准备、实际写作和审查分开。需要规范著录时，安装可选 Pandoc 并按 BIBLIOGRAPHY.md 生成预览。不可自动覆盖已审查的参考文献。
