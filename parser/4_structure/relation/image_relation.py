"""
4_structure/relation/image_relation.py — 图片关联
==================================================

从 Image 元素向后搜索最近的 Caption 文本。
"""

import importlib
import logging
from typing import List, Optional

# ── 动态导入 ───────────────────────────────────────────────
_base = importlib.import_module("parser.4_structure.relation.base")
match_image_caption = _base.match_image_caption
search_forward_for_caption = _base.search_forward_for_caption

_models = importlib.import_module("parser.4_structure.models")
CleanElement = _models.CleanElement
CleanImageElement = _models.CleanImageElement
CleanTextElement = _models.CleanTextElement
Relation = _models.Relation
RELATION_TYPE_IMAGE_CAPTION = _models.RELATION_TYPE_IMAGE_CAPTION

logger = logging.getLogger(__name__)


def build_image_relations(
    ordered_elements: List[CleanElement],
) -> List[Relation]:
    """建立图片 → Caption 关联。

    规则（设计文档 4.9 节）：
      图片通常在上，Caption 在下。
      从 Image 元素向后搜索最近的 CleanTextElement，
      匹配「图 X」或「Figure X」正则，且距离 < 100pt。

    Args:
        ordered_elements: 已排序的元素列表。

    Returns:
        Relation 列表。
    """
    relations: List[Relation] = []
    rel_counter = 1

    for idx, elem in enumerate(ordered_elements):
        if not isinstance(elem, CleanImageElement):
            continue

        caption_text, caption_elem_id = search_forward_for_caption(
            target_idx=idx,
            ordered_elements=ordered_elements,
            match_fn=match_image_caption,
            page_no=elem.page_no,
        )

        if caption_text and caption_elem_id:
            rel = Relation(
                relation_id=f"rel_{rel_counter:04d}",
                source_id=elem.element_id,
                target_id=caption_elem_id,
                relation_type=RELATION_TYPE_IMAGE_CAPTION,
                confidence=0.8,
                metadata={"caption": caption_text},
            )
            relations.append(rel)
            rel_counter += 1

    logger.info(f"Image Relations: {len(relations)} image-caption links")
    return relations
