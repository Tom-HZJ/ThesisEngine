# Zotero 互操作方案（可选，不改变论文质量主线）

## 公开上游
- 官方源代码说明：https://www.zotero.org/support/dev/source_code ，主体代码 AGPLv3，个别文件另有许可证。
- 桌面端 https://github.com/zotero/zotero ；浏览器采集 https://github.com/zotero/zotero-connectors ；题录转换 https://github.com/zotero/translators ；PDF阅读 https://github.com/zotero/reader ；Word集成 https://github.com/zotero/zotero-word-for-windows-integration ；CSL样式 https://github.com/citation-style-language/styles ；引用处理 https://github.com/juris-m/citeproc-js 。
- Zotero 标准数据格式说明：https://www.zotero.org/support/dev/data_formats 。CSL JSON 支持导入与导出。
- 实际查阅 Zotero translators 的 CSL JSON.js，固定提交 b8ffbf0fae5f4017ecf6250b95072e25ca7f6d5d，blob 38e71beeec55ee2188599e89c828723b6c34a8ba。该转换器以 CSL 对象导出，存在已有 citation key 时将其用作 id。未复制该 AGPL 源码，也未引入 Zotero 运行时。

## 推荐方案
1. 现阶段通过 CSL JSON 交换，不要求安装 Zotero。使用者已用 Zotero 时，可选择其文献并导出 CSL JSON，在独立论文工作区检查原题录和引用顺序，再填入 references.csl.json。没有 Zotero 的用户继续使用 Crossref/DataCite/Europe PMC 公共核验及用户自行提供 PDF。
2. 当前 bibliography.py 对稳定 id、字段及数字编号顺序有保守约束。Zotero 导出的 id 可能是 URI、数字或 citation key，需人工确认映射为符合当前工具约束的本地稳定 ID；原始 Zotero 导出文件保留不变。不能将导出顺序假定为正文首次引用顺序，不得静默丢失作者、题名、DOI、版本、文献类型。完整导入适配器和真实 Zotero 往返测试尚未开发。
3. 示例文件 benchmarks/public-urban-climate/references.csl.json 为三条公共文献题录，可在 Zotero 中用 File → Import 导入，或供当前 Pandoc/citeproc 引擎进行 GB/T 7714-2015/2025 著录预览。此文件由本项目根据公开题录组织，不是从运行中的 Zotero 实际导出的文件；不能宣称已经通过 Zotero 桌面往返测试。
4. 后续如需要更省事的文献库交互，再考虑 Zotero Local API（https://www.zotero.org/support/dev/web_api/v3/local_api）。本地地址 localhost:23119/api/，须用户在 Zotero 高级设置中允许其他应用通信；优先只读、用户指定范围、不上传到云端。不要直接操作 Zotero SQLite 或附件目录，不自动执行写入、删除或同步。真实 API 访问及权限测试尚未做。写入在支持版本中需独立授权。

优先复用成熟接口与合规开源组件，不无必要 Fork 整个 Zotero；允许采用 AGPL 代码，但须保留版权、许可证、修改声明并履行适用源码提供义务；不强制用户开通云账户、购买存储、授权全文下载或共享个人文献库。第三方组件的实际复用需分别审查许可证。ThesisEngine 自研代码采用 AGPL-3.0-or-later，见 LICENSE 与 NOTICE.md。Zotero 管理文献不是论文语义或质量评审工具；题录、全文阅读、引用支持和作者核实继续保持独立。优先把时间用于真实写作及独立对照验证。
