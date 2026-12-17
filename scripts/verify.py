#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""总控门禁 (Verification Gate)

把三路引擎的结果合成为一次可判定、可追溯的验收：
  anchor.py  -> 事实指纹（硬门禁：丢失必须为 0）
  drift.py   -> 风格漂移（软门禁：漂移分必须低于阈值）
  scan.py    -> 冗余画像（只报告，不作为通过条件）

关键设计：
  - 不设"AI 概率"总分。三个维度独立呈现，避免用一个不可比的数字掩盖问题。
  - 硬门禁失败即 FAIL，不给"基本通过"。事实是底线，不是打分项。
  - 每门禁给出具体证据（丢失了哪个原子、哪维风格漂移多少）。

用法：
  python verify.py <原文> <改稿>
  python verify.py <原文> <改稿> --drift-limit 30 --json
"""

import json
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import anchor
import drift
import scan
import multilang


def verify(before, after, drift_limit=30.0, lang=None):
    a = anchor.compare(before, after)
    d = drift.drift(before, after)
    s = scan.scan(after)
    # P2：多语诊断进入验收链路，作为独立画像字段（非硬门禁）
    ml = multilang.detect(after, lang) if lang else None

    gates = []

    # 硬门禁 1：事实原子零丢失
    loss_ok = a["loss_count"] == 0
    gates.append({
        "gate": "G1_事实零丢失",
        "type": "hard",
        "pass": loss_ok,
        "value": a["loss_count"],
        "limit": 0,
        "evidence": [x["atom"] for x in a["hard_loss"][:12]],
        "message": "通过：原文硬事实原子全部保留。" if loss_ok else
                   "失败：%d 个硬事实原子丢失，必须补回或说明。" % a["loss_count"],
    })

    # 硬门禁 2：事实新增需人工确认（不算自动失败，但强制标记）
    add_ok = a["add_count"] == 0
    gates.append({
        "gate": "G2_事实零新增",
        "type": "hard_confirm",
        "pass": add_ok,
        "value": a["add_count"],
        "limit": 0,
        "evidence": [x["atom"] for x in a["hard_add"][:12]],
        "message": "通过：未出现原文没有的硬事实原子。" if add_ok else
                   "需确认：新增 %d 个硬事实原子，逐条判断是合理补写还是幻觉。" % a["add_count"],
    })

    # 软门禁 3：风格漂移
    drift_ok = d["drift_score"] <= drift_limit
    gates.append({
        "gate": "G3_风格漂移",
        "type": "soft",
        "pass": drift_ok,
        "value": d["drift_score"],
        "limit": drift_limit,
        "evidence": [
            "%s %.2f→%.2f" % (m["metric"], m["before"], m["after"])
            for m in sorted(d["metrics"], key=lambda x: -x["relative_diff"])[:5]
        ],
        "message": "通过：漂移分 %.2f ≤ %.1f（%s）。" % (d["drift_score"], drift_limit, d["level"])
                   if drift_ok else
                   "失败：漂移分 %.2f > %.1f（%s），建议回退。" % (d["drift_score"], drift_limit, d["level"]),
    })

    hard_fail = any(g["type"] == "hard" and not g["pass"] for g in gates)
    soft_fail = any(g["type"] == "soft" and not g["pass"] for g in gates)
    confirm_needed = any(g["type"] == "hard_confirm" and not g["pass"] for g in gates)

    if hard_fail:
        overall = "FAIL"
        conclusion = "硬门禁未过，禁止交付。先把丢失的事实补回。"
    elif soft_fail:
        overall = "REWORK"
        conclusion = "事实完整但风格漂移超标，回退部分改写后复验。"
    elif confirm_needed:
        overall = "PASS_WITH_CONFIRM"
        conclusion = "事实与风格达标，但新增事实需人工逐条确认后交付。"
    else:
        overall = "PASS"
        conclusion = "全部门禁通过，可交付。"

    return {
        "overall": overall,
        "conclusion": conclusion,
        "gates": gates,
        "anchor": {
            "before_atoms": a["before_atoms"],
            "after_atoms": a["after_atoms"],
            "loss_count": a["loss_count"],
            "add_count": a["add_count"],
            "keep_count": a["keep_count"],
            "loss_rate": a["loss_rate"],
            "add_rate": a["add_rate"],
        },
        "drift": {
            "drift_score": d["drift_score"],
            "level": d["level"],
            "advice": d["advice"],
        },
        "redundancy": {
            "profile_band": s["profile_band"],
            "total_hits": s["total_hits"],
            "total_per_1k": s["total_per_1k"],
            "dimensions": [
                {"dimension": x["dimension"], "hits": x["hits"], "per_1k": x["per_1k"]}
                for x in s["dimensions"]
            ],
        },
        "multilang": ml,
        "disclaimer": "冗余画像属于编辑参考；本工具不对任何检测平台的判定结果作保证。",
    }


def render(r):
    lines = []
    lines.append("=" * 60)
    lines.append("文锚 · 改写验收报告")
    lines.append("=" * 60)
    lines.append("总判定：%s" % r["overall"])
    lines.append(r["conclusion"])
    lines.append("")
    lines.append("— 门禁 —")
    for g in r["gates"]:
        flag = "PASS" if g["pass"] else ("CONFIRM" if g["type"] == "hard_confirm" else "FAIL")
        lines.append("  [%s] %s  实测=%s 阈值=%s" % (flag, g["gate"], g["value"], g["limit"]))
        lines.append("         %s" % g["message"])
        if g["evidence"]:
            lines.append("         证据: %s" % " | ".join(str(e) for e in g["evidence"][:5]))
    lines.append("")
    lines.append("— 事实指纹 —")
    a = r["anchor"]
    lines.append("  原文原子 %d / 改后原子 %d / 保留 %d" % (
        a["before_atoms"], a["after_atoms"], a["keep_count"]))
    lines.append("  丢失 %d (%.2f%%) / 新增 %d (%.2f%%)" % (
        a["loss_count"], a["loss_rate"], a["add_count"], a["add_rate"]))
    lines.append("")
    lines.append("— 风格漂移 —")
    d = r["drift"]
    lines.append("  漂移分 %.2f（%s）" % (d["drift_score"], d["level"]))
    lines.append("  " + d["advice"])
    lines.append("")
    lines.append("— 冗余画像（仅报告，不作门禁）—")
    s = r["redundancy"]
    lines.append("  %s | 命中 %d 处 | %.2f/千字" % (
        s["profile_band"], s["total_hits"], s["total_per_1k"]))
    for dim in s["dimensions"]:
        lines.append("    %-16s %3d (%.2f/千字)" % (
            dim["dimension"], dim["hits"], dim["per_1k"]))
    ml = r.get("multilang")
    if ml:
        lines.append("")
        lines.append("— 多语诊断（%s，仅报告，不作门禁）—" % ml["lang"])
        lines.append("  词表 %d 条 | 命中 %d | %.2f/千字" % (
            ml["word_count"], ml["total_hits"], ml["per_1k"]))
        for h in ml["hits"][:8]:
            lines.append("    %-22s ×%d" % (h["tell"], h["count"]))
    lines.append("")
    lines.append("提示：" + r["disclaimer"])
    return "\n".join(lines)


def main(argv=None):
    argv = argv or sys.argv[1:]
    if len(argv) < 2 or argv[0] in ("-h", "--help"):
        print("用法：python verify.py <原文> <改稿> [--drift-limit 30] [--lang zh-CN|zh-TW|en|ja] [--json]")
        return 0
    limit = 30.0
    if "--drift-limit" in argv:
        i = argv.index("--drift-limit")
        limit = float(argv[i + 1])
    lang = None
    if "--lang" in argv:
        i = argv.index("--lang")
        lang = argv[i + 1]
    b = open(argv[0], encoding="utf-8").read()
    a = open(argv[1], encoding="utf-8").read()
    r = verify(b, a, limit, lang)
    if "--json" in argv:
        print(json.dumps(r, ensure_ascii=False, indent=2))
    else:
        print(render(r))
    return 0 if r["overall"] in ("PASS", "PASS_WITH_CONFIRM") else 1


if __name__ == "__main__":
    sys.exit(main())
