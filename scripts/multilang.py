#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""多语诊断：从明文词表读取 AI 腔线索，提供四语检测。

v1.1.1 起词表为明文单一数据源（resources/multilang_tells.json），
新增词只需编辑 scripts/_gen_multilang.py 的 WORDS 并重跑生成脚本，
不再需要 SHA256 校验与分段拼接，降低维护负担。

支持：zh-CN / zh-TW / en / ja
用途：仅作诊断线索，不做硬性门禁。纯标准库。
"""

import json
import os
import sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
TELL_FILE = os.path.join(ROOT, "resources", "multilang_tells.json")


def decode_table():
    """读取明文词表，返回 {lang: [词表]}。函数名保留兼容旧调用。"""
    with open(TELL_FILE, encoding="utf-8") as f:
        data = json.load(f)
    return {k: v for k, v in data.items() if k != "meta"}


def detect(text, lang="zh-CN"):
    """返回指定语言的 AI 腔命中清单。"""
    table = decode_table()
    words = table.get(lang, table.get("zh-CN", []))
    hits = []
    low = text.lower()
    for w in words:
        n = low.count(w.lower())
        if n:
            hits.append({"tell": w, "count": n})
    hits.sort(key=lambda x: -x["count"])
    return {
        "lang": lang,
        "word_count": len(words),
        "hits": hits,
        "total_hits": sum(x["count"] for x in hits),
        "per_1k": round(sum(x["count"] for x in hits) / max(len(text), 1) * 1000, 2),
        "note": "多语词表仅作诊断线索，命中不等于必须删除；不同语种不可交叉套用。",
    }


def main(argv=None):
    argv = argv or sys.argv[1:]
    if not argv or argv[0] in ("-h", "--help"):
        print("用法：")
        print("  python multilang.py <文件> [--lang zh-CN|zh-TW|en|ja] [--json]")
        print("  python multilang.py --table                 校验词表解码")
        return 0
    if argv[0] == "--table":
        t = decode_table()
        for lang, words in t.items():
            print("%-6s %2d tells" % (lang, len(words)))
        return 0
    lang = "zh-CN"
    if "--lang" in argv:
        lang = argv[argv.index("--lang") + 1]
    text = open(argv[0], encoding="utf-8").read()
    r = detect(text, lang)
    if "--json" in argv:
        print(json.dumps(r, ensure_ascii=False, indent=2))
    else:
        print("语种 %s | 词表 %d | 命中 %d | 密度 %.2f/千字" % (
            r["lang"], r["word_count"], r["total_hits"], r["per_1k"]))
        for h in r["hits"][:15]:
            print("  %-22s ×%d" % (h["tell"], h["count"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
