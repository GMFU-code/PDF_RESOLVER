"""
2_parser/image_parser.py — 图片解析器
========================================

从 PDF 中提取图片并保存为 PNG 文件。

职责:
  1. 遍历所有页面，从 page.get_text("dict") 获取 image block
  2. 通过 page.get_images() 获取图片数据引用
  3. 按 image block 的 `number` 字段匹配到对应的 xref
  4. 提取 Pixmap 并保存为 PNG
  5. 建立 ImageElement

匹配策略:
  - image block 的 `number` 字段 = 图片在页面资源中的编号
  - page.get_images(full=True) 列表索引 + 兜底搜索
  - 如果 `number` 索引越界，遍历 get_images 按 bbox 匹配

原则:
  - 只做：定位 → 裁剪 → 保存 → ImageElement
  - 不做：OCR、Caption
"""

import logging
from pathlib import Path
from typing import List, Optional, Tuple

import fitz  # PyMuPDF

from .models import BlockInfo, BlockType, ElementType, ImageElement
from .utils import make_image_id, make_image_path, make_image_output_dir

logger = logging.getLogger(__name__)


def _bbox_center_dist(
    a: Tuple[float, float, float, float],
    b: Tuple[float, float, float, float],
) -> float:
    """计算两个 bbox 中心点之间的欧氏距离。"""
    ax, ay = (a[0] + a[2]) / 2, (a[1] + a[3]) / 2
    bx, by = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
    return ((ax - bx) ** 2 + (ay - by) ** 2) ** 0.5


def extract_images(
    doc: fitz.Document,
    doc_id: str,
    text_blocks: List[BlockInfo],
    image_blocks: List[BlockInfo],
) -> List[ImageElement]:
    """从 PDF 中提取所有图片。

    通过匹配 image block 的 bbox 与 get_images() 条目来
    确定每个 block 对应的图片数据。

    Args:
        doc: PyMuPDF Document 对象。
        doc_id: 文档 ID。
        text_blocks: 文本 block 列表（保留接口）。
        image_blocks: 图片 block 列表。

    Returns:
        ImageElement 列表。
    """
    output_dir = make_image_output_dir(doc_id)
    output_dir.mkdir(parents=True, exist_ok=True)

    image_elements: List[ImageElement] = []
    img_seq = 0

    # 按页码分组 image block
    blocks_by_page: dict = {}
    for blk in image_blocks:
        blocks_by_page.setdefault(blk.page_no, []).append(blk)

    for page_no in range(doc.page_count):
        page = doc.load_page(page_no)
        pn = page_no + 1
        page_blocks = blocks_by_page.get(pn, [])

        if not page_blocks:
            continue

        # 获取该页所有图片的 xref 列表
        try:
            all_page_images = page.get_images(full=True)
        except Exception as e:
            logger.warning(f"  页 {pn}: 获取图片列表失败: {e}")
            continue

        # 对每个 image block，找到对应的 xref
        for block in page_blocks:
            raw = block.raw_block
            block_bbox = block.bbox
            img_number = raw.get("number")
            xref = None

            # 方法1: 直接使用 number 作为索引
            if img_number is not None and img_number < len(all_page_images):
                xref = all_page_images[img_number][0]

            # 方法2: 如果方法1失败，遍历搜索匹配的图片
            if xref is None:
                best_dist = 50.0  # 距离阈值 (pt)
                best_xref = None
                for i, img_entry in enumerate(all_page_images):
                    # 通过 bbox 中心距离来匹配
                    # 使用 get_image_bbox 获取图片位置（如果支持）
                    img_bbox = _get_image_bbox_fallback(page, img_entry)
                    if img_bbox:
                        dist = _bbox_center_dist(block_bbox, img_bbox)
                        if dist < best_dist:
                            best_dist = dist
                            best_xref = img_entry[0]
                xref = best_xref

            if xref is None:
                logger.debug(f"  {block.block_id}: 无法找到对应图片数据，跳过")
                continue

            # 提取并保存图片
            try:
                pix = fitz.Pixmap(doc, xref)
                # CMYK → RGB
                if pix.n > 4:
                    pix = fitz.Pixmap(fitz.csRGB, pix)

                image_id = make_image_id(pn, img_seq)
                save_path = make_image_path(doc_id, pn, img_seq)
                save_path.parent.mkdir(parents=True, exist_ok=True)
                pix.save(str(save_path))

                # 计算实际宽高
                img_w = round(block_bbox[2] - block_bbox[0], 2)
                img_h = round(block_bbox[3] - block_bbox[1], 2)

                elem = ImageElement(
                    element_id=block.block_id,
                    block_id=block.block_id,
                    page_no=pn,
                    element_type=ElementType.IMAGE,
                    bbox=block_bbox,
                    image_id=image_id,
                    width=img_w,
                    height=img_h,
                    image_path=str(save_path),
                )

                # 回写 image_id 到 BlockInfo
                block.image_id = image_id
                image_elements.append(elem)
                img_seq += 1

                logger.debug(f"  {image_id}: 页{pn}, {img_w}x{img_h}, {save_path.name}")

            except Exception as e:
                logger.debug(f"  {block.block_id}: 图片提取失败: {e}")
                continue
            finally:
                if 'pix' in locals():
                    pix = None

    # 统计未匹配的 block
    unmatched = [b for b in image_blocks if not b.image_id]
    if unmatched:
        logger.debug(f"  未匹配到数据的 image block: {len(unmatched)} 个")

    logger.info(
        f"图片提取完成: 成功={len(image_elements)}, "
        f"未匹配block={len(unmatched)}"
    )
    return image_elements


def _get_image_bbox_fallback(
    page: fitz.Page, img_entry: tuple
) -> Optional[Tuple[float, float, float, float]]:
    """获取图片在页面上的 bbox（兼容不同 PyMuPDF 版本）。"""
    try:
        # PyMuPDF 1.23+: get_image_bbox 接受 image 条目
        result = page.get_image_bbox(img_entry)
        if hasattr(result, "x0"):
            return (result.x0, result.y0, result.x1, result.y1)
        if isinstance(result, (tuple, list)) and len(result) == 4:
            return tuple(result)
    except Exception:
        pass

    try:
        # 后备：只传 xref
        result = page.get_image_bbox(img_entry[0])
        if hasattr(result, "x0"):
            return (result.x0, result.y0, result.x1, result.y1)
        if isinstance(result, (tuple, list)) and len(result) == 4:
            return tuple(result)
    except Exception:
        pass

    return None
