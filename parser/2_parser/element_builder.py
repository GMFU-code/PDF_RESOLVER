"""
2_parser/element_builder.py — Element 构建器
===============================================

将 BlockInfo（Fact Layer）1:1 映射为 Element（Semantic Layer）。

映射规则:
  - BlockType.TEXT  → TextElement
  - BlockType.IMAGE → ImageElement
  - BlockType.TABLE → TableElement（由 table_parser 提供）

原则:
  - 1:1 映射，不做 Merge / Split
  - 不做推断（标题识别、语言检测等留给后续阶段）
"""

import logging
from typing import List

from .models import (
    BlockInfo,
    BlockType,
    Element,
    ElementType,
    TextElement,
    ImageElement,
    TableElement,
)

logger = logging.getLogger(__name__)


def build_elements(
    all_blocks: List[BlockInfo],
    image_elements: List[ImageElement],
    table_elements: List[TableElement],
) -> List[Element]:
    """将所有 BlockInfo 1:1 映射为 Element。

    Args:
        all_blocks: 所有 BlockInfo。
        image_elements: image_parser 输出的 ImageElement。
        table_elements: table_parser 输出的 TableElement。

    Returns:
        全局平铺的 Element 列表。
    """
    # 建立 image/table 的查找索引
    image_map = {e.block_id: e for e in image_elements}
    table_by_page = _index_tables_by_page(table_elements)

    elements: List[Element] = []

    for block in all_blocks:
        element = _block_to_element(block, image_map, table_by_page)
        if element:
            elements.append(element)

    logger.info(f"Element 构建完成: {len(elements)} 个元素")
    return elements


def _block_to_element(
    block: BlockInfo,
    image_map: dict,
    table_by_page: dict,
) -> Element:
    """单个 BlockInfo → Element 映射。"""
    block_type = block.block_type

    if block_type == BlockType.TEXT:
        return TextElement(
            element_id=block.block_id,
            block_id=block.block_id,
            page_no=block.page_no,
            element_type=ElementType.TEXT,
            bbox=block.bbox,
            text=block.text,
            language="",
            is_title=False,
            is_header=False,
            is_footer=False,
        )

    elif block_type == BlockType.IMAGE:
        # 尝试从 image_map 获取详细信息
        img_elem = image_map.get(block.block_id)
        if img_elem:
            return img_elem
        # fallback：从 block 数据构造
        return ImageElement(
            element_id=block.block_id,
            block_id=block.block_id,
            page_no=block.page_no,
            element_type=ElementType.IMAGE,
            bbox=block.bbox,
        )

    elif block_type == BlockType.TABLE:
        # 查找该页表格
        page_tables = table_by_page.get(block.page_no, [])
        if page_tables:
            tbl = page_tables.pop(0)  # 按 reading_order 分配
            block.table_id = tbl.table_id  # 回写
            return tbl

        # fallback
        return TableElement(
            element_id=block.block_id,
            block_id=block.block_id,
            page_no=block.page_no,
            element_type=ElementType.TABLE,
            bbox=block.bbox,
        )

    else:
        logger.warning(f"未知 block_type: {block_type} (block_id={block.block_id})")
        return TextElement(
            element_id=block.block_id,
            block_id=block.block_id,
            page_no=block.page_no,
            element_type=ElementType.TEXT,
            bbox=block.bbox,
            text=block.text,
        )


def _index_tables_by_page(table_elements: List[TableElement]) -> dict:
    """将表格按页码建立索引。"""
    index = {}
    for tbl in table_elements:
        page_no = tbl.page_no
        if page_no not in index:
            index[page_no] = []
        index[page_no].append(tbl)
    return index
