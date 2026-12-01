# ThesisEngine

中文硕博科研与论文写作工作流 · V2.1 迁移基线 · `v0.3.0-dev`

基于项目级 Agent Skills、证据台账、可复现计算，以及学术与排版双重质量门。不是一键代写工具，不生成虚构科研成果。

## 当前状态

公开开发预览版：三份核心 Skills、项目初始化器、空白论文工作区、回归测试。完整案例、原始科研数据、论文和第三方材料不上传。通用计算与排版引擎、Codex 原生调用、跨平台实测、正式发布授权仍待验证。

## 快速开始

需要 Python 3.10+ 和 Git。

```sh
git clone https://github.com/Tom-HZJ/ThesisEngine.git
cd ThesisEngine
python scripts/init_project.py ../my-thesis
```

打开新生成的 `my-thesis` 目录，在 Codex 中读取 `START_CODEX.md` 并执行其启动指令。检查当前 Codex 是否原生识别 `.agents/skills/`，未识别时显式读取技能文件。初始化器不会覆盖现有目录，也不会将论文写入源码仓库。

三份核心 Skills：`thesis-orchestrator`（总控）、`thesis-review`（学术审查）、`thesis-layout`（排版验收）。文献检索、专业计算和 Word/PDF 生成器仍需要按课题适配，当前没有内置通用实现。

## 开发与测试

```sh
python -m unittest discover -s tests -v
```

参阅 [架构](ARCHITECTURE.md)、[发布检查](docs/RELEASE_CHECKLIST.md)、[冻结记录](baseline/SNAPSHOT.json) 与 [英文说明](README_EN.md)。历史案例的通过率不等于本仓库的测试结果。

## 隐私与授权

研究材料默认保存在独立本地工作区；遵守院校 AI 使用政策。不得将模拟数据冒充真实实验。公开源码不等于已授予开源许可：正式许可证由维护者确定后另行加入，第三方内容必须独立核查授权。
