"""
cleaners/layout.py — Layout Cleaner
=====================================

职责：
  对所有 CleanElement（Text / Image / Table）统一检查 bbox：
    - bbox 超出页面边界 → clip_to_page_rect() 修正
    - 不删除元素

超出定义：
  bbox.x0 < 0
  bbox.y0 < 0
  bbox.x1 > page.width
  bbox.y1 > page.height

修正策略：
  clip_to_page_rect() — 将坐标钳制到页面范围内

接口：
    clean(document: CleanDocument) -> CleanDocument
"""

import logging
from typing import Tuple

from ..models import CleanDocument, CleanElement

logger = logging.getLogger(__name__)


def clip_bbox(bbox: Tuple[float, float, float, float],
              page_width: float,
              page_height: float) -> Tuple[float, float, float, float]:
    """将 bbox 钳制到页面范围内。

    Args:
        bbox: 原始 bbox (x0, y0, x1, y1)。
        page_width: 页面宽度。
        page_height: 页面高度。

    Returns:
        修正后的 bbox。
    """
    x0, y0, x1, y1 = bbox
    x0 = max(0.0, min(x0, page_width))
    y0 = max(0.0, min(y0, page_height))
    x1 = max(0.0, min(x1, page_width))
    y1 = max(0.0, min(y1, page_height))
    return (x0, y0, x1, y1)


def _is_bbox_out_of_bounds(bbox: Tuple[float, float, float, float],
                           pw: float, ph: float) -> bool:
    """判断 bbox 是否超出页面边界。"""
    x0, y0, x1, y1 = bbox
    return x0 < 0 or y0 < 0 or x1 > pw or y1 > ph


def clean(document: CleanDocument) -> CleanDocument:
    """执行布局清洗。

    Args:
        document: 待清洗的 CleanDocument。

    Returns:
        清洗后的 CleanDocument。
    """
    logger.info("=" * 60)
    logger.info("LayoutCleaner")
    logger.info("=" * 60)

    if not document.pages or not document.elements:
        return document

    # 建立页面宽高索引
    page_sizes = {p.page_no: (p.width, p.height) for p in document.pages}

    corrected = 0
    for elem in document.elements:
        if elem.removed:
            continue

        page_size = page_sizes.get(elem.page_no)
        if not page_size:
            continue

        pw, ph = page_size
        bbox = elem.bbox

        if not _is_bbox_out_of_bounds(bbox, pw, ph):
            continue

        clipped = clip_bbox(bbox, pw, ph)
        elem.bbox = clipped

        if "fix_bbox" not in elem.cleaning_log:
            elem.cleaning_log.append("fix_bbox")
        corrected += 1

        logger.debug(
            f"  bbox 修正: {elem.element_id} "
            f"({bbox[0]:.1f},{bbox[1]:.1f},{bbox[2]:.1f},{bbox[3]:.1f}) "
            f"→ ({clipped[0]:.1f},{clipped[1]:.1f},{clipped[2]:.1f},{clipped[3]:.1f})"
        )

    logger.info(f"LayoutCleaner 完成: 修正 {corrected} 元素 bbox")
    return document
