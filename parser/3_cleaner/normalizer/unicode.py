"""
normalizer/unicode.py — Unicode 规范化

统一接口：
    normalize_unicode(text: str) -> str

两级策略：
  第一层：NFKC 归一化（逐字符应用，兼容多字符映射）
  第二层：中文标点保护名单 — NFKC 后恢复原样

设计决策：
  括号不保护（全角→半角），因为机械文档中括号通常表示编号、参数，
  半角更适合检索。
"""

import unicodedata

# 中文标点保护名单 — 这些字符跳过 NFKC，保持原样
NFKC_SAFE_CHARS = {
    "。",  # 。
    "，",  # ，
    "、",  # 、
    "；",  # ；
    "：",  # ：
    "？",  # ？
    "！",  # ！
    "《",  # 《
    "》",  # 》
    "…",  # …
    "·",  # ·
}

# —— 是两个连续的 em dash U+2014
EM_DASH = "—"


def normalize_unicode(text: str) -> str:
    """对文本执行 Unicode 规范化（NFKC + 中文标点保护）。

    算法：
      逐字符处理。对每个字符：
      - 如果在保护名单中 → 保留原字符
      - 否则 → 应用 NFKC
      这确保了 NFKC 的全部效果（全角→半角、兼容分解等），
      同时保护中文标点不被转换。

    Args:
        text: 输入文本。

    Returns:
        Unicode 规范化后的文本。
    """
    if not text:
        return text

    result_chars = []
    i = 0
    n = len(text)

    while i < n:
        char = text[i]

        # 保护 ——（连续两个 EM DASH）
        if char == EM_DASH and i + 1 < n and text[i + 1] == EM_DASH:
            result_chars.append(EM_DASH)
            result_chars.append(EM_DASH)
            i += 2
            continue

        # 保护名单中的字符 → 保留原样
        if char in NFKC_SAFE_CHARS:
            result_chars.append(char)
            i += 1
            continue

        # 其他字符 → 应用 NFKC
        nfkc = unicodedata.normalize("NFKC", char)
        result_chars.append(nfkc)
        i += 1

    return "".join(result_chars)
