"""
2_parser/table_parser.py — 表格解析器
========================================

使用 PyMuPDF 的 page.find_tables() 检测 PDF 中的表格。

职责:
  1. 遍历所有页面，调用 page.find_tables()
  2. 返回表格位置的 bbox 和行列数
  3. 不生成 Markdown / CSV（留待后续阶段）

原则:
  - 只做定位：bbox, rows, cols
  - 不做：内容提取、Markdown、CSV
  - 基于 PyMuPDF 内置表格检测（>= 1.23.0）
"""

import logging
from typing import List, Tuple

import fitz  # PyMuPDF

from .models import ElementType, TableElement
from .utils import make_table_id, make_block_id

logger = logging.getLogger(__name__)


def detect_tables(doc: fitz.Document) -> List[TableElement]:
    """检测 PDF 中所有页面上的表格。

    使用 PyMuPDF 内置的 `page.find_tables()`。

    Args:
        doc: PyMuPDF Document 对象。

    Returns:
        TableElement 列表。
    """
    tables: List[TableElement] = []
    tbl_seq = 0

    for page_no in range(doc.page_count):
        page = doc.load_page(page_no)
        try:
            page_tables = page.find_tables()
        except Exception as e:
            logger.warning(f"  页 {page_no + 1} 表格检测失败: {e}")
            continue

        for table in page_tables.tables:
            raw_bbox = table.bbox
            # PyMuPDF 返回 Rect 对象或 tuple，统一转为 tuple
            if hasattr(raw_bbox, "x0"):
                bbox = (raw_bbox.x0, raw_bbox.y0, raw_bbox.x1, raw_bbox.y1)
            else:
                bbox = tuple(raw_bbox)

            cells = table.extract()  # 保存原始单元格内容
            rows = len(cells)
            cols = max(len(row) for row in cells) if cells else 0

            table_id = make_table_id(page_no + 1, tbl_seq)
            block_id = make_block_id(page_no + 1, 9999 + tbl_seq)  # 临时 block_id

            elem = TableElement(
                element_id=block_id,
                block_id=block_id,
                page_no=page_no + 1,
                element_type=ElementType.TABLE,
                bbox=bbox,
                table_id=table_id,
                rows=rows,
                cols=cols,
                cells=cells,
            )
            tables.append(elem)
            tbl_seq += 1

            logger.debug(f"  {table_id}: 页 {page_no + 1}, {rows}行×{cols}列")

    logger.info(f"表格检测完成: 共 {len(tables)} 个表格")
    return tables
