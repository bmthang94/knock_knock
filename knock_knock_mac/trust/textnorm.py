"""OCR 文字归一化：比较前把空白、引号、省略号、标点去掉。

中间点（·•・‧）只在**两个字之间**时去掉（`本·比格` 与 `本・比格` 归一），
词首/词尾的中间点保留 —— 这样 `本·` 不会归一成 `本`，短别名不会被误命中。

只依赖标准库，任何 python 都能跑。
"""
from __future__ import annotations

import re
import unicodedata

# 归一化时要删掉的字符：空白另行处理，这里列引号 / 省略号 / 常见标点（不含中间点）
_DROP_CHARS = frozenset(
    '「」『』“”"\'‘’'      # 引号
    '…'                        # 省略号（...。 由标点规则覆盖）
    ',.!?，。！？、：:;；~'    # 常见标点
)

# 两个字之间的中间点
_MID_DOT_RE = re.compile(r'(?<=\S)[·•・‧](?=\S)')


def normalize(text: str) -> str:
    """NFKC → 去空白 → 去两字之间的中间点 → 去引号/省略号/标点 → 小写。"""
    if not text:
        return ''
    s = unicodedata.normalize('NFKC', text)
    s = ''.join(ch for ch in s if not ch.isspace())
    s = _MID_DOT_RE.sub('', s)
    return ''.join(ch for ch in s if ch not in _DROP_CHARS).lower()


def contains(haystack: str, needle: str) -> bool:
    """归一化后的包含判断；needle 归一化为空时恒 False（避免空串匹配一切）。"""
    n = normalize(needle)
    if not n:
        return False
    return n in normalize(haystack)


def equals(a: str, b: str) -> bool:
    """归一化后的整串相等。"""
    return normalize(a) == normalize(b)
