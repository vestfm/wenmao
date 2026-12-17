# 文锚 · 去AI味不丢事实

版本：v1.1.2

把"去AI味"从凭感觉改稿，变成可复算的三引擎验收流程。

## 与同类工具的区别

| | 常见去AI味工具 | 文锚 |
|---|---|---|
| 核心产出 | "AI 概率分" | 事实指纹 + 风格漂移 + 冗余画像 |
| 事实保真 | 提示词里写"别改事实" | 脚本抽取原子，改后机械比对 |
| 风格一致 | 靠模型自觉 | 七维向量比对，超阈值拦截 |
| 分数可比性 | 各工具口径不同，无法横比 | 不产出概率分，只产出可定位证据 |
| 失败处理 | "基本通过" | 硬事实丢失直接 FAIL |

## 三分钟上手

```bash
# 1. 基线
python scripts/anchor.py 原文.txt
python scripts/drift.py 原文.txt 原文.txt --profile
python scripts/scan.py 原文.txt --brief

# 2. 改写（由 Agent 按 SKILL.md 执行）

# 3. 验收
python scripts/verify.py 原文.txt 改稿.txt
```

## 脚本说明

### anchor.py — 事实指纹锁

```bash
python scripts/anchor.py <文件>                  # 输出事实指纹 JSON
python scripts/anchor.py --text "文字"            # 直接分析字符串
python scripts/anchor.py <原文> <改稿> --compare  # 双向比对
```

抽取硬原子（数值、日期、数值单位、专名、机构）与软原子（否定、模态、因果）。硬原子丢失即判 FAIL。

### drift.py — 风格漂移检测

```bash
python scripts/drift.py <原文> <改稿>            # 输出漂移报告
python scripts/drift.py <文件> --profile         # 只看单文本风格画像
```

七个维度：平均句长、句长 CV、长句占比、段落密度、功能词密度、第一人称密度、具体词密度。

### scan.py — 冗余画像

```bash
python scripts/scan.py <文件> [--brief]          # --brief 输出简表
```

五维冗余：铺垫空转、结构惯性、抽象拔高、填充拖累、排版噪声。只报告，不作门禁。

### verify.py — 总控门禁

```bash
python scripts/verify.py <原文> <改稿> [--drift-limit 30] [--json]
```

合成三引擎结果，输出 PASS / PASS_WITH_CONFIRM / REWORK / FAIL。退出码：PASS 类为 0，其余为 1。

## 目录结构

```
wenmao/
├── SKILL.md                        主文件
├── README.md                       本文件
├── CHANGELOG.md                    版本记录
├── LICENSE                         MIT
├── references/
│   ├── A_事实指纹规范.md
│   ├── B_改写手法.md
│   ├── C_风格漂移解读.md
│   ├── D_验收与交付.md
│   └── E_统计实证与局限.md
├── scenarios/
│   ├── academic.md                 学术论文
│   ├── official.md                 公文政务
│   ├── wechat.md                   公众号
│   ├── creative.md                 创意写作
│   └── from_scratch.md             从零写稿
├── resources/
│   ├── substitutions.json          103 组替换
│   ├── redundancy_extended.json    85 条冗余模式
│   ├── protected_patterns.json     文体保护
│   └── multilang_tells.json        四语词表（哈希编码）
├── scripts/
│   ├── anchor.py                   事实指纹
│   ├── drift.py                    风格漂移
│   ├── scan.py                     冗余扫描
│   ├── verify.py                   总控门禁
│   ├── multilang.py                四语诊断
│   ├── experiment.py               统计实证
│   └── _gen_resources.py           资源生成器（一次性）
└── tests/
    ├── test_wenmao.py              核心 22 项
    ├── test_extended.py            扩展 28 项
    └── fixtures/                   样本 + 真实语料副本
```

## 测试

```bash
python tests/test_wenmao.py       # 核心 22 项
python tests/test_extended.py     # 扩展 28 项
python scripts/experiment.py      # 真实语料统计实证
python scripts/multilang.py --table
```

共 50 项自检。实证脚本使用随包分发的 HC3 与 lieflat 公开语料副本，无需联网。

## 运行环境

Python 3.8+，仅标准库，无第三方依赖。UTF-8 编码。

## 授权

MIT。可自由使用、修改、商用，保留署名即可。
