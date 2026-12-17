#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""扩展自检：实证、多语、资源库、场景文件。"""

import os
import sys
import json
import glob

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import experiment
import multilang

passed = failed = 0


def check(name, cond, detail=""):
    global passed, failed
    if cond:
        passed += 1
        print("  PASS  " + name)
    else:
        failed += 1
        print("  FAIL  " + name + ("  -> " + detail if detail else ""))


print("== 1. 统计实证 ==")
a = experiment.experiment_a()
b = experiment.experiment_b()
check("实验A有结论", "正交" in a["finding"])
check("实验A样本齐全", a["ai_samples"] == 40 and a["human_samples"] == 13)
check("实验B方向复现-句长CV", b["sentence_cv"]["direction_reproduced"] is True)
check("实验B方向复现-翻案腔", b["anti_thesis"]["direction_reproduced"] is True)
# P2 修复后模式补全，合成 AI 样本 4/4 全命中，δ=1.0。
# 文献区间 0.72~0.88 来自真实长文；合成短样本全命中属预期，只断言方向为大效应。
check("实验B delta 为大效应正方向", 0.47 < b["anti_thesis"]["cliffs_delta"] <= 1.0,
      str(b["anti_thesis"]["cliffs_delta"]))
check("文献参考值存在", b["literature_reference"]["human_cv"] == 0.54)

print("\n== 2. 多语词表解码 ==")
t = multilang.decode_table()
check("四语种齐全", set(t.keys()) == {"zh-CN", "zh-TW", "en", "ja"})
check("各语种解码非空", all(len(v) >= 8 for v in t.values()))
en = multilang.detect("In today's world, delve into this seamless landscape.", "en")
check("英文诊断命中", en["total_hits"] >= 3, str(en["total_hits"]))
zh = multilang.detect("值得注意的是，这个赋能方案形成了闭环。", "zh-CN")
check("中文诊断命中", zh["total_hits"] >= 2, str(zh["total_hits"]))

print("\n== 2b. 明文词表一致性 ==")
p = os.path.join(ROOT, "resources", "multilang_tells.json")
d = json.load(open(p, encoding="utf-8"))
check("词表版本3", d["meta"]["version"] == "3.0.0")
check("四语种明文可读", all(isinstance(d[k], list) and len(d[k]) >= 8
                        for k in ["zh-CN", "zh-TW", "en", "ja"]))
check("无哈希字段残留", all(not isinstance(v, dict) for k, v in d.items() if k != "meta"))
check("单一数据源", "值得注意的是" in d["zh-CN"] and "delve" in d["en"])

print("\n== 3. 资源库完整性 ==")
res = os.path.join(ROOT, "resources")
subs = json.load(open(os.path.join(res, "substitutions.json"), encoding="utf-8"))
red = json.load(open(os.path.join(ROOT, "resources", "redundancy_extended.json"), encoding="utf-8"))
prot = json.load(open(os.path.join(ROOT, "resources", "protected_patterns.json"), encoding="utf-8"))
check("替换库四类", all(k in subs for k in ("verb", "adjective", "connective", "noun")))
check("替换库103组", sum(len(subs[k]) for k in ["verb", "adjective", "connective", "noun"]) == 103)
check("冗余库11族", len([k for k in red if k != "meta"]) == 11)
check("冗余库85条", red["meta"]["total_patterns"] == 85)
check("保护库四文体", all(k in prot for k in ["academic", "official", "wechat", "creative"]))
check("JSON全部可解析", all(json.load(open(f, encoding="utf-8")) for f in glob.glob(os.path.join(ROOT, "resources", "*.json"))))

print("\n== 3b. P1 扩展库运行时接线 ==")
import scan as scan_mod
compiled = scan_mod.load_extended_patterns()
check("扩展库85条已编译", sum(len(o["regex"]) for o in compiled.values()) == 85,
      str(sum(len(o["regex"]) for o in compiled.values())))
prot_hits = scan_mod.check_protected("2025年3月发布，p<0.05，样本量120。", "academic")
check("学术保护模式命中", len(prot_hits) >= 1, str(prot_hits))
sub = scan_mod.suggest_substitution("进行")
check("替换库查询可用", isinstance(sub, list) and len(sub) > 0, str(sub))
scan_result = scan_mod.scan("赋能闭环值得注意")
d6 = [d for d in scan_result["dimensions"] if d["dimension"] == "D6_扩展模式库"]
check("D6维度出现在扫描结果", len(d6) == 1 and d6[0]["hits"] > 0)

print("\n== 4. 场景文件 ==")
scenes = ["academic", "official", "wechat", "creative", "from_scratch"]
for s in scenes:
    p = os.path.join(ROOT, "scenarios", s + ".md")
    ok = os.path.isfile(p) and os.path.getsize(p) > 1000
    check("场景 %s 存在且非空" % s, ok)

print("\n== 5. 语料副本 ==")
for name in ["hc3_zh_chatgpt.txt", "hc3_zh_human.txt", "ext_lieflat_research.md", "ext_lieflat_detect.md"]:
    p = os.path.join(HERE, name)
    check("语料 %s" % name, os.path.isfile(p) and os.path.getsize(p) > 50)

print("\n" + "=" * 44)
print("结果：%d passed, %d failed" % (passed, failed))
sys.exit(1 if failed else 0)
