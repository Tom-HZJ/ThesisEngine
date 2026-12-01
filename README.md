# ThesisEngine

中文硕博科研与论文写作工作流 · V2.1 冻结基线 · **v0.3.1-dev**

面向 Codex 的项目级 Agent Skills、科研证据台账、可执行证据审查、可复现计算与文档双质量门。当前是公开开发预览，不是一键代写工具或已验证的通用学位论文系统。

## 快速开始

需要 Python 3.10+ 和 Git。生成 Word/PDF 还需 LibreOffice、中文字体和 Python 依赖。

```sh
git clone https://github.com/Tom-HZJ/ThesisEngine.git
cd ThesisEngine
python scripts/init_project.py ../my-thesis
cd ../my-thesis
python -m pip install -r requirements.txt
```

在 Codex 打开工作区，读取 START_CODEX.md 和 ENGINE_GUIDE.md。先确认题目、目录、院校规范、合法原始材料及真实实验数据。三个核心 Skills 协作，原生加载仍需验证。新工作区默认不覆盖，不存放在源码仓库内。

填写并真实审查材料之后，执行：

```sh
python -m engine.evidence .
python -m engine.layout . output/draft-01
```

输出 Word、PDF、证据结构报告与实际页码核验报告。完整输入契约、审查指纹与已知限制见 [ENGINE_GUIDE](docs/ENGINE_GUIDE.md)。

## 本版测试

```sh
python -m unittest discover -s tests -v
```

Linux 本地实测 23 项通过（6 初始化、15 证据、2 渲染测试）；55 个目录条目、12 页基础样稿及 42,735 汉字的 48 页人工机械压力测试，包含明确标注的模拟数据和故障注入。不是学术质量盲审或第三方 Skill 对照实验。[实际测试报告](docs/TEST_REPORT.md) · [来源及许可记录](docs/UPSTREAM_REVIEW.md) · [GitHub Actions](https://github.com/Tom-HZJ/ThesisEngine/actions)。

## 边界

当前渲染器只支持纯文本段落、三级标题、摘要、数字编号参考文献及有限 A4 样式；复杂图表、公式、脚注、长标题换行、正式高校模板、文献自动检索、科研专用计算、Codex 原生端到端执行及 Windows Word/WPS 兼容性未验证。审核指纹能发现指定字段及来源文件变化，不认证审查人身份或文献语义。不得自动批准未审材料；作者、导师与院校要求是最终边界。

原 V2.1 案例、个人材料和未授权第三方内容保持离线。公开源码不等于已授予开源许可，项目许可证仍待维护者确定；第三方依赖须按其许可证使用。
