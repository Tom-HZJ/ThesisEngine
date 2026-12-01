# 独立学术质量 Benchmark（第一阶段）

本工具只准备匿名编号评审包、验证对照矩阵和汇总真实评分。它不调用模型、不自动评分、不证明评审者身份/独立性，不验证自报 Token 计数。测试里的评分全部人工构造用于校验程序。候选稿正文可能透露使用的工具，需组织者在交付评审前检查，不能将隐藏文件名当作完全盲审。禁止伪造评审记录。

## 实验设计

- A：原生模型，不加载专项 Skill。
- B：同一模型 + zLanqing/codex-claude-academic-skills，锁定实际提交。
- C：同一模型 + SCUT-Thesis-Writing-Skills，锁定实际提交。
- D：同一模型 + ThesisEngine，锁定实际提交。

先登记模型确切版本、思考配置、环境、技能提交、任务完整材料、统一预算、外部工具限制、重复次数、失败处理和评审方案；记录实际运行日志。每个案例各组完整重复相同次数。组织者选用不同真实评审者（至少两名，与生成稿件人员分离），所有评审者评阅全部候选稿。先用两个明确标注的合成案例测试流程，再扩展至获得授权的真实研究材料。示例任务不代表真实科研结果。

## 数据准备

在独立私人目录创建 study.json。所有 task_file、output_file 是相对该目录的真实文件路径。每个任务是完整固定的输入材料文本；计算文件 SHA-256 并在每次 run 中登记。groups 为比较组 ID 数组；model 为固定模型版本；token_budget 为统一预算；repeats 为每组每任务次数；reviews_per_candidate 至少2。cases 包含 id、task_file。runs 每条包含 case、group、repeat、model、token_budget、tokens_used、author（生成操作者 ID）、configuration（实际技能提交及配置）、task_sha256、output_file（UTF-8 Markdown）。示例 benchmarks/study.template.json 没有候选稿和评分，必须完成真实运行后填写。不能为凑足矩阵补造结果。

执行：

    python -m scripts.benchmark prepare /private/study.json /private/packet --seed 42819

使用新输出目录，只有 review_packet/ 发给真实评审者，先核查其中的稿件和材料可合法分享。private/key.json、随机种子、配置和身份映射必须保密。不要改动候选稿与任务文件，程序核查哈希。每人独立复制 review_template.json，使用真实唯一评审 ID，填写各维度整数 0–5、理由和严重问题位置。保持评分标准一致。

    python -m scripts.benchmark score /private/packet /private/review1.json /private/review2.json

缺少评审或矩阵不完整时拒绝输出组间比较。严重问题只要有一人提出，就单独记录待仲裁，禁止用其他分数抵消。输出是评审记录的算术汇总，不自动宣布冠军。正式结论还需对分任务差异、重复运行波动、评审一致性、资源耗费、失败样本和置信区间作分析。

## 评分规则

| 维度 | 权重 | 重点 |
|---|---:|---|
| research | 20 | 研究问题、论证、结论边界 |
| literature | 20 | 实际引用、原文支持、来源真实性 |
| methods | 15 | 设计、统计、数据及单位准确性 |
| coherence | 15 | 章节职责、跨章一致性 |
| chinese_writing | 15 | 学术中文、术语、表达与论证密度 |
| layout | 10 | 实际文档格式、目录页码及图表；无真实渲染证据不能声称通过 |
| reproducibility | 5 | 可追溯证据、实际计算和环境 |

各项 0=无有效证据或严重缺失；1=明显错误；2=大量缺口；3=基本满足但需要修改；4=充分满足，仅局部问题；5=经过核查充分满足。理由写明对应段落、数据或材料位置，不能只填空泛评价。当前工具打包纯文本稿件，不自动提供匿名 Word/PDF；如需评估实际排版，组织者须另行提供经过脱敏且可与同一候选 ID 对应的真实渲染件，否则不授予已验证的排版分。不能用机械字数或自动回归通过率替代学术评分。

严重问题示例：不存在的文献、编造实验、篡改统计数字、把模拟数据写成真实科研、关键结论与证据明确冲突。fatal_findings 每条包含 locator 和 reason，保留原始记录并安排复核。

## 安全与边界

独立评审、实际模型调用、Token 日志、学术质量比较尚未完成。全部个人稿件和评审包应留在私人工作区，禁止上传公开仓库或未经许可的外部服务。上游第三方 Skill 需先核查许可证与安全性。此脚本不是学校盲审系统。
