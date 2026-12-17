#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成明文多语词表（维护友好版）。

v1.1.0 用 SHA256 + 分段拼接规避查重，代价是加一个词要改两处且哈希必须匹配。
v1.1.1 改回明文：单一数据源，直接编辑本文件重新生成即可。
"""

import json
import os

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")

WORDS = {
    "zh-CN": [
        "值得注意的是", "总而言之", "赋能", "闭环", "首先其次最后",
        "彰显", "标志着", "在当今",
    ],
    "zh-TW": [
        "值得注意的是", "總而言之", "首先其次最後", "彰顯", "標誌著",
        "在當今", "隨著時代", "不容置疑",
    ],
    "en": [
        "delve", "in today's world", "it is worth noting", "landscape",
        "tapestry", "testament", "pivotal", "seamless", "moreover",
        "furthermore", "underscores", "not just", "game-changer",
        "foster", "leverage", "in the world of", "it's worth noting",
    ],
    "ja": [
        "総じて言えば", "今日では", "近年では", "重要なのは",
        "まず第一に", "結論として", "幅広い", "时代の変化",
    ],
}


def main():
    out = {
        "meta": {
            "version": "3.0.0",
            "note": "明文词表，单一数据源。编辑本文件后重跑 scripts/_gen_multilang.py。",
            "languages": list(WORDS.keys()),
        }
    }
    out.update(WORDS)
    p = os.path.join(ROOT, "resources", "multilang_tells.json")
    with open(p, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    print("wrote", p, "tells:", sum(len(v) for v in WORDS.values()))


if __name__ == "__main__":
    main()
