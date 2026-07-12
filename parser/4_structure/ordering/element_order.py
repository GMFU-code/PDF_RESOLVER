"""
4_structure/ordering/element_order.py — 元素预处理与排序
=========================================================

功能：
  1. Element Filtering：过滤超小字号和边角装饰文字（仅用于标题分析，不删除）
  2. Element Ordering：按 page_no → y0 → x0 恢复阅读顺序
  3. Layout Statistics：计算 body_font_size（众数）和 avg_body_gap（中位数）

设计文档：Stage4 4.2 / 4.3 / 4.4 节
"""

import importlib
import logging
from dataclasses import dataclass
from statistics import median, mode
from typing import List, Tuple

# ── 动态导入 Stage 3 ──────────────────────────────────────
_cleaner = importlib.import_module("parser.3_cleaner.models")
CleanDocument = _cleaner.CleanDocument
CleanElement = _cleaner.CleanElement
CleanTextElement = _cleaner.CleanTextElement

logger = logging.getLogger(__name__)

# ── 常量 ──────────────────────────────────────────────────────────
MIN_FONT_SIZE = 6.0        # <6pt 排除出标题分析
MARGIN_RATIO = 0.05        # 页面边缘 5% 视为边角装饰


# ====================================================================
# Element Filtering
# ====================================================================

def filter_elements(document: CleanDocument) -> Tuple[List[CleanElement], List[str]]:
    """过滤不适合作标题分析的元素。

    过滤规则：
      - font_size < 6pt → 从标题分析中排除
      - x0 < page_width * 0.05 或 x0 > page_width * 0.95 → 从统计中排除
      - 非文本元素（Image/Table）始终保留

    Args:
        document: CleanDocument 对象。

    Returns:
        (valid_elements, excluded_ids) 二元组：
          valid_elements: 可用于标题分析的元素列表
          excluded_ids:   被排除元素的 element_id 列表（便于日志追踪）
    """
    # 构建 page 尺寸索引
    page_dims = {p.page_no: (p.width, p.height) for p in document.pages}

    valid: List[CleanElement] = []
    excluded_ids: List[str] = []

    for elem in document.elements:
        # 非文本元素始终保留
        if not isinstance(elem, CleanTextElement):
            valid.append(elem)
            continue

        # 规则 1：超小字号过滤
        if elem.font_size < MIN_FONT_SIZE:
            excluded_ids.append(elem.element_id)
            continue

        # 规则 2：边角装饰文字过滤
        page_w, _ = page_dims.get(elem.page_no, (0, 0))
        if page_w > 0:
            x0 = elem.bbox[0]
            if x0 < page_w * MARGIN_RATIO or x0 > page_w * (1 - MARGIN_RATIO):
                excluded_ids.append(elem.element_id)
                continue

        valid.append(elem)

    logger.info(
        f"Element Filtering: {len(document.elements)} → {len(valid)} valid, "
        f"{len(excluded_ids)} excluded"
    )
    return valid, excluded_ids


# ====================================================================
# Element Ordering
# ====================================================================

def order_elements(elements: List[CleanElement]) -> List[CleanElement]:
    """按阅读顺序排序元素。

    排序规则（与设计文档一致）：
      1. page_no 升序
      2. bbox[1] (y0) 升序（页面左上角为原点，y0 越小越靠上）
      3. bbox[0] (x0) 升序（从左到右）

    Args:
        elements: 待排序的元素列表。

    Returns:
        排序后的新列表（不修改原列表）。
    """
    ordered = sorted(
        elements,
        key=lambda e: (e.page_no, e.bbox[1], e.bbox[0]),
    )
    return ordered


# ====================================================================
# Layout Statistics
# ====================================================================

def compute_body_font_size(valid_text_elements: List[CleanTextElement]) -> float:
    """计算正文基准字号（取众数，排除噪声后应该集中在正文字号上）。

    Args:
        valid_text_elements: 经过过滤的有效文本元素列表。

    Returns:
        正文基准字号（pt）。如无法计算众数，返回中位数回退。
    """
    if not valid_text_elements:
        return 9.0  # 默认值

    sizes = [e.font_size for e in valid_text_elements if e.font_size >= MIN_FONT_SIZE]
    if not sizes:
        return 9.0

    try:
        return mode(sizes)
    except Exception:
        return median(sizes)


def compute_avg_body_gap(ordered_elements: List[CleanElement]) -> float:
    """计算正文平均间距（取中位数）。

    只考虑同一页内相邻元素之间的垂直间距。
    跨页间距不参与计算（页面末尾→页首的间隙不是真实间距）。

    Args:
        ordered_elements: 已排序的元素列表。

    Returns:
        正文基准间距（pt）。
    """
    gaps = []
    for i in range(1, len(ordered_elements)):
        prev = ordered_elements[i - 1]
        curr = ordered_elements[i]

        # 跨页不计算间距
        if prev.page_no != curr.page_no:
            continue

        gap = curr.bbox[1] - prev.bbox[3]  # curr.y0 - prev.y1
        if gap > 0:
            gaps.append(gap)

    if not gaps:
        return 12.0  # 默认值（约一行高度）

    return median(gaps)


@dataclass
class LayoutStats:
    """文档布局统计结果。"""
    body_font_size: float = 9.0
    avg_body_gap: float = 12.0
    valid_count: int = 0


def compute_layout_stats(ordered_elements: List[CleanElement]) -> LayoutStats:
    """一步计算全部布局统计信息。

    Args:
        ordered_elements: 经过过滤 + 排序后的元素列表。

    Returns:
        LayoutStats 对象，包含 body_font_size 和 avg_body_gap。
    """
    text_elements = [e for e in ordered_elements if isinstance(e, CleanTextElement)]

    body_size = compute_body_font_size(text_elements)
    avg_gap = compute_avg_body_gap(ordered_elements)

    logger.info(
        f"Layout Stats: body_font_size={body_size:.1f}pt, "
        f"avg_body_gap={avg_gap:.1f}pt, "
        f"valid_text={len(text_elements)}"
    )

    return LayoutStats(
        body_font_size=body_size,
        avg_body_gap=avg_gap,
        valid_count=len(text_elements),
    )
