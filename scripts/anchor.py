#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""事实指纹锁 (Fact Fingerprint Lock)

把一段文字里的"实"抽成不可变原子集合，改写后用同一算法再抽一次做双向比对：
  - 原文有、改后没有  -> 事实丢失 (LOSS)
  - 原文没有、改后有  -> 事实新增 (ADD，人工确认是补写还是幻觉)

设计要点：
  1. 只认"形"，不判"真"。本工具不判断事实是否属实，只判断改写有没有动它。
  2. 六类原子：数值、日期、专名、单位、否定、比较/模态。
  3. 输出 JSON，便于程序化核验，也便于人工逐条回标。

纯标准库，无外部依赖。
"""

import json
import re
import sys
import unicodedata

# ---------------- 原子抽取规则 ----------------

# 数值：阿拉伯数字（含千分位、小数、百分号、范围）
RE_NUMBER = re.compile(
    r"(?<![A-Za-z])\d{1,3}(?:,\d{3})+(?:\.\d+)?%?"
    r"|(?<![A-Za-z])\d+(?:\.\d+)?%"
    r"|(?<![A-Za-z0-9])\d+(?:\.\d+)?(?![A-Za-z0-9])"
)

# 日期：年月日 / 年月日时分 / 纯年月 / 季度 / 财年
RE_DATE = re.compile(
    r"\d{4}\s*年\s*\d{1,2}\s*月(?:\s*\d{1,2}\s*日)?"
    r"|\d{4}\s*[-/.]\s*\d{1,2}\s*[-/.]\s*\d{1,2}"
    r"|\d{4}\s*年(?:第)?\s*[一二三四1-4]\s*季度"
    r"|\d{4}\s*财年"
)

# 单位：紧跟在数值后的度量单位，也单独抽取用于发现"数字+单位"配对
UNIT_WORDS = (
    "元|万元|亿元|美元|欧元|港元|人|人次|个|件|条|次|天|小时|分钟|秒|"
    "公里|米|厘米|毫米|平方米|平方公里|吨|千克|公斤|克|字节|KB|MB|GB|TB|"
    "倍|百分点|%|％|岁|年|月|日|周|章|节|页|版|"
    # P2 修复：英文数量单位，避免 "5 million" 只抽到 5 而丢失量级
    "million|billion|trillion|thousand|hundred|"
    "USD|EUR|GBP|JPY|CNY|RMB"
)
RE_UNIT = re.compile(r"(\d+(?:\.\d+)?%?)\s*(" + UNIT_WORDS + r")", re.IGNORECASE)

# 专名候选：引号内的称谓、英文大写词、机构后缀、书名号
RE_QUOTED = re.compile(r"[\"\u201c\u201d\u300c\u300d\u300e\u300f]([^\"\u201c\u201d\u300c\u300d\u300e\u300f]{1,24})[\"\u201c\u201d\u300c\u300d\u300e\u300f]")
RE_BOOK = re.compile(r"\u300a([^\u300a\u300b]{1,40})\u300b")
RE_ENGCAP = re.compile(r"\b[A-Z][A-Za-z0-9+#.\-]{1,30}\b")

# P2 修复：英文专名黑名单。冠词、代词、月份、常见普通词首字母大写时
# 不是专名，不能进硬原子，否则改写一个 The→A 就误报事实丢失。
ENG_STOPWORDS = {
    "the", "a", "an", "this", "that", "these", "those", "it", "its",
    "in", "on", "at", "of", "to", "for", "from", "by", "with", "and", "or",
    "is", "are", "was", "were", "be", "been", "we", "you", "they", "he", "she",
    "as", "if", "but", "not", "can", "will", "may", "has", "have", "had",
    "january", "february", "march", "april", "may", "june", "july",
    "august", "september", "october", "november", "december",
    "version", "team", "company", "product", "service", "users", "user",
    "new", "old", "first", "last", "next", "one", "two", "three",
    "usd", "eur", "gbp", "jpy", "cny", "rmb",
}
# 只认有明确组织形态的后缀；"团队/部门/学校"等泛词不作专名，避免把
# "彰显着团队"之类修辞误判成机构。
RE_ORG = re.compile(
    r"[\u4e00-\u9fa5A-Za-z0-9]{2,12}(?:有限公司|股份有限公司|有限责任公司|"
    r"集团|大学|学院|研究院|研究所|基金会|协会|委员会)"
)

# 软原子：它们常出现在套话里，删除是允许的改写，不能当作事实丢失。
# 硬原子：数值、日期、专名等，丢失即视为破坏事实。
SOFT_KINDS = {"否定", "模态", "因果", "套话否定"}

# P0 修复：否定词按句法角色二次分类。
# 命题否定（"不可行""尚未测试""没有数据"）承载真假断言，翻转即改变事实，
# 必须作硬原子；套话否定（"这不是…而是…"）只抬高语气，作软原子。
# 判据：否定词后紧跟谓词断言词表，即视为命题否定。
PREDICATE_WORDS = (
    "可行|可行|可能|允许|支持|有效|成立|存在|有|是|能|会|可|应该|应当|需要|"
    "必须|完成|通过|成功|失败|达到|符合|满足|超过|低于|测试|验证|确认|"
    "发现|看到|拿到|得到|使用|采用|启用|开放|关闭|启动|停止|继续|"
    "确定|清楚|知道|了解|掌握|负责|承担|参与|接受|批准|同意"
)
RE_PREDICATE = re.compile("^(?:是|有|能|会|可|没|不)?" + PREDICATE_WORDS)

# 假对比模板：这些结构里的否定是修辞，不是命题
ANTITHESIS_RE = re.compile(r"这?不是.{1,20}?而是|并非.{1,20}?而是|不是.{1,20}?是")


def classify_negation(text, pos, word):
    """返回 '命题否定'(硬) 或 '套话否定'(软)。"""
    # 假对比判定：否定词本身必须是模板起点，不能用宽窗口搜索
    # （旧实现用 pos-6..pos+30 窗口，会把相邻句的否定误判为套话）
    tail = text[pos:pos + 26]
    if ANTITHESIS_RE.match(tail):
        return "套话否定"
    after = text[pos + len(word):pos + len(word) + 8]
    if RE_PREDICATE.match(after):
        return "命题否定"
    # "没有/没能/没被" 整体表否定存在或动作，统一命题否定
    if word in ("没", "无", "未", "不") and after and after[0] in "有能会是被在":
        return "命题否定"
    return "套话否定"

# 否定原子：改变命题极性的词
NEG_WORDS = ("不", "未", "没", "无", "非", "否", "拒", "禁止", "尚未", "并未", "并非", "不能", "无法")
RE_NEG = re.compile("|".join(re.escape(w) for w in NEG_WORDS))

# 比较 / 模态：改变范围、强度、时态的词
MODAL_WORDS = (
    "超过|低于|高于|至少|最多|不超过|不低于|约|大约|近|左右|仅|只|都|均|全部|"
    "部分|正在|已经|尚未|计划|预计|拟|将|曾|可能|或许|一定|必然|"
    "显著|大幅|略微|轻微|同比|环比|较|相比"
)
RE_MODAL = re.compile(MODAL_WORDS)

# 因果 / 归因：改变论断来源与关系
RE_CAUSE = re.compile(r"因为|由于|因此|所以|导致|使得|造成|归因于|得益于|取决于|源于|引发")


def _norm(s):
    """归一化：全角转半角、去空白、统一百分号，避免排版差异误报为事实变动。"""
    out = []
    for ch in s:
        code = unicodedata.normalize("NFKC", ch)
        out.append(code)
    t = "".join(out)
    t = t.replace("％", "%")
    t = re.sub(r"\s+", "", t)
    return t


def _atoms(text):
    """返回原子列表 [(类型, 归一化值, 原文片段)]，顺序保留。"""
    atoms = []
    seen_spans = set()

    def add(kind, raw, value):
        key = (kind, value)
        atoms.append((kind, value, raw))

    date_spans = []
    for m in RE_DATE.finditer(text):
        add("日期", m.group(), _norm(m.group()))
        date_spans.append(m.span())
        seen_spans.add(m.span())

    unit_spans = []
    for m in RE_UNIT.finditer(text):
        # 落在日期区间内的数值单位（如 2025年3月 里的 "2025年"、"3月"）
        # 已由"日期"原子表达，不再重复计数，避免放大指纹。
        if any(s <= m.start() and m.end() <= e for s, e in date_spans):
            continue
        add("数值单位", m.group(), _norm(m.group()))
        unit_spans.append(m.span())

    for m in RE_NUMBER.finditer(text):
        if any(s <= m.start() and m.end() <= e for s, e in date_spans + unit_spans):
            continue
        if any(m.start() == s for s, e in seen_spans):
            continue
        add("数值", m.group(), _norm(m.group()))

    for m in RE_BOOK.finditer(text):
        add("书名", m.group(), _norm(m.group()))

    for m in RE_QUOTED.finditer(text):
        v = _norm(m.group(1))
        if len(v) >= 2:
            add("引号专名", m.group(), v)

    for m in RE_ORG.finditer(text):
        add("机构", m.group(), _norm(m.group()))

    for m in RE_ENGCAP.finditer(text):
        # P2：过滤冠词/月份/普通词；已被"数值单位"吸收的单位词也不重复计
        word = m.group()
        if word.lower() in ENG_STOPWORDS:
            continue
        if any(s <= m.start() and m.end() <= e for s, e in unit_spans):
            continue
        add("英文专名", word, _norm(word))

    for m in RE_NEG.finditer(text):
        kind = classify_negation(text, m.start(), m.group())
        add(kind, m.group(), _norm(m.group()))

    for m in RE_MODAL.finditer(text):
        add("模态", m.group(), _norm(m.group()))

    for m in RE_CAUSE.finditer(text):
        add("因果", m.group(), _norm(m.group()))

    return atoms


def fingerprint(text):
    """生成事实指纹：原子多重集计数，区分硬事实与软修辞。"""
    atoms = _atoms(text)
    counts = {}
    hard = {}
    soft = {}
    for kind, value, raw in atoms:
        k = kind + ":" + value
        counts[k] = counts.get(k, 0) + 1
        bucket = soft if kind in SOFT_KINDS else hard
        bucket[k] = bucket.get(k, 0) + 1
    return {
        "char_count": len(text),
        "atom_total": len(atoms),
        "hard_total": sum(hard.values()),
        "soft_total": sum(soft.values()),
        "atoms": [{"type": k, "value": v, "raw": r} for k, v, r in atoms],
        "counts": counts,
        "hard_counts": hard,
        "soft_counts": soft,
    }


def _diff(cb, ca):
    loss, add, keep = [], [], []
    for k, n in cb.items():
        m = ca.get(k, 0)
        if n > m:
            loss.append({"atom": k, "before": n, "after": m, "delta": n - m})
        elif n == m:
            keep.append({"atom": k, "count": n})
    for k, m in ca.items():
        if k not in cb:
            add.append({"atom": k, "before": 0, "after": m, "delta": m})
    loss.sort(key=lambda x: -x["delta"])
    add.sort(key=lambda x: -x["delta"])
    return loss, add, keep


def compare(before, after):
    """双向比对。硬事实参与门禁，软修辞仅作提示。"""
    fb = fingerprint(before)
    fa = fingerprint(after)

    h_loss, h_add, h_keep = _diff(fb["hard_counts"], fa["hard_counts"])
    s_loss, s_add, _ = _diff(fb["soft_counts"], fa["soft_counts"])

    loss, add, keep = _diff(fb["counts"], fa["counts"])

    total_before = fb["hard_total"] or 1
    total_after = fa["hard_total"] or 1
    hard_loss_n = sum(x["delta"] for x in h_loss)
    hard_add_n = sum(x["delta"] for x in h_add)
    return {
        "before_atoms": fb["atom_total"],
        "after_atoms": fa["atom_total"],
        "before_hard_atoms": fb["hard_total"],
        "after_hard_atoms": fa["hard_total"],
        "before_soft_atoms": fb["soft_total"],
        "after_soft_atoms": fa["soft_total"],
        # 门禁用：只看硬事实
        "loss_count": hard_loss_n,
        "add_count": hard_add_n,
        "keep_count": sum(x["count"] for x in h_keep),
        "loss_rate": round(hard_loss_n / total_before * 100, 2),
        "add_rate": round(hard_add_n / total_after * 100, 2),
        "hard_loss": h_loss,
        "hard_add": h_add,
        "soft_loss": s_loss,
        "soft_add": s_add,
        # 全量明细（含软修辞），供人回标
        "loss": loss,
        "add": add,
        "keep": keep,
    }


def main(argv=None):
    argv = argv or sys.argv[1:]
    if not argv or argv[0] in ("-h", "--help"):
        print("用法：")
        print("  python anchor.py <文件>                    输出事实指纹")
        print("  python anchor.py <原文> <改稿> --compare   双向比对（推荐）")
        print("  python anchor.py --text '文字'             直接对字符串抽指纹")
        return 0

    if argv[0] == "--text":
        text = argv[1] if len(argv) > 1 else sys.stdin.read()
        print(json.dumps(fingerprint(text), ensure_ascii=False, indent=2))
        return 0

    if len(argv) >= 3 and argv[-1] == "--compare":
        b = open(argv[0], encoding="utf-8").read()
        a = open(argv[1], encoding="utf-8").read()
        print(json.dumps(compare(b, a), ensure_ascii=False, indent=2))
        return 0

    text = open(argv[0], encoding="utf-8").read()
    print(json.dumps(fingerprint(text), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
