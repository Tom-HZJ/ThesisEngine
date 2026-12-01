---
name: thesis-layout
description: 研究生论文格式规范、自动目录、分节页码、Word/PDF 生成及实际渲染验收。
---
先确认学校官方模板，记录 context/layout-standard.md。使用独立确认的 layout-profile.json、标题样式、自然跨页目录、摘要/目录/各章/参考文献独立起页、正确的罗马及阿拉伯编号。保护原文。按 ENGINE_GUIDE.md 执行 python -m scripts.build_thesis . output/draft-01，输出目录不得存在。必须实际渲染、迭代目录、核对所有页码及标题书签，不合格时修复或阻塞。当前只支持有限纯文本格式，不得为通过工具而删除图表、公式、脚注或改动预期目录。逐页视觉核验、Word/WPS 原生打开、字体与学校规范仍是独立验收；记录限制及交付文件。
