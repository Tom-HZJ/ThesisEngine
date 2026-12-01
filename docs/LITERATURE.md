# v0.4.0 文献身份核验与原文接管

## 产品边界

零必填账号、零必填 API Key、不强制额外付费。公开 API 仍可能限流、停机、遗漏中文或旧文献；此工具不保证全库覆盖。它只向固定公共服务发送明确输入的 DOI/PMID/题名或公开检索词，按每来源串行低频请求，短暂退避并保留错误状态；进程内缓存有界。不自动搜索需要登录的数据库、不下载全文、不访问用户 PDF 中的链接。不要将未发表题目、私人研究材料、实验数据或账号写入公开检索词。Europe PMC core 响应可能包含公开摘要，程序只保存规范化题录字段，不将摘要当作全文。

官方接口：Crossref https://www.crossref.org/documentation/retrieve-metadata/rest-api/ ；DataCite https://support.datacite.org/docs/rest-api ；Europe PMC https://europepmc.org/RestfulWebService 。独立实现，未捆绑第三方 Skill 源码或完整论文。RefChecker 的候选比对、多库错误分类与 PaperQA2/GROBID 的职责分离是此前调研参考；本版不引入这些重依赖。

## 1. 查找候选

在独立论文工作区执行：

    python -m scripts.literature_catalog discover "urban surface temperature" --limit 5 --output literature/candidates.json

默认三库分别检索，按 DOI 或 PMID 等标识分组，返回来源和候选题录。--limit 为每来源1-20条，不承诺穷尽检索。可用 --providers crossref datacite europepmc 选择来源。输出路径必须是新文件，避免覆盖。候选均为 DISCOVERED、FULLTEXT_PENDING，不能直接进入正式参考文献。用户和 Codex 根据研究问题筛选；公开查询可使用英文或中文，中文覆盖不足时公开网页人工补充。

## 2. 核验已知文献

填写 literature/reference-metadata.json（数组；number 唯一正整数；title 必填；DOI/PMID、first_author、year 按现有信息提供，不补造）：

    [
      {"number":1,"title":"Climatic comparison of surface urban heat island using satellite remote sensing in Tehran and suburbs","doi":"10.1038/s41598-023-50757-2","first_author":"Zargari","year":2024}
    ]

    python -m scripts.literature_catalog verify literature/reference-metadata.json --output literature/metadata-report.json

有 DOI 时比较给定 DOI 与返回标识、题名、已提供的作者和年份；支持 PMID 检索（Europe PMC）；无 DOI 时要求题名、第一作者（姓或机构名）和年份全部匹配，并且候选身份唯一。只有题名时返回候选，不自动核验。相似度仅供候选排序，不作为自动通过阈值。题名规范化保留内部科学符号。不同库可能共享同一出版记录，不能当作独立论文或证据票数。首作者姓名格式、中文同音/译名、预印本版本和数据库差异可能触发保守人工复核。

| metadata_status | 含义 |
|---|---|
| VERIFIED | 给定字段匹配，未发现已返回的更新提示；不等于全部撤稿风险清除 |
| UPDATE_REVIEW_REQUIRED | 匹配但检出更正、撤稿、版本等更新提示 |
| MISMATCH | 查询到目标标识，但给定题录与其记录存在明确不一致 |
| CONFLICT_REVIEW_REQUIRED | 匹配记录与同标识的其他记录冲突 |
| AMBIGUOUS | 无标识检索出现多个完全匹配候选身份 |
| CANDIDATE_ONLY | 唯一候选但信息不充分 |
| UNVERIFIED | 无匹配或网络/数据库问题，不能断言虚假 |

输出每项候选、匹配字段、来源与状态、更新时间、检索日期和 provider_trace。404 表示该来源未找到，403/429/超时等表示不可用。verify 退出0仅在所有条目 VERIFIED 时成立；其他状态需要复核。旧 scripts.literature 命令仍可使用，报告格式不同。DOI 解析范围是常见标准格式；无 DOI 的 ISBN、中文学位论文等未充分覆盖，需要人工核查。自动著录格式、任意原始参考文献文本解析、正式检索召回率评估尚未实现。

## 3. 用户提供原文 PDF

用户自行通过学校、开放获取网站或其他合法渠道获取所需 PDF。将实际路径与已登记的题录写入 literature/pdf-intake-manifest.json：

    [
      {"file":"papers/example.pdf","reference":{"number":1,"title":"实际论文原始题名","doi":"填写真实 DOI"}}
    ]

file 可以是相对 manifest 所在目录的路径或明确的本地绝对路径；示例中的 DOI 是占位说明，不可直接执行。

    python -m scripts.intake_pdf literature/pdf-intake-manifest.json intake/papers-01

读取用户指定 PDF，不联网；每份最多50 MiB、2000页，每批最多100份、500 MiB。要求新目录，失败不发布部分结果，不覆盖原件。输出原字节副本 ref-0001.pdf 及 intake-report.json；重复文件赋给多个参考编号会被拒绝。通过 PDF metadata title、首页文本及可能出现的 DOI 给出 IDENTITY_CANDIDATE、TITLE_MATCH_ONLY 或 MANUAL_REVIEW_REQUIRED。首页中的 DOI 也可能属于其他被引用文献，因此这些是人工身份确认的信号，非最终鉴定。扫描件、缺失题名、复杂编码、DOI 识别局限需要人工确认。工具不会执行 PDF 动作、跟踪链接或提取附件，不是完整 PDF 安全扫描器；只导入可信来源的文件。

FULLTEXT_AVAILABLE 仅表示原文已取得；read_completed=false、citation_reviewed=false 始终保持，直到实际人员核验和阅读。报告不自动修改 evidence.json 或文献清单。按现有 Skill 阅读实际需要的原文，核对版本和相关段落后记录来源、范围及引用支持。没有原文的研究结论保持待补。PDF、报告、原文和私人研究资料留在用户工作区，不提交公开 GitHub。

## 4. 验证

本地回归使用人工构造的 API 响应与实际生成的合成 PDF。单独的 literature-catalog-live workflow 使用公开已知 DOI/PMID/题名检查 Crossref、DataCite、Europe PMC 真联网。成功状态只覆盖实际烟测案例；不能据此宣称所有文献或中文学位论文均可核验。实际结果查看对应提交的 Actions。全文语义判断、真实学术写作 Benchmark、正式院校合规仍为独立主线任务。

## 临时网络错误与重试

公共请求超时12秒；首次失败后最多额外重试两次，默认等待1秒、2秒。对临时网络/连接异常及408、429、500、502、503、504退避，并遵守可解析的 Retry-After（超过10秒则停止并保留失败）。403/404、TLS 校验错误、格式错误不自动重试。耗尽后保持 UNAVAILABLE/UNVERIFIED，不能视为文献虚假或核验通过。CI 触发规则见源码仓库 docs/CI.md。
