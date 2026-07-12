"""
cleaners/header_footer.py — Header / Footer Cleaner
=====================================================

职责：
  检测并标记页眉/页脚元素为 removed=True。
  不真正删除，采用软删除（removed=True）。

两层算法：
  第一层 — 区域过滤：
    页眉区域 center_y < page.height * 0.10
    页脚区域 center_y > page.height * 0.90

  第二层 — 重复检测（页眉/页脚候选元素）：
    连续页数 N >= 3
    位置误差 <= 5pt
    文本相似度 >= 0.9 (difflib.SequenceMatcher)
    或匹配页码正则

  图片 Logo 判定：
    处于已匹配 Header/Footer 区域内的 ImageElement 标记 removed

接口：
    clean(document: CleanDocument) -> CleanDocument
"""

import logging
import difflib
import re
from collections import defaultdict
from typing import List, Tuple

from ..models import (
    CleanDocument,
    CleanElement,
    CleanTextElement,
    CleanImageElement,
    CleanerResult,
)

logger = logging.getLogger(__name__)

# ── 阈值常量 ──────────────────────────────────────────────────────

HEADER_RATIO = 0.10            # 页眉区域占比（页面上部 10%）
FOOTER_RATIO = 0.10            # 页脚区域占比（页面下部 10%）
MIN_CONSECUTIVE_PAGES = 3      # 最小连续页数
POSITION_TOLERANCE = 5.0       # 位置容差 (pt)
SIMILARITY_THRESHOLD = 0.9     # 文本相似度阈值

PAGE_NUMBER_PATTERN = re.compile(
    r"^\s*(\d+|[—–-]?\s*\d+\s*[—–-]?)\s*$"
)


def clean(document: CleanDocument) -> CleanDocument:
    """执行 Header / Footer 清洗。

    Args:
        document: 待清洗的 CleanDocument。

    Returns:
        清洗后的 CleanDocument（已标记页眉/页脚）。
    """
    logger.info("=" * 60)
    logger.info("HeaderFooterCleaner")
    logger.info("=" * 60)

    if not document.pages or not document.elements:
        logger.warning("空文档，跳过 HeadFooterCleaner")
        return document

    # 1. 建立页面索引
    page_map = {p.page_no: p for p in document.pages}

    # 2. 按页码分组 TextElement
    texts_by_page = _group_text_elements_by_page(document.elements)

    # 3. 检测页眉
    _detect_zone(
        document=document,
        page_map=page_map,
        texts_by_page=texts_by_page,
        zone_name="header",
        zone_func=_is_in_header_zone,
        was_flag="was_header",
    )

    # 4. 检测页脚
    _detect_zone(
        document=document,
        page_map=page_map,
        texts_by_page=texts_by_page,
        zone_name="footer",
        zone_func=_is_in_footer_zone,
        was_flag="was_footer",
    )

    # 5. 处理页眉/页脚区域的 ImageElement
    _mark_header_footer_images(document, page_map)

    processed = len(document.elements)
    logger.info(f"HeaderFooterCleaner 完成: 处理 {processed} 元素")
    return document


def _is_in_header_zone(center_y: float, page_height: float) -> bool:
    """判断中心 Y 坐标是否在页眉区域。"""
    return center_y < page_height * HEADER_RATIO


def _is_in_footer_zone(center_y: float, page_height: float) -> bool:
    """判断中心 Y 坐标是否在页脚区域。"""
    return center_y > page_height * (1.0 - FOOTER_RATIO)


def _get_center_y(bbox: tuple) -> float:
    """获取 bbox 的中心 Y 坐标。"""
    return (bbox[1] + bbox[3]) / 2.0


def _group_text_elements_by_page(elements: List[CleanElement]) -> dict:
    """按页码对 TextElement 分组，只保留未 removed 的。"""
    groups = defaultdict(list)
    for elem in elements:
        if isinstance(elem, CleanTextElement) and not elem.removed:
            groups[elem.page_no].append(elem)
    return dict(groups)


def _detect_zone(
    document: CleanDocument,
    page_map: dict,
    texts_by_page: dict,
    zone_name: str,
    zone_func,
    was_flag: str,
):
    """检测指定区域（页眉/页脚）的重复内容并标记。"""
    # 候选：{text_normalized: [(page_no, center_y, elem)]}
    candidates = _collect_zone_candidates(texts_by_page, page_map, zone_func)

    for norm_text, occurrences in candidates.items():
        if len(occurrences) < MIN_CONSECUTIVE_PAGES:
            continue

        # 按页码排序
        occurrences.sort(key=lambda x: x[0])

        # 检测连续序列
        sequences = _find_consecutive_sequences(occurrences)

        for seq in sequences:
            if len(seq) < MIN_CONSECUTIVE_PAGES:
                continue
            _mark_sequence(document, seq, was_flag)


def _collect_zone_candidates(
    texts_by_page: dict,
    page_map: dict,
    zone_func,
) -> dict:
    """收集位于指定区域的元素作为候选。"""
    candidates = defaultdict(list)  # {normalized_text: [(page_no, center_y, elem), ...]}

    for page_no, elems in texts_by_page.items():
        page = page_map.get(page_no)
        if not page:
            continue
        page_h = page.height

        for elem in elems:
            center_y = _get_center_y(elem.bbox)
            if not zone_func(center_y, page_h):
                continue

            text = elem.cleaned_text
            if not text or not text.strip():
                continue

            # 页码模式 — 直接判定为页眉/页脚
            stripped = text.strip()
            if PAGE_NUMBER_PATTERN.match(stripped):
                _mark_as_removed(document, elem, f"page_number_{zone_name}")
                continue

            # 对文本做轻度归一化后作为分组 key
            norm_key = text.strip().lower()[:80]
            candidates[norm_key].append((page_no, center_y, elem))

    return candidates


def _find_consecutive_sequences(occurrences: list) -> list:
    """从排序后的 occurrence 列表中提取连续页序列。"""
    if not occurrences:
        return []

    sequences = []
    current_seq = [occurrences[0]]

    for i in range(1, len(occurrences)):
        prev_page = current_seq[-1][0]
        curr_page = occurrences[i][0]
        prev_y = current_seq[-1][1]
        curr_y = occurrences[i][1]

        # 连续页 + 位置容差
        if curr_page == prev_page + 1 and abs(curr_y - prev_y) <= POSITION_TOLERANCE:
            current_seq.append(occurrences[i])
        else:
            if len(current_seq) >= MIN_CONSECUTIVE_PAGES:
                sequences.append(current_seq)
            current_seq = [occurrences[i]]

    if len(current_seq) >= MIN_CONSECUTIVE_PAGES:
        sequences.append(current_seq)

    return sequences


def _mark_sequence(document: CleanDocument, sequence: list, was_flag: str):
    """标记序列中的所有元素。"""
    # 用序列中第 1 个元素的文本作为基准
    ref_text = sequence[0][2].cleaned_text.strip()

    for page_no, center_y, elem in sequence:
        text = elem.cleaned_text.strip()
        similarity = difflib.SequenceMatcher(None, ref_text, text).ratio()

        if similarity >= SIMILARITY_THRESHOLD:
            _mark_as_removed(document, elem, f"remove_{was_flag.replace('was_', '')}")


def _mark_as_removed(document: CleanDocument, elem: CleanElement, tag: str):
    """标记元素为 removed。"""
    elem.removed = True
    if tag not in elem.cleaning_log:
        elem.cleaning_log.append(tag)

    if isinstance(elem, CleanTextElement):
        if "header" in tag:
            elem.was_header = True
        elif "footer" in tag:
            elem.was_footer = True


def _mark_header_footer_images(document: CleanDocument, page_map: dict):
    """标记页眉/页脚区域的 ImageElement。"""
    # 收集已标记 header/footer 的页和区域
    header_pages = set()
    footer_pages = set()

    for elem in document.elements:
        if isinstance(elem, CleanTextElement) and elem.removed:
            if elem.was_header:
                header_pages.add(elem.page_no)
            if elem.was_footer:
                footer_pages.add(elem.page_no)

    for elem in document.elements:
        if not isinstance(elem, CleanImageElement) or elem.removed:
            continue

        page = page_map.get(elem.page_no)
        if not page:
            continue

        center_y = _get_center_y(elem.bbox)
        page_h = page.height

        if elem.page_no in header_pages and _is_in_header_zone(center_y, page_h):
            elem.removed = True
            if "remove_header" not in elem.cleaning_log:
                elem.cleaning_log.append("remove_header_logo")

        elif elem.page_no in footer_pages and _is_in_footer_zone(center_y, page_h):
            elem.removed = True
            if "remove_footer" not in elem.cleaning_log:
                elem.cleaning_log.append("remove_footer_logo")
