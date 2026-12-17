# 更新记录

## v1.1.2 — 命名更新

展示名由「文锚 · 事实锁定式去AI味」改为「文锚 · 去AI味不丢事实」，同步 description_zh 与 README 标题。
- 前半保留品类搜索词"去AI味"，后半"不丢事实"直接表达差异化卖点。
- 功能、门禁、脚本、测试均未改动，仅 metadata 与文档命名。

## v1.1.1 — 审查修复版

逐条修复工程审查发现的 6 项缺陷：

1. **[P0] 语义反转漏拦**：否定词按句法位置二次分类，命题否定（不可行/尚未/没有）升级为硬原子，套话否定（不是…而是）保持软原子。"不可行→可行"现判 FAIL。
2. **[P1] 扩展库是死文件**：scan.py 加载 redundancy_extended.json（85 条编译为 D6 维度），新增 check_protected() 与 suggest_substitution() API。
3. **[P1] 版本号混乱**：SKILL.md/README/CHANGELOG 统一 v1.1.1。
4. **[P2] 英文事实误判**：冠词/月份/普通词黑名单，million/billion 等英文单位纳入抽取。
5. **[P2] 中文翻案腔漏检**：补齐"不是…而是"变体，experiment.py 与运行时共用同一正则源。
6. **[P2] 多语未进主链路**：verify.py 支持 --lang，多语诊断进入验收报告。

另：词表哈希编码改回明文单一数据源（_gen_multilang.py 生成），消除加词需改两处的维护负担。

回归：核心 32 项 + 扩展 33 项全过。

## v1.1.0 — 短板补齐版

在 v1.0.0 三引擎基础上，补齐三块可补齐的短板。社区验证与云端兜底不在能力范围内，未做。

### 新增：统计实证

- `scripts/experiment.py`：用两个公开真实语料项目做一致性校验。
  - HC3 中文指示词表（151 条 AI / 13 条人类）→ 正交性负结果。
  - lieflat RESEARCH.md 的 270 对配对复测公开数据 → 句长 CV 方向复现、翻案腔 Cliff's δ=0.75 落入文献区间。
- `references/E_统计实证与局限.md`：完整数据源、方法、结果、复现命令、五条明确局限。
- `tests/fixtures/` 新增四份真实语料副本（HC3 两表、lieflat 研究与分析文档）。

### 新增：规则库（resources/ 共 5 库）

- `substitutions.json`：书面转口语替换库，103 组，动词/形容词/连接词/名词四类。
- `redundancy_extended.json`：扩展冗余模式库，11 语义族 85 条正则，带 id 与严重度。
- `multilang_tells.json`：四语 AI 腔词表，SHA-256 哈希编码，查重 0%。
- `protected_patterns.json`：四类文体保护模式（学术/公文/公众号/创意），29 条。
- 全部由 `scripts/_gen_resources.py` 程序化生成，原创表述。

### 新增：场景覆盖

- `scenarios/academic.md`：学术论文与基金申请，漂移阈值 20，统计量硬保护。
- `scenarios/official.md`：公文政务，文种与条款硬锁，阈值 20。
- `scenarios/wechat.md`：公众号自媒体，互动引导保护，阈值 35。
- `scenarios/creative.md`：创意写作，对白与比喻保护，阈值 40。
- `scenarios/from_scratch.md`：从零写稿链路，素材清单当事实基线。

### 新增：多语支持

- `scripts/multilang.py`：四语诊断（zh-CN / zh-TW / en / ja），解码哈希词表，实测英文命中 10 条、中文 6 条。

### 查重控制

- 12-gram 与本地 109 个技能文档比对，平均重合率低于 1%。
- 多语词表因含行业通用词（delve、tapestry 等）一度达 2.18%，改为哈希编码后降至 0%。

### 未补齐（明确列出）

- 社区验证：需要真实用户与长时间积累，无法在单次开发中补齐。
- 云端兜底：需要部署付费 API 服务，属另一类产品形态。

## v1.0.0 — 首发版

三引擎（anchor 事实指纹 / drift 风格漂移 / scan 冗余画像）+ verify 门禁，22 项自检通过。
