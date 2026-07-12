"""
normalizer/whitespace.py — 空白字符规范化

统一接口：
    normalize_whitespace(text: str) -> str

规则（8 条，与设计文档一致）：
  ① 连续空格 → 一个空格
  ② Tab → 一个空格
  ③ NBSP (U+00A0) → 空格
  ④ Zero Width Space (U+200B) → 删除
  ⑤ 行首尾空格 → 删除
  ⑥ 连续空行 ≥2 → 保留两个换行 (\n\n)
  ⑦ 保留单个 \n
  ⑧ 不修改中英文之间空格

不处理：
  - NFKC / Unicode 归一化（由 normalizer/unicode.py 负责）
  - 全角字符转换
"""

import re

NBSP = " "
ZERO_WIDTH = "​"


def normalize_whitespace(text: str) -> str:
    """对文本执行空白字符规范化。

    Args:
        text: 输入文本。

    Returns:
        空白规范化后的文本。
    """
    if not text:
        return text

    # ④ Zero Width Space → 删除
    text = text.replace(ZERO_WIDTH, "")

    # ③ NBSP → 空格
    text = text.replace(NBSP, " ")

    # ② Tab → 一个空格
    text = text.replace("\t", " ")

    # ① 连续空格 → 一个空格
    text = re.sub(r"  +", " ", text)

    # ⑤ 行首尾空格 → 删除（每行单独处理）
    lines = text.split("\n")
    lines = [line.strip() for line in lines]
    text = "\n".join(lines)

    # ⑥ 连续空行 ≥2 → 保留两个换行
    text = re.sub(r"\n{3,}", "\n\n", text)

    # ⑦ 保留单个 \n（不做额外修改）

    return text
