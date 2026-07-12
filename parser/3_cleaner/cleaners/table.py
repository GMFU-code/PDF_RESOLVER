"""
cleaners/table.py — Table Cleaner
===================================

职责：
  对 CleanTableElement 的单元格执行规范化：
    - 调用 normalizer.whitespace.normalize_whitespace() 去空白
    - 空单元格统一为 ""（Python 空字符串）
    - 统一换行

注意：
  Unicode 归一化（NFKC）由 EncodingCleaner 在 TableCleaner 之前完成，
  所以 TableCleaner 不再重复执行。

接口：
    clean(document: CleanDocument) -> CleanDocument
"""

import logging

from ..models import CleanDocument, CleanTableElement
from ..normalizer.whitespace import normalize_whitespace

logger = logging.getLogger(__name__)


def clean(document: CleanDocument) -> CleanDocument:
    """执行表格单元格清洗。

    Args:
        document: 待清洗的 CleanDocument。

    Returns:
        清洗后的 CleanDocument。
    """
    logger.info("=" * 60)
    logger.info("TableCleaner")
    logger.info("=" * 60)

    if not document.elements:
        return document

    processed = 0
    for elem in document.elements:
        if not isinstance(elem, CleanTableElement):
            continue
        if elem.removed:
            continue

        new_cells = []
        changed = False

        for row in elem.cleaned_cells:
            new_row = []
            for cell in row:
                # 空单元格 → ""
                if cell is None:
                    new_row.append("")
                    changed = True
                    continue

                # 应用 whitespace 归一化
                cleaned = normalize_whitespace(cell)
                # 空字符串统一
                if not cleaned or cleaned.strip() == "":
                    cleaned = ""

                if cleaned != cell:
                    changed = True
                new_row.append(cleaned)
            new_cells.append(new_row)

        if changed:
            elem.cleaned_cells = new_cells
            if "clean_cells" not in elem.cleaning_log:
                elem.cleaning_log.append("clean_cells")
            processed += 1

    logger.info(f"TableCleaner 完成: 处理 {processed} 表格")
    return document
