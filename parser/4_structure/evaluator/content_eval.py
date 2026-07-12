"""
4_structure/evaluator/content_eval.py — 内容一致性评估
=======================================================

第一阶段自动评估（无标注）：
  1. 文本完整率 — CleanDocument 文本保留比例
  2. 元素保留率 — Text/Image/Table 数量保留比例
"""

import importlib
import logging
from typing import List

_models = importlib.import_module("parser.4_structure.models")
StructuredDocument = _models.StructuredDocument
CleanElement = _models.CleanElement
CleanTextElement = _models.CleanTextElement
CleanImageElement = _models.CleanImageElement
CleanTableElement = _models.CleanTableElement

logger = logging.getLogger(__name__)


class ContentEvalResult:
    """内容评估结果。"""
    def __init__(self):
        self.text_completeness: float = 0.0   # 文本完整率
        self.text_retention: float = 0.0       # Text 元素保留率
        self.image_retention: float = 0.0      # Image 元素保留率
        self.table_retention: float = 0.0      # Table 元素保留率
        self.input_char_count: int = 0
        self.output_char_count: int = 0
        self.input_text_count: int = 0
        self.output_text_count: int = 0
        self.input_image_count: int = 0
        self.output_image_count: int = 0
        self.input_table_count: int = 0
        self.output_table_count: int = 0

    def to_dict(self) -> dict:
        return {
            "text_completeness": round(self.text_completeness, 4),
            "text_retention": round(self.text_retention, 4),
            "image_retention": round(self.image_retention, 4),
            "table_retention": round(self.table_retention, 4),
            "input_char_count": self.input_char_count,
            "output_char_count": self.output_char_count,
            "input_text_count": self.input_text_count,
            "output_text_count": self.output_text_count,
            "input_image_count": self.input_image_count,
            "output_image_count": self.output_image_count,
            "input_table_count": self.input_table_count,
            "output_table_count": self.output_table_count,
        }


def evaluate_content(
    clean_elements: List[CleanElement],
    document: StructuredDocument,
    markdown_text: str,
) -> ContentEvalResult:
    """评估内容一致性。

    Args:
        clean_elements: CleanDocument 的元素列表（输入）。
        document: StructuredDocument（输出）。
        markdown_text: 生成的 Markdown 文本。

    Returns:
        ContentEvalResult 对象。
    """
    result = ContentEvalResult()

    # ── 文本完整率 ──────────────────────────────────────────
    # 输入：所有有效（非 removed）文本元素的 cleaned_text 总字符数
    input_chars = sum(
        len(e.cleaned_text) for e in clean_elements
        if isinstance(e, CleanTextElement) and not e.removed
    )
    # 输出：Markdown 文本字符数（除去非内容部分）
    output_chars = len(markdown_text)

    result.input_char_count = input_chars
    result.output_char_count = output_chars
    result.text_completeness = (
        min(output_chars / input_chars, 1.0) if input_chars > 0 else 0.0
    )

    # ── 元素保留率 ──────────────────────────────────────────
    input_texts = sum(1 for e in clean_elements if isinstance(e, CleanTextElement) and not e.removed)
    input_images = sum(1 for e in clean_elements if isinstance(e, CleanImageElement) and not e.removed)
    input_tables = sum(1 for e in clean_elements if isinstance(e, CleanTableElement) and not e.removed)

    output_texts = sum(1 for e in document.elements if isinstance(e, CleanTextElement) and not e.removed)
    output_images = sum(1 for e in document.elements if isinstance(e, CleanImageElement) and not e.removed)
    output_tables = sum(1 for e in document.elements if isinstance(e, CleanTableElement) and not e.removed)

    result.input_text_count = input_texts
    result.output_text_count = output_texts
    result.input_image_count = input_images
    result.output_image_count = output_images
    result.input_table_count = input_tables
    result.output_table_count = output_tables

    result.text_retention = min(output_texts / input_texts, 1.0) if input_texts > 0 else 0.0
    result.image_retention = min(output_images / input_images, 1.0) if input_images > 0 else 0.0
    result.table_retention = min(output_tables / input_tables, 1.0) if input_tables > 0 else 0.0

    logger.info(
        f"Content Eval: completeness={result.text_completeness:.2%}, "
        f"text={result.text_retention:.0%}, "
        f"image={result.image_retention:.0%}, "
        f"table={result.table_retention:.0%}"
    )

    return result
