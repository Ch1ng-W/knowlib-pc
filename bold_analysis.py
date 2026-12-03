# -*- coding: utf-8 -*-
"""bold_analysis.py —— 解析重点加粗（规则版，不花 token）。

用法：
    from bold_analysis import bolden
    bolden("熔断器靠熔体过热熔断…，故主要承担短路保护；过载保护一般由热继电器完成。")
    → "…，**故主要承担短路保护**；过载保护一般由热继电器完成。"

规则来源（对电工四级 300 条解析做过词频）：
  故 151 / 即 38 / 错误 28 / 正确 22 / 必须 14 / 不能 14 / 作用 12 / 用于 8 / 条件 7 / 因此 5
思路：优先加粗「结论句」（故/因此/所以/即/结论 后面到标点），其次「硬性要求」（必须/不能/只能/禁止），
      都没有就加粗第一小句；每题最多 2 处，公式/代码/已有 ** 一律跳过。
"""
import re

# 结论/因果标记（按长度优先匹配）
# 故：排掉「故障/事故/变故/故意」；即：排掉「即使/即便/即将/即可/立即」
_MARK = (r"(?:因此|所以|故而|(?<!事)(?<!变)(?<!缘)故(?!障|意)"
         r"|由此可见|可见|结论是|结论|(?<!立)即(?!使|便|将|可))")
# 硬性要求（含数值限值，考试常考）
_HARD = r"(?:必须|不能|只能|禁止|不得|务必|不小于|不大于|不低于|不超过)"
# 句子边界
_STOP = r"[，。；,;：:！!？?\n]"
# 单个「非边界」字符
_CH = r"[^，。；,;：:！!？?\n]"
_MARK_RE = re.compile(_MARK + _CH + r"{2,28}")
_HARD_RE = re.compile(_HARD + _CH + r"{2,24}")
# 截断后需要回退的悬挂字（避免「…等措施以降」这种断腿）
_HANG = set("才以而使并且的等或在对把为是了就也都还与及降了")

_MATH = re.compile(r"\$[^$]*\$")
_CODE = re.compile(r"`[^`]*`")
_HTML = re.compile(r"<[^>]+>")


def _stash(s, store):
    def rep(m):
        store.append(m.group(0))
        return "\x00%d\x00" % (len(store) - 1)
    return rep


def _protect(s):
    store = []
    s = _MATH.sub(_stash(s, store), s)
    s = _CODE.sub(_stash(s, store), s)
    s = _HTML.sub(_stash(s, store), s)
    return s, store


def _restore(s, store):
    def rep(m):
        i = int(m.group(1))
        return store[i] if 0 <= i < len(store) else ""
    return re.sub(r"\x00(\d+)\x00", rep, s)


def bolden(text, max_bold=2):
    """只给「特别重要」的解析片段加粗。

    跳过的情形（宁可不动）：
      - 已经含 **，或太短
      - 整段只有一句话（说明整句都是重点，不需要再抽出来）
      - 没有结论/硬性要求标记 —— 不再用「首句兜底」，避免满屏粗体
    """
    t = (text or "").strip()
    if not t or len(t) < 8 or "**" in t:
        return text
    # 整段只有一句（内部没有分句標点）→ 整体都是重点，保持原样
    _inner = t.rstrip("。．.！!？?）)")
    if not re.search(r"[，；,;：:]", _inner):
        return text
    s, store = _protect(t)
    spans = []  # (start, end)

    def overlaps(a, b):
        return any(not (b <= x or a >= y) for x, y in spans)

    def add(m, trim=True):
        a, b = m.start(), m.end()
        if trim:
            while b > a and s[b - 1] in _HANG:
                b -= 1
        if b - a < 4 or overlaps(a, b):
            return False
        spans.append((a, b))
        return True

    # ① 结论句：故/因此/所以/即 … 到标点
    for m in _MARK_RE.finditer(s):
        if add(m) and len(spans) >= max_bold:
            break

    # ② 硬性要求：必须/不能/只能 …（不重复叠到结论句上）
    if len(spans) < max_bold:
        for m in _HARD_RE.finditer(s):
            if add(m) and len(spans) >= max_bold:
                break

    # 没有明确的结论/硬性要求 → 不加粗（整句都可能重要，交给阅读者）
    if not spans:
        return text

    # 全段只有一处、且几乎占满整句 → 没必要加粗
    if len(spans) == 1:
        a, b = spans[0]
        if (b - a) >= 0.75 * len(s.replace("\x00", "")):
            return text

    out = s
    for a, b in sorted(spans, reverse=True):
        out = out[:a] + "**" + s[a:b] + "**" + out[b:]
    return _restore(out, store)
