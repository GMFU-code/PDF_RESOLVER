"""
4_structure/evaluator/structure_eval.py — 结构评估
====================================================

第一阶段自动评估（无标注）：
  1. 标题一致性 — 标题文本是否来自原文、顺序是否一致
  2. Section 统计 — 章节数量、层级分布
"""

import importlib
import logging
from typing import Dict, List

_models = importlib.import_module("parser.4_structure.models")
StructuredDocument = _models.StructuredDocument
HeadingElement = _models.HeadingElement
Section = _models.Section

logger = logging.getLogger(__name__)


class StructureEvalResult:
    """结构评估结果。"""
    def __init__(self):
        self.heading_count: int = 0
        self.level_1_count: int = 0
        self.level_2_count: int = 0
        self.level_3_count: int = 0
        self.preamble_element_count: int = 0
        self.avg_section_depth: float = 0.0
        self.heading_text_consistency: float = 0.0  # 标题文本来源一致性
        self.section_count: int = 0

    def to_dict(self) -> dict:
        return {
            "heading_count": self.heading_count,
            "level_1_count": self.level_1_count,
            "level_2_count": self.level_2_count,
            "level_3_count": self.level_3_count,
            "section_count": self.section_count,
            "preamble_element_count": self.preamble_element_count,
            "avg_section_depth": round(self.avg_section_depth, 2),
            "heading_text_consistency": round(self.heading_text_consistency, 4),
        }


def evaluate_structure(
    document: StructuredDocument,
    clean_text_map: Dict[str, str],
) -> StructureEvalResult:
    """评估结构恢复质量。

    Args:
        document: StructuredDocument 对象。
        clean_text_map: {element_id: cleaned_text} 映射表（来自 CleanDocument）。

    Returns:
        StructureEvalResult 对象。
    """
    result = StructureEvalResult()

    # ── 标题统计 ────────────────────────────────────────────
    result.heading_count = len(document.headings)
    result.level_1_count = sum(1 for h in document.headings if h.level == 1)
    result.level_2_count = sum(1 for h in document.headings if h.level == 2)
    result.level_3_count = sum(1 for h in document.headings if h.level == 3)

    # ── Section 统计 ────────────────────────────────────────
    sections_no_preamble = [s for s in document.sections if s.level > 0]
    result.section_count = len(sections_no_preamble)

    # 前言元素数量
    for s in document.sections:
        if s.level == 0:
            result.preamble_element_count = len(s.content_ids)

    # 平均章节深度
    if sections_no_preamble:
        result.avg_section_depth = sum(s.level for s in sections_no_preamble) / len(sections_no_preamble)

    # ── 标题文本一致性 ──────────────────────────────────────
    # 检查每个标题文本是否在原文中存在
    consistent = 0
    for h in document.headings:
        original_text = clean_text_map.get(h.source_element_id, "")
        if h.text in original_text or original_text in h.text:
            consistent += 1

    result.heading_text_consistency = (
        consistent / result.heading_count if result.heading_count > 0 else 0.0
    )

    logger.info(
        f"Structure Eval: {result.heading_count} headings, "
        f"{result.section_count} sections, "
        f"consistency={result.heading_text_consistency:.2%}"
    )

    return result
