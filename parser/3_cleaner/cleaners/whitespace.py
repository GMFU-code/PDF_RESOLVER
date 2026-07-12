"""
cleaners/whitespace.py — Whitespace Cleaner
=============================================

职责：
  对 CleanTextElement 执行空白字符规范化。
  使用 normalizer.whitespace.normalize_whitespace()。
  不处理 ImageElement / TableElement（Table 由 TableCleaner 处理）。

接口：
    clean(document: CleanDocument) -> CleanDocument
"""

import logging

from ..models import CleanDocument, CleanTextElement
from ..normalizer.whitespace import normalize_whitespace

logger = logging.getLogger(__name__)


def clean(document: CleanDocument) -> CleanDocument:
    """执行空白字符清洗。

    Args:
        document: 待清洗的 CleanDocument。

    Returns:
        清洗后的 CleanDocument。
    """
    logger.info("=" * 60)
    logger.info("WhitespaceCleaner")
    logger.info("=" * 60)

    if not document.elements:
        return document

    processed = 0
    for elem in document.elements:
        if not isinstance(elem, CleanTextElement):
            continue
        if elem.removed:
            continue

        original = elem.cleaned_text
        normalized = normalize_whitespace(original)

        if normalized != original:
            elem.cleaned_text = normalized
            if "normalize_space" not in elem.cleaning_log:
                elem.cleaning_log.append("normalize_space")
            processed += 1

    logger.info(f"WhitespaceCleaner 完成: 处理 {processed} 元素")
    return document
