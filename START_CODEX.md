# Codex 启动指令（整合体验版）

请把当前已初始化的目录作为独立研究生论文工作区。先读取 AGENTS.md、ENGINE_GUIDE.md、ARCHITECTURE.md、.agents/skills 的五个核心 Skill。验证实际可调用的技能与本机环境；无法原生加载时说明并显式阅读，不假报成功。运行 python -m scripts.doctor；先在独立演示目录验证实际 Word/PDF 生成。

保护已有论文原稿，不覆盖，不上传个人研究材料到公开仓库。先确认课题、学校规范、作者确认的目录、已有文献与真实实验材料；将缺失事项写入 context/progress.md。由 thesis-orchestrator 总控，thesis-literature 查证文献，thesis-writer 组织分章论证，thesis-review 执行学术及结构审查，thesis-layout 执行文档生成与排版验收。唯一机器台账 literature/evidence.json；不得编造实验、题录、支持关系或审查人。严格检查证据及实际渲染后再交付；真实语义、统计与视觉核验仍需另行完成。各阶段记录命令、证据、错误、版本、下一步，恢复新对话时先读取进度。

已有论文时先读 INTAKE.md，使用 python -m scripts.intake_docx 进行只读盘点及原稿完整备份；复杂资产必须单独处理，不把盘点报告当成已完成转换或已审核正文。

文献模块按 LITERATURE.md 执行：默认零必填账号和 API Key；公开题名、DOI、PMID 和可公开检索词使用 scripts.literature_catalog，未核验、冲突、更正均保留待查。需要深入分析的原文由用户合法提供，通过 scripts.intake_pdf 本地导入。不得自动获取受限全文、伪造已读状态或把题录匹配当作语义支持。确认相关原文后再进入原 JSON 学术证据门。

中文写作优先读取 thesis-writer/references 的分章、学科及修订保真规则。允许在自然段中对照多个真实来源，按 ENGINE_GUIDE.md 记录附加证据及对应句子。参考文献按学校要求选择 GB/T 7714 版本，运行 BIBLIOGRAPHY.md 的可选 CSL 预览，作者确认后再更新正式著录。勿用字数、测试通过或格式标准替代学术质量。
