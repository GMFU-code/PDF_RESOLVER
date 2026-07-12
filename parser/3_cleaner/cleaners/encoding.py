"""
cleaners/encoding.py — Encoding Cleaner
=========================================

职责：
  对 CleanTextElement 和 CleanTableElement 执行 Unicode 规范化。
  使用 normalizer.unicode.normalize_unicode()。
  不处理 ImageElement（Skip）。

接口：
    clean(document: CleanDocument) -> CleanDocument
"""

import logging

from ..models import CleanDocument, CleanTextElement, CleanTableElement
from ..normalizer.unicode import normalize_unicode

logger = logging.getLogger(__name__)


def clean(document: CleanDocument) -> CleanDocument:
    """执行 Unicode / 编码清洗。

    Args:
        document: 待清洗的 CleanDocument。

    Returns:
        清洗后的 CleanDocument。
    """
    logger.info("=" * 60)
    logger.info("EncodingCleaner")
    logger.info("=" * 60)

    if not document.elements:
        return document

    text_processed = 0
    cell_processed = 0

    for elem in document.elements:
        if elem.removed:
            continue

        if isinstance(elem, CleanTextElement):
            original = elem.cleaned_text
            normalized = normalize_unicode(original)
            if normalized != original:
                elem.cleaned_text = normalized
                if "unicode_nfkc" not in elem.cleaning_log:
                    elem.cleaning_log.append("unicode_nfkc")
                text_processed += 1

        elif isinstance(elem, CleanTableElement):
            # 清洗每个 cell
            changed = False
            new_cells = []
            for row in elem.cleaned_cells:
                new_row = []
                for cell in row:
                    n_cell = normalize_unicode(cell)
                    if n_cell != cell:
                        changed = True
                    new_row.append(n_cell)
                new_cells.append(new_row)

            if changed:
                elem.cleaned_cells = new_cells
                if "unicode_nfkc" not in elem.cleaning_log:
                    elem.cleaning_log.append("unicode_nfkc")
                cell_processed += 1

    logger.info(
        f"EncodingCleaner 完成: 文本 {text_processed} / "
        f"表格 {cell_processed}"
    )
    return document
