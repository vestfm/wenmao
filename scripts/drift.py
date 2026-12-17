#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""风格漂移检测 (Voice Drift Detector)

回答一个现有工具都不回答的问题：改完之后，读起来还是同一个人写的吗？

本模块不判断"像不像 AI"，只比较"改前 vs 改后"的七个可计算风格量：
  1. 平均句长       2. 句长变异系数(CV)   3. 段落密度
  4. 标点节奏向量   5. 功能词密度         6. 第一人称密度
  7. 具体词密度（数字/专名/感官动作占比）

输出漂移幅度与方向，供人判断"是否改过头"。纯标准库。
"""

import json
import re
import sys
import statistics

SENT_END = re.compile(r"[。！？!?；;]+|\.(?=\s|$)")
PARA_SPLIT = re.compile(r"\n\s*\n|\n")

FUNC_WORDS = (
    "的|了|和|是|在|有|也|就|都|而|及|与|或|一个|一种|一些|这个|那个|"
    "因此|但是|然而|此外|首先|其次|最后|总之|综上|值得|注意|需要|可以"
)
RE_FUNC = re.compile(FUNC_WORDS)

FIRST_PERSON = re.compile(r"我|我们|俺|本人|咱")
CONCRETE = re.compile(r"\d|[A-Z][a-z]|\u201c|\u300a|看|听|闻|摸|拿|放|走|跑|敲|按|写|读|试|改")

PUNCT_SET = "，。！？；：、,.!?;:()（）\u201c\u201d"


def _sentences(text):
    parts = [p.strip() for p in SENT_END.split(text) if p.strip()]
    return parts


def _paragraphs(text):
    return [p.strip() for p in PARA_SPLIT.split(text) if p.strip()]


def profile(text):
    sents = _sentences(text)
    paras = _paragraphs(text)
    lens = [len(s) for s in sents] or [0]
    n = max(len(text), 1)

    mean_len = statistics.mean(lens)
    cv = (statistics.pstdev(lens) / mean_len) if mean_len else 0.0

    punct = {c: text.count(c) for c in PUNCT_SET if text.count(c)}
    punct_vec = {c: round(v / n * 1000, 2) for c, v in punct.items()}

    func_density = round(len(RE_FUNC.findall(text)) / n * 1000, 2)
    fp_density = round(len(FIRST_PERSON.findall(text)) / n * 1000, 2)
    concrete_density = round(len(CONCRETE.findall(text)) / n * 1000, 2)

    long_ratio = round(sum(1 for x in lens if x > 60) / len(lens), 4)

    return {
        "char_count": len(text),
        "sentence_count": len(sents),
        "paragraph_count": len(paras),
        "avg_sentence_len": round(mean_len, 2),
        "sentence_len_cv": round(cv, 4),
        "long_sentence_ratio": long_ratio,
        "paragraph_density": round(len(paras) / n * 1000, 2),
        "punct_per_1k": punct_vec,
        "function_word_per_1k": func_density,
        "first_person_per_1k": fp_density,
        "concrete_per_1k": concrete_density,
    }


def _rel_diff(a, b):
    """相对差异，分母取两者较大值，避免小数当分母放大噪声。"""
    denom = max(abs(a), abs(b), 1e-9)
    return abs(a - b) / denom


def drift(before, after):
    pb, pa = profile(before), profile(after)

    scalar_keys = [
        "avg_sentence_len", "sentence_len_cv", "long_sentence_ratio",
        "paragraph_density", "function_word_per_1k",
        "first_person_per_1k", "concrete_per_1k",
    ]
    scalars = []
    for k in scalar_keys:
        d = _rel_diff(pb[k], pa[k])
        scalars.append({
            "metric": k,
            "before": pb[k],
            "after": pa[k],
            "relative_diff": round(d, 4),
            "direction": "up" if pa[k] > pb[k] else ("down" if pa[k] < pb[k] else "same"),
        })

    all_punct = set(pb["punct_per_1k"]) | set(pa["punct_per_1k"])
    punct = []
    for c in sorted(all_punct):
        x, y = pb["punct_per_1k"].get(c, 0), pa["punct_per_1k"].get(c, 0)
        punct.append({"mark": c, "before": x, "after": y, "diff": round(y - x, 2)})

    weights = {
        "avg_sentence_len": 0.20,
        "sentence_len_cv": 0.15,
        "long_sentence_ratio": 0.10,
        "paragraph_density": 0.15,
        "function_word_per_1k": 0.15,
        "first_person_per_1k": 0.10,
        "concrete_per_1k": 0.15,
    }
    score = sum(weights[s["metric"]] * min(s["relative_diff"], 1.0) for s in scalars)
    score = round(score * 100, 2)

    if score < 15:
        level, advice = "低", "风格基本保持，可交付。"
    elif score < 30:
        level, advice = "中", "局部节奏变化，通读确认是否仍像同一作者。"
    elif score < 50:
        level, advice = "高", "风格明显漂移，建议回退部分改写。"
    else:
        level, advice = "严重", "几乎换了一个人写，必须复核是否改过头。"

    return {
        "drift_score": score,
        "level": level,
        "advice": advice,
        "metrics": scalars,
        "punctuation": punct,
    }


def main(argv=None):
    argv = argv or sys.argv[1:]
    if not argv or argv[0] in ("-h", "--help"):
        print("用法：python drift.py <原文> <改稿> [--profile]")
        return 0
    b = open(argv[0], encoding="utf-8").read()
    if len(argv) >= 3 and argv[-1] == "--profile":
        print(json.dumps(profile(b), ensure_ascii=False, indent=2))
        return 0
    a = open(argv[1], encoding="utf-8").read()
    print(json.dumps(drift(b, a), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
