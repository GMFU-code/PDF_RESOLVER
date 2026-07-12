"""
4_structure/relation/base.py — 图片/表格关联公共逻辑
=====================================================

公共函数：正则、搜索逻辑
"""

import importlib
import logging
import re
from typing import List, Optional, Tuple

_models = importlib.import_module("parser.4_structure.models")
CleanElement = _models.CleanElement
CleanTextElement = _models.CleanTextElement

logger = logging.getLogger(__name__)

# ── Caption 正则 ──────────────────────────────────────────────────
# 中文图片：图1、图 1、图1-1、图1.1
RE_CAPTION_IMAGE_CN = re.compile(r"^(图\s?\d+([-.]\d+)*)")
# 英文图片：Figure 1, Fig.1, Fig 1
RE_CAPTION_IMAGE_EN = re.compile(r"^(Figure\s+\d+([-.]\d+)*|Fig\.?\s*\d+)")

# 中文表格：表1、表 1、表1-1、表1.1
RE_CAPTION_TABLE_CN = re.compile(r"^(表\s?\d+([-.]\d+)*)")
# 英文表格：Table 1, Table 1-1
RE_CAPTION_TABLE_EN = re.compile(r"^(Table\s+\d+([-.]\d+)*)")

CAPTION_MAX_DISTANCE = 100.0  # caption 与元素的最大垂直距离（pt）


def match_image_caption(text: str) -> Optional[str]:
    """检查文本是否为图片 caption。"""
    m = RE_CAPTION_IMAGE_CN.match(text)
    if m:
        return m.group(1)
    m = RE_CAPTION_IMAGE_EN.match(text)
    if m:
        return m.group(1)
    return None


def match_table_caption(text: str) -> Optional[str]:
    """检查文本是否为表格 caption。"""
    m = RE_CAPTION_TABLE_CN.match(text)
    if m:
        return m.group(1)
    m = RE_CAPTION_TABLE_EN.match(text)
    if m:
        return m.group(1)
    return None


def search_forward_for_caption(
    target_idx: int,
    ordered_elements: List[CleanElement],
    match_fn,
    page_no: int,
) -> Tuple[Optional[str], Optional[str]]:
    """从目标元素位置向后搜索 caption。

    Args:
        target_idx: 目标元素在 ordered_elements 中的索引。
        ordered_elements: 已排序的元素列表。
        match_fn: 匹配函数（match_image_caption 或 match_table_caption）。
        page_no: 目标元素页码（仅搜索同页）。

    Returns:
        (caption_text, element_id) 或 (None, None) 表示未找到。
    """
    for i in range(target_idx + 1, len(ordered_elements)):
        cand = ordered_elements[i]
        if cand.page_no != page_no:
            continue
        if not isinstance(cand, CleanTextElement):
            continue
        text = cand.cleaned_text.strip()
        if not text:
            continue

        caption = match_fn(text)
        if caption:
            # 检查距离
            distance = cand.bbox[1] - ordered_elements[target_idx].bbox[3]
            if distance <= CAPTION_MAX_DISTANCE:
                return caption, cand.element_id

    return None, None


def search_backward_for_caption(
    target_idx: int,
    ordered_elements: List[CleanElement],
    match_fn,
    page_no: int,
) -> Tuple[Optional[str], Optional[str]]:
    """从目标元素位置向前搜索 caption。"""
    for i in range(target_idx - 1, -1, -1):
        cand = ordered_elements[i]
        if cand.page_no != page_no:
            continue
        if not isinstance(cand, CleanTextElement):
            continue
        text = cand.cleaned_text.strip()
        if not text:
            continue

        caption = match_fn(text)
        if caption:
            distance = ordered_elements[target_idx].bbox[1] - cand.bbox[3]
            if distance <= CAPTION_MAX_DISTANCE:
                return caption, cand.element_id

    return None, None
