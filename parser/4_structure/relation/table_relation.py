"""
4_structure/relation/table_relation.py — 表格关联
==================================================

从 Table 元素向前搜索最近的 Caption 文本。
"""

import importlib
import logging
from typing import List

_base = importlib.import_module("parser.4_structure.relation.base")
match_table_caption = _base.match_table_caption
search_backward_for_caption = _base.search_backward_for_caption

_models = importlib.import_module("parser.4_structure.models")
CleanElement = _models.CleanElement
CleanTableElement = _models.CleanTableElement
CleanTextElement = _models.CleanTextElement
Relation = _models.Relation
RELATION_TYPE_TABLE_CAPTION = _models.RELATION_TYPE_TABLE_CAPTION

logger = logging.getLogger(__name__)


def build_table_relations(
    ordered_elements: List[CleanElement],
) -> List[Relation]:
    """建立表格 → Caption 关联。

    规则（设计文档 4.9 节）：
      表格通常 Caption 在上，表格在下。
      从 Table 元素向前搜索最近的 CleanTextElement，
      匹配「表 X」或「Table X」正则，且距离 < 100pt。

    Args:
        ordered_elements: 已排序的元素列表。

    Returns:
        Relation 列表。
    """
    relations: List[Relation] = []
    rel_counter = 1

    for idx, elem in enumerate(ordered_elements):
        if not isinstance(elem, CleanTableElement):
            continue

        caption_text, caption_elem_id = search_backward_for_caption(
            target_idx=idx,
            ordered_elements=ordered_elements,
            match_fn=match_table_caption,
            page_no=elem.page_no,
        )

        if caption_text and caption_elem_id:
            rel = Relation(
                relation_id=f"rel_{rel_counter:04d}",
                source_id=elem.element_id,
                target_id=caption_elem_id,
                relation_type=RELATION_TYPE_TABLE_CAPTION,
                confidence=0.8,
                metadata={"caption": caption_text},
            )
            relations.append(rel)
            rel_counter += 1

    logger.info(f"Table Relations: {len(relations)} table-caption links")
    return relations
