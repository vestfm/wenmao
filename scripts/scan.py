#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""表达冗余扫描 (Redundancy Scanner)

与常见"AI 检测器"的关键区别：
  - 不输出"AI 概率"。任何概率分数都无法跨工具比较，也容易被误当成检测结论。
  - 只输出可定位、可删除、可回标的"表达冗余"清单，按每千字密度归一化。

五个维度：
  D1 铺垫空转   起跑句、假对比、重复标题
  D2 结构惯性   机械三段、句式复读、排比堆叠
  D3 抽象拔高   意义升华、宣传语、模糊归因
  D4 填充拖累   冗余限定、客服腔、免责套话
  D5 排版噪声   装饰粗体、表情、破折号滥用

每条命中带原文片段，供人工判断——命中不等于必须改。纯标准库。
"""

import json
import os
import re
import sys

RES_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "resources")


def _load_json(name):
    p = os.path.join(RES_DIR, name)
    if not os.path.isfile(p):
        return {}
    with open(p, encoding="utf-8") as f:
        return json.load(f)


# P1 接线：扩展库真正加载进运行时，不再是死文件
EXT = _load_json("redundancy_extended.json")
PROTECTED = _load_json("protected_patterns.json")
SUBSTITUTIONS = _load_json("substitutions.json")


def load_extended_patterns():
    """把 11 族 85 条扩展模式编译成可扫描结构。"""
    out = {}
    for fid, obj in EXT.items():
        if fid == "meta":
            continue
        out[fid] = {
            "desc": obj.get("desc", ""),
            "regex": [re.compile(p["regex"]) for p in obj.get("patterns", [])],
        }
    return out


def check_protected(text, scenario):
    """返回命中保护模式的片段，改写时应原样保留。"""
    rules = PROTECTED.get(scenario, [])
    hits = []
    for p in rules:
        for m in re.finditer(p, text):
            hits.append({"pattern": p, "text": m.group(), "pos": m.start()})
    return hits


def suggest_substitution(word, category=None):
    """查询书面→口语替换候选。"""
    if category:
        return SUBSTITUTIONS.get(category, {}).get(word, [])
    for cat in ("verb", "adjective", "connective", "noun"):
        if word in SUBSTITUTIONS.get(cat, {}):
            return SUBSTITUTIONS[cat][word]
    return []


PATTERNS = {
    "D1_铺垫空转": {
        "起跑预告": [r"让我们(?:一起)?(?:看看|了解|探讨)", r"以下(?:是|将)", r"接下来(?:我们|让)", r"在本文中(?:我们)?将"],
        # P2 修复：补齐"不是…而是"变体（这正是实证实验用的翻案腔模式）
        "假对比": [
            r"这不仅?是.{1,18}?更是", r"不只是.{1,18}?而是", r"并非.{1,18}?而是",
            r"这不是.{1,18}?而是", r"不是.{1,18}?而是", r"这?不是.{1,18}?，而是",
            r"与其说.{1,18}?不如说", r"不在于.{1,18}?而在于",
        ],
        "标题复读": [r"本节(?:将)?介绍.{0,12}。下面"],
    },
    "D2_结构惯性": {
        "机械顺序": [r"首先.{0,120}其次.{0,120}最后", r"第一.{0,120}第二.{0,120}第三"],
        "总结套话": [r"总而言之", r"综上所述", r"总的来说", r"归根结底", r"一言以蔽之"],
        "强调连接": [r"值得注意的是", r"需要指出的是", r"不难发现", r"显而易见"],
        "排比堆词": [r"创新.{0,4}突破.{0,4}变革", r"高效.{0,4}便捷.{0,4}智能", r"安全.{0,4}可靠.{0,4}稳定"],
    },
    "D3_抽象拔高": {
        "意义升华": [r"标志着.{0,20}(?:时代|新阶段|里程碑)", r"彰显(?:了)?.{0,12}(?:追求|精神|价值)", r"开启(?:了)?.{0,12}(?:篇章|新纪元)"],
        "宣传形容": [r"堪称.{0,12}(?:天堂|典范|标杆)", r"梦想(?:天堂|之地)", r"强大的(?:功能|能力)", r"完美的(?:体验|方案)"],
        "模糊归因": [r"(?:专家|业内|人士|观察家)(?:认为|指出|表示|称)", r"据悉", r"有消息称", r"普遍认为"],
        "空泛名词": [r"赋能", r"抓手", r"闭环", r"底层逻辑", r"生态(?:系统)?", r"新(?:格局|常态|范式)", r"高质量(?:发展)?"],
    },
    "D4_填充拖累": {
        "冗余限定": [r"在.{0,10}的情况下", r"在.{0,10}的过程中", r"进行了.{0,10}的讨论", r"对.{0,10}进行了"],
        "客服腔": [r"好问题", r"希望这(?:对|能).{0,8}帮助", r"如果您(?:还有|需要)", r"让我知道"],
        "免责堆叠": [r"需要说明的是.{0,20}因篇幅", r"由于.{0,10}限制.{0,10}无法", r"请注意.{0,10}仅供参考"],
        "可能叠加": [r"(?:也许|可能).{0,8}(?:或许|可能)", r"目前(?:暂时)?尚未"],
    },
    "D5_排版噪声": {
        "破折号扎堆": [r"(?:——|--){2,}"],
        "装饰符号": [r"[\u2600-\u27BF\u2705\u2728\U0001F300-\U0001FAFF]{2,}"],
        "机械粗体": [r"\*\*[^*]{1,10}\*\*.{0,4}\*\*[^*]{1,10}\*\*"],
        "感叹叠加": [r"！{2,}|!{2,}"],
    },
}

COMPILED = {}
for cat, groups in PATTERNS.items():
    COMPILED[cat] = {}
    for name, pats in groups.items():
        COMPILED[cat][name] = [re.compile(p) for p in pats]


def scan(text):
    n = max(len(text), 1)
    result = {"char_count": len(text), "dimensions": [], "total_hits": 0}
    total_all = 0

    for cat, groups in COMPILED.items():
        cat_hits = []
        for name, regs in groups.items():
            for reg in regs:
                for m in reg.finditer(text):
                    cat_hits.append({
                        "group": name,
                        "pattern": reg.pattern,
                        "text": m.group()[:60],
                        "pos": m.start(),
                    })
        cat_hits.sort(key=lambda x: x["pos"])
        total_all += len(cat_hits)
        result["dimensions"].append({
            "dimension": cat,
            "hits": len(cat_hits),
            "per_1k": round(len(cat_hits) / n * 1000, 2),
            "items": cat_hits[:40],
        })

    # P1 接线：扩展库作为独立维度 D6 输出，不计入 total（避免与内置模式双计）
    ext_compiled = load_extended_patterns()
    ext_hits = []
    for fid, obj in ext_compiled.items():
        for reg in obj["regex"]:
            for m in reg.finditer(text):
                ext_hits.append({
                    "family": fid,
                    "text": m.group()[:60],
                    "pos": m.start(),
                })
    ext_hits.sort(key=lambda x: x["pos"])
    result["dimensions"].append({
        "dimension": "D6_扩展模式库",
        "hits": len(ext_hits),
        "per_1k": round(len(ext_hits) / n * 1000, 2),
        "items": ext_hits[:40],
        "note": "来自 resources/redundancy_extended.json 的 85 条，独立计不计入总分。",
    })

    result["total_hits"] = total_all
    result["total_per_1k"] = round(total_all / n * 1000, 2)

    # 画像分档：仅为编辑优先级，不代表"AI 概率"
    p = result["total_per_1k"]
    if p < 2:
        band = "A_清爽"
    elif p < 6:
        band = "B_轻度冗余"
    elif p < 12:
        band = "C_明显冗余"
    else:
        band = "D_高度模板化"
    result["profile_band"] = band
    result["disclaimer"] = "本结果属于表达冗余画像，非检测平台结论，不对任何判定结果作保证。"
    return result


def main(argv=None):
    argv = argv or sys.argv[1:]
    if not argv or argv[0] in ("-h", "--help"):
        print("用法：python scan.py <文件> [--brief]")
        return 0
    text = open(argv[0], encoding="utf-8").read()
    r = scan(text)
    if "--brief" in argv:
        print("冗余画像：%s | 命中 %d 处 | 每千字 %.2f" % (
            r["profile_band"], r["total_hits"], r["total_per_1k"]))
        for d in r["dimensions"]:
            print("  %-16s %3d 处 (%.2f/千字)" % (d["dimension"], d["hits"], d["per_1k"]))
    else:
        print(json.dumps(r, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
