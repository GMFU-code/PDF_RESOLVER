"""
3_cleaner/converter.py — ModelConverter
=========================================

职责：
  将 Stage 2 的 ParsedDocument 转换为 CleanDocument。
  这是 Pipeline 的第一步，在 Cleaner 之前独立完成。

映射规则（与设计文档一致）：
  - TextElement  → CleanTextElement
  - ImageElement → CleanImageElement
  - TableElement → CleanTableElement

关键规则：
  - source_block_ids 初始为 [block_id]（长度 1 的列表）
  - was_header/was_footer 初始 False（由 HeaderFooterCleaner 重新计算）
  - removed 初始 False
  - cleaning_log 初始 []
  - TableElement.cells → CleanTableElement.cleaned_cells（直接复制）
"""

import logging
from typing import List

from .models import (
    CleanDocument,
    CleanElement,
    CleanTextElement,
    CleanImageElement,
    CleanTableElement,
    CleanElementType,
    CleanPageInfo,
)
from .utils import generate_clean_element_id

logger = logging.getLogger(__name__)


def convert(parsed_document) -> CleanDocument:
    """将 ParsedDocument 转换为 CleanDocument。

    Args:
        parsed_document: Stage 2 输出的 ParsedDocument 对象。

    Returns:
        转换后的 CleanDocument（尚未清洗）。
    """
    logger.info("=" * 60)
    logger.info("Converter: ParsedDocument → CleanDocument")
    logger.info("=" * 60)

    doc_id = parsed_document.document_info.basic_info.doc_id

    # ── 构建 BlockInfo 索引（供字体信息查找）────────────────────────
    blocks_by_id: dict = {}
    if hasattr(parsed_document, 'blocks'):
        blocks_by_id = {b.block_id: b for b in parsed_document.blocks}

    # ── 转换所有 Element → CleanElement ───────────────────────────
    clean_elements: List[CleanElement] = []
    for elem in parsed_document.elements:
        clean_elem = _convert_element(elem, blocks_by_id)
        clean_elements.append(clean_elem)

    # ── 构建 CleanPageInfo ────────────────────────────────────────
    element_ids_by_page: dict = _index_element_ids_by_page(clean_elements)
    clean_pages: List[CleanPageInfo] = []
    for page in parsed_document.pages:
        clean_page = _build_clean_page_info(page, element_ids_by_page, clean_elements)
        clean_pages.append(clean_page)

    document = CleanDocument(
        document_id=doc_id,
        pages=clean_pages,
        elements=clean_elements,
    )

    logger.info(
        f"Converter 完成: {len(clean_pages)} 页, {len(clean_elements)} 元素"
    )
    return document


def _get_elem_type(elem) -> str:
    """获取 Element 类型字符串（兼容 Enum/value 访问）。"""
    raw = elem.element_type
    if hasattr(raw, 'value'):
        return raw.value
    return str(raw).lower()


def _convert_element(elem, blocks_by_id: dict = None) -> CleanElement:
    """单个 Element → CleanElement 转换。"""
    type_str = _get_elem_type(elem)

    if type_str == "text":
        return _convert_text_element(elem, blocks_by_id)
    elif type_str == "image":
        return _convert_image_element(elem)
    elif type_str == "table":
        return _convert_table_element(elem)
    else:
        logger.warning(f"未知 ElementType: {type_str} (id={getattr(elem, 'element_id', '?')})，按文本处理")
        return _convert_text_element(elem, blocks_by_id)


def _convert_text_element(elem, blocks_by_id: dict = None) -> CleanTextElement:
    """TextElement → CleanTextElement（含字体信息提取）。"""
    # ── 从 BlockInfo.spans 提取字体信息 ──────────────────────────
    font_name = ""
    font_size = 0.0
    is_bold = False

    if blocks_by_id:
        block = blocks_by_id.get(elem.block_id)
        if block and hasattr(block, 'spans') and block.spans:
            span = block.spans[0]  # 取第一个 span
            font_name = getattr(span, 'font_name', "") or ""
            font_size = getattr(span, 'font_size', 0.0) or 0.0
            font_flags = getattr(span, 'font_flags', 0) or 0
            is_bold = bool(font_flags & 2)  # PyMuPDF bold bit flag

    return CleanTextElement(
        element_id=generate_clean_element_id(elem.block_id),
        source_block_ids=[elem.block_id],
        page_no=elem.page_no,
        bbox=elem.bbox,
        cleaned_text=getattr(elem, 'text', ""),
        language=getattr(elem, 'language', ""),
        font_name=font_name,
        font_size=font_size,
        is_bold=is_bold,
        was_header=False,
        was_footer=False,
        removed=False,
        cleaning_log=[],
    )


def _convert_image_element(elem) -> CleanImageElement:
    """ImageElement → CleanImageElement。"""
    return CleanImageElement(
        element_id=generate_clean_element_id(elem.block_id),
        source_block_ids=[elem.block_id],
        page_no=elem.page_no,
        bbox=elem.bbox,
        removed=False,
        cleaning_log=[],
        image_id=getattr(elem, 'image_id', ""),
        width=getattr(elem, 'width', 0.0),
        height=getattr(elem, 'height', 0.0),
        image_path=getattr(elem, 'image_path', None),
    )


def _convert_table_element(elem) -> CleanTableElement:
    """TableElement → CleanTableElement。"""
    cells = list(getattr(elem, 'cells', []))

    return CleanTableElement(
        element_id=generate_clean_element_id(elem.block_id),
        source_block_ids=[elem.block_id],
        page_no=elem.page_no,
        bbox=elem.bbox,
        removed=False,
        cleaning_log=[],
        table_id=getattr(elem, 'table_id', ""),
        rows=getattr(elem, 'rows', 0),
        cols=getattr(elem, 'cols', 0),
        cleaned_cells=cells,
    )


def _index_element_ids_by_page(elements: List[CleanElement]) -> dict:
    """按页码索引 element_id。"""
    page_map = {}
    for elem in elements:
        pn = elem.page_no
        if pn not in page_map:
            page_map[pn] = []
        page_map[pn].append(elem.element_id)
    return page_map


def _build_clean_page_info(page, element_ids_by_page, all_elements) -> CleanPageInfo:
    """从 Stage 2 PageInfo 构建 CleanPageInfo（统计重新计算）。"""
    pn = page.page_no
    element_ids = element_ids_by_page.get(pn, [])

    # 统计
    page_elements = [e for e in all_elements if e.page_no == pn]
    element_count = len(page_elements)
    active_count = sum(1 for e in page_elements if not e.removed)
    removed_count = element_count - active_count

    text_count = sum(1 for e in page_elements if isinstance(e, CleanTextElement))
    image_count = sum(1 for e in page_elements if isinstance(e, CleanImageElement))
    table_count = sum(1 for e in page_elements if isinstance(e, CleanTableElement))

    # char_count 只统计有效文本
    char_count = sum(
        len(e.cleaned_text) if isinstance(e, CleanTextElement) and not e.removed else 0
        for e in page_elements
    )

    # 兼容访问 reading_direction
    rd = getattr(page, 'reading_direction', "ltr")
    if hasattr(rd, 'value'):
        rd = rd.value

    return CleanPageInfo(
        page_id=page.page_id,
        page_no=pn,
        width=getattr(page, 'width', 0.0),
        height=getattr(page, 'height', 0.0),
        bbox=getattr(page, 'bbox', (0.0, 0.0, 0.0, 0.0)),
        reading_direction=str(rd),
        element_ids=element_ids,
        element_count=element_count,
        active_element_count=active_count,
        removed_element_count=removed_count,
        text_count=text_count,
        image_count=image_count,
        table_count=table_count,
        char_count=char_count,
    )
