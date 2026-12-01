# 上游参考与许可证登记（2026-12-01）
本轮仅吸收设计思路并独立实现，不引入第三方 Skill 源文件、脚本或参考资料。以下路径为查阅入口；未完成全仓库代码审计、固定提交锁定或第三方原生运行测试。

| 项目 | 实际查阅范围 | 许可状态 | 吸收机制 |
|---|---|---|---|
| https://github.com/zLanqing/codex-claude-academic-skills | README、research-writing-skill/SKILL.md、LICENSE | 根 MIT；嵌入外部资源须另外核查 | 写作、计算、文档分工与论证结构 |
| https://github.com/Tianyuai/SCUT-Thesis-Writing-Skills | README、scut-thesis-writing/SKILL.md、LICENSE | 根 MIT | 主张证据矩阵、按需加载、渲染审计 |
| https://github.com/moewu325-hue/chinese-academic-writing-skills | README、skills/academic-researcher/SKILL.md、LICENSE | 根 MIT；README 报告 v2026.10.21 | 来源阅读范围、适用条件、语义核查与修订保真 |
| https://github.com/Findddx/codex-cn-paper-skills | README、word-academic-docx-cn/SKILL.md | LICENSE 查询返回 404，许可未确认 | 结构化 Word、保护原稿、交付验证 |

现有 V2.1 离线归档仅作参考与历史回归，不上传原论文或课题数据。第三方 Python 和 LibreOffice 依赖独立安装，不捆绑其源码、二进制或字体；按各自许可处理。未来若直接复用第三方实现，先固定版本、核查来源及安全性并保留法定声明。ThesisEngine 本身仍待维护者确定正式开源许可证。
