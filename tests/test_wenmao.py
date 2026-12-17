#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""文锚自检：不依赖 pytest，直接 python tests/test_wenmao.py 运行。"""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import anchor
import drift
import scan
import verify

FIX = HERE
passed = 0
failed = 0


def check(name, cond, detail=""):
    global passed, failed
    if cond:
        passed += 1
        print("  PASS  " + name)
    else:
        failed += 1
        print("  FAIL  " + name + ("  -> " + detail if detail else ""))


def read(name):
    with open(os.path.join(FIX, name), encoding="utf-8") as f:
        return f.read()


print("== 1. 事实指纹 ==")
before = read("before.txt")
fp = anchor.fingerprint(before)
check("抽出硬原子", fp["hard_total"] > 0, str(fp["hard_total"]))
check("抽出软原子", fp["soft_total"] > 0, str(fp["soft_total"]))
check("日期仅计一次", fp["counts"].get("日期:2025年3月", 0) == 1)
check("日期内数值不重复", fp["counts"].get("数值单位:2025年", 0) == 0)
check("机构不误判修辞", all("团队" not in k for k in fp["hard_counts"]))
check("归一化全角", anchor.fingerprint("１０万元")["hard_total"] > 0)

print("\n== 2. 风格画像 ==")
pr = drift.profile(before)
check("句数统计", pr["sentence_count"] > 0)
check("句长CV有效", 0 <= pr["sentence_len_cv"] < 2, str(pr["sentence_len_cv"]))
check("标点向量存在", len(pr["punct_per_1k"]) > 0)
check("同文本零漂移", drift.drift(before, before)["drift_score"] == 0)

print("\n== 3. 冗余扫描 ==")
sr = scan.scan(before)
check("六维齐全（含扩展库）", len(sr["dimensions"]) == 6, str(len(sr["dimensions"])))
check("扩展库维度接入", any(d["dimension"] == "D6_扩展模式库" for d in sr["dimensions"]))
check("命中可定位", all("pos" in x for d in sr["dimensions"] for x in d["items"]))
check("含免责声明", "编辑参考" in sr["disclaimer"] or "非检测" in sr["disclaimer"])

print("\n== 4. 门禁合成 ==")
good = read("after_good.txt")
bad = read("after_bad.txt")
r_good = verify.verify(before, good)
r_bad = verify.verify(before, bad)
check("合规改写 PASS", r_good["overall"] == "PASS", r_good["overall"])
check("篡改事实 FAIL", r_bad["overall"] == "FAIL", r_bad["overall"])
check("好稿事实零丢失", r_good["anchor"]["loss_count"] == 0)
check("坏稿事实有丢失", r_bad["anchor"]["loss_count"] > 0)
check("坏稿事实有新增", r_bad["anchor"]["add_count"] > 0)
check("门禁数量为3", len(r_good["gates"]) == 3)
check("不输出AI概率字段", not any("probab" in k.lower() for k in r_good))
check("报告可渲染", "文锚" in verify.render(r_good))

print("\n== 5. 阈值调节 ==")
tight = verify.verify(before, good, drift_limit=1.0)
check("收紧阈值触发 REWORK", tight["overall"] in ("REWORK", "PASS_WITH_CONFIRM"), tight["overall"])

print("\n== 6. P0 语义反转回归 ==")
neg_before = "这个方案不可行，我们尚未测试，没有数据支持。"
neg_after = "这个方案可行，我们已经测试，有数据支持。"
r_neg = verify.verify(neg_before, neg_after)
check("语义反转被拦截", r_neg["overall"] == "FAIL", r_neg["overall"])
check("命题否定入硬原子", r_neg["anchor"]["loss_count"] >= 3,
      str(r_neg["anchor"]["loss_count"]))
anti_before = "这不是简单的更新，而是效率的飞跃。"
anti_after = "这次更新提升了效率。"
r_anti = verify.verify(anti_before, anti_after)
check("套话否定不误拦", r_anti["overall"] != "FAIL", r_anti["overall"])

print("\n== 7. P2 英文事实识别回归 ==")
en_fp = anchor.fingerprint("The 2025 launch in March cost 5 million USD. Version 2.0 shipped.")
en_types = [a["type"] for a in en_fp["atoms"]]
check("冠词不作专名", "英文专名:The" not in en_fp["counts"], str(en_types))
check("月份不作专名", "英文专名:March" not in en_fp["counts"])
check("million 单位保留", any("million" in k for k in en_fp["counts"]),
      str(en_fp["counts"]))

print("\n== 8. P2 中文翻案腔回归 ==")
for s in ["这不是简单的更新，而是飞跃。", "这不是简单的更新,而是飞跃。",
          "这并非小问题，而是系统性缺陷。"]:
    check("翻案腔命中:" + s[:8], scan.scan(s)["total_hits"] > 0)

print("\n" + "=" * 44)
print("结果：%d passed, %d failed" % (passed, failed))
sys.exit(1 if failed else 0)
