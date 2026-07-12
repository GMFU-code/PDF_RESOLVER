"""
2_parser/page_parser.py — 页面解析器
======================================

将 PDF 的每一页解析为 PageInfo，并返回原始 PyMuPDF block 列表。

职责:
  1. 遍历 PDF 所有页面
  2. 提取页面尺寸、BBox 等基本信息
  3. 获取 page.get_text("dict") 原始 block 数据
  4. 构建 PageInfo 对象（不含完整 BlockInfo，只存 block_ids）

输出:
  - PageInfo (含 block_ids 索引)
  - 每页的原始 block dict 列表 → 传给 block_parser
"""

import logging
from dataclasses import dataclass, field
from typing import List, Tuple

import fitz  # PyMuPDF

from .models import PageInfo, ReadingDirection

logger = logging.getLogger(__name__)


def parse_pages(doc: fitz.Document) -> Tuple[List[PageInfo], List[List[dict]]]:
    """解析 PDF 所有页面。

    Args:
        doc: 已打开的 PyMuPDF Document 对象。

    Returns:
        (pages, raw_blocks_per_page)
        - pages: List[PageInfo]
        - raw_blocks_per_page: 每页的原始 block dict 列表
    """
    pages: List[PageInfo] = []
    raw_blocks_per_page: List[List[dict]] = []

    for page_no in range(doc.page_count):
        page = doc.load_page(page_no)
        page_info, raw_blocks = _parse_single_page(page, page_no + 1)
        pages.append(page_info)
        raw_blocks_per_page.append(raw_blocks)

    logger.info(f"页面解析完成: {len(pages)} 页")
    return pages, raw_blocks_per_page


def _parse_single_page(page: fitz.Page, page_no: int) -> Tuple[PageInfo, List[dict]]:
    """解析单个页面。"""
    rect = page.rect
    blocks_dict = page.get_text("dict")
    raw_blocks = blocks_dict.get("blocks", [])

    # 统计
    text_block_count = sum(1 for b in raw_blocks if b.get("type") == 0)
    image_block_count = sum(1 for b in raw_blocks if b.get("type") == 1)
    char_count = sum(
        len(span.get("text", ""))
        for b in raw_blocks if b.get("type") == 0
        for line in b.get("lines", [])
        for span in line.get("spans", [])
    )

    page_info = PageInfo(
        page_id=f"page_{page_no:03d}",
        page_no=page_no,
        width=rect.width,
        height=rect.height,
        bbox=(rect.x0, rect.y0, rect.x1, rect.y1),
        reading_direction=ReadingDirection.LTR,
        block_count=len(raw_blocks),
        text_block_count=text_block_count,
        image_count=image_block_count,
        table_count=0,
        char_count=char_count,
        block_ids=[],  # 后续由 orchestrator 填充
    )

    logger.debug(
        f"  页 {page_no}: {len(raw_blocks)} blocks "
        f"(文本={text_block_count}, 图片={image_block_count})"
    )

    return page_info, raw_blocks
