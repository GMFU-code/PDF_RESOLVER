"""
2_parser/block_parser.py — 文本块解析器
==========================================

将 PyMuPDF 原始 block dict 转换为 BlockInfo 对象。

职责:
  1. 接收 page_parser 输出的原始 block dict
  2. 解析 text block → BlockInfo + SpanInfo
  3. 解析 image block → BlockInfo（占位，不提取像素）
  4. 按页分配 reading_order

原则:
  - 保持"原汁原味"，不修改、不推断、不丢失
  - 保留 raw_block 完整 dict
  - 保留 spans 级字体信息
"""

import logging
from typing import List, Tuple

from .models import (
    BlockInfo,
    BlockType,
    SpanInfo,
)
from .utils import make_block_id

logger = logging.getLogger(__name__)


def parse_blocks(
    raw_blocks_per_page: List[List[dict]],
) -> Tuple[List[BlockInfo], List[BlockInfo], List[BlockInfo]]:
    """解析所有页面的原始 block 为 BlockInfo。

    Args:
        raw_blocks_per_page: page_parser 返回的每页原始 blocks。

    Returns:
        (all_blocks, text_blocks, image_blocks)
        - all_blocks: 所有 BlockInfo（全局平铺）
        - text_blocks: 文本类型 BlockInfo 子集
        - image_blocks: 图片类型 BlockInfo 子集
    """
    all_blocks: List[BlockInfo] = []
    text_blocks: List[BlockInfo] = []
    image_blocks: List[BlockInfo] = []

    block_seq = 0  # 全局序号

    for page_no, raw_blocks in enumerate(raw_blocks_per_page, start=1):
        reading_order = 0  # 每页从 0 开始

        for raw in raw_blocks:
            block_type = raw.get("type")

            if block_type == 0:  # text
                block_info = _parse_text_block(raw, page_no, block_seq, reading_order)
                text_blocks.append(block_info)
            elif block_type == 1:  # image
                block_info = _parse_image_block(raw, page_no, block_seq, reading_order)
                image_blocks.append(block_info)
            else:
                # 未知类型，作为文本处理
                block_info = _parse_text_block(raw, page_no, block_seq, reading_order)
                logger.debug(f"未知 block 类型 {block_type}，作为文本处理")

            all_blocks.append(block_info)
            block_seq += 1
            reading_order += 1

    logger.info(
        f"Block 解析完成: {len(all_blocks)} 个 "
        f"(文本={len(text_blocks)}, 图片={len(image_blocks)})"
    )

    return all_blocks, text_blocks, image_blocks


def _parse_text_block(raw: dict, page_no: int, block_seq: int, reading_order: int) -> BlockInfo:
    """解析一个文本 block (type=0)。"""
    bbox = _get_bbox(raw)
    lines = raw.get("lines", [])
    spans: List[SpanInfo] = []
    text_parts: List[str] = []

    for line in lines:
        for span_data in line.get("spans", []):
            span = SpanInfo(
                text=span_data.get("text", ""),
                font_name=span_data.get("font", ""),
                font_size=span_data.get("size", 0.0),
                font_flags=span_data.get("flags", 0),
                color=span_data.get("color", 0),
                bbox=_get_span_bbox(span_data),
            )
            spans.append(span)
            text_parts.append(span.text)

    return BlockInfo(
        block_id=make_block_id(page_no, block_seq),
        page_no=page_no,
        block_type=BlockType.TEXT,
        bbox=bbox,
        reading_order=reading_order,
        text="".join(text_parts),
        line_count=len(lines),
        span_count=len(spans),
        spans=spans,
        raw_block=raw,
    )


def _parse_image_block(raw: dict, page_no: int, block_seq: int, reading_order: int) -> BlockInfo:
    """解析一个图片 block (type=1) — 仅定位，不提取像素。"""
    bbox = _get_bbox(raw)

    return BlockInfo(
        block_id=make_block_id(page_no, block_seq),
        page_no=page_no,
        block_type=BlockType.IMAGE,
        bbox=bbox,
        reading_order=reading_order,
        text="",
        line_count=0,
        span_count=0,
        spans=[],
        raw_block=raw,
    )


def _get_bbox(raw: dict) -> Tuple[float, float, float, float]:
    """从 raw block 中提取 bbox。"""
    bbox = raw.get("bbox")
    if bbox and len(bbox) == 4:
        return (float(bbox[0]), float(bbox[1]), float(bbox[2]), float(bbox[3]))
    return (0.0, 0.0, 0.0, 0.0)


def _get_span_bbox(span_data: dict) -> Tuple[float, float, float, float]:
    """从 span dict 中提取 bbox。"""
    bbox = span_data.get("bbox")
    if bbox and len(bbox) == 4:
        return (float(bbox[0]), float(bbox[1]), float(bbox[2]), float(bbox[3]))
    return (0.0, 0.0, 0.0, 0.0)
