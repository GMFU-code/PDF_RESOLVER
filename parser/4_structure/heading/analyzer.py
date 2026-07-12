"""
4_structure/heading/analyzer.py — 标题层级修正
===============================================

实现设计文档 4.6 节描述的"三层策略"：
  1. 编号优先：从编号前缀推断层级
  2. 字体层级：无编号标题根据相对字号决定
  3. 上下文修正：堆叠标题前缀匹配 + 同页相邻层级递增

输入：HeadingCandidate[]（来自 detector）
输出：HeadingElement[]（层级已确定）
"""

import importlib
import logging
import re
from typing import List

# ── 动态导入 ───────────────────────────────────────────────
_detector = importlib.import_module("parser.4_structure.heading.detector")
LayoutStats = _detector.LayoutStats
_has_number_prefix = _detector._has_number_prefix
_count_number_segments = _detector._count_number_segments
RE_CHAPTER_CN = _detector.RE_CHAPTER_CN
RE_CHAPTER_MULTI = _detector.RE_CHAPTER_MULTI
FONT_RATIO_LOW = _detector.FONT_RATIO_LOW
FONT_RATIO_MED = _detector.FONT_RATIO_MED
FONT_RATIO_HIGH = _detector.FONT_RATIO_HIGH

_models = importlib.import_module("parser.4_structure.models")
HeadingElement = _models.HeadingElement
HeadingCandidate = _models.HeadingCandidate

logger = logging.getLogger(__name__)


# ====================================================================
# 第一优先级：编号推断
# ====================================================================

def _level_from_number(text: str) -> int:
    """从编号前缀推断标题层级。

    规则：
      "1 xxx"          → level 1
      "1.1 xxx"        → level 2
      "1.1.1 xxx"      → level 3
      "第一章"          → level 1
      "第二节"          → level 2
      "第三条"          → level 3
      无编号           → 0（不确定）

    Returns:
        int: 1/2/3（编号推断的层级），0（无编号或无法推断）。
    """
    # 中文章节
    m_cn = RE_CHAPTER_CN.match(text)
    if m_cn:
        chapter = m_cn.group()
        if "章" in chapter:
            return 1
        elif "节" in chapter:
            return 2
        elif "条" in chapter:
            return 3
        return 1

    # 数字编号
    m_multi = RE_CHAPTER_MULTI.match(text)
    if m_multi:
        segments = m_multi.group().count(".") + 1
        return min(segments, 3)  # 最多 3 级

    # 一级数字
    m_simple = re.match(r"^\d+\s+", text)
    if m_simple:
        return 1

    return 0


# ====================================================================
# 第二优先级：字体层级
# ====================================================================

def _level_from_font_ratio(font_size: float, body_font_size: float) -> int:
    """根据相对字号建议层级（仅用于无编号标题）。

    font_size / body_font_size:
      >= 1.8 → level 1
      1.4 ~ 1.8 → level 2
      1.2 ~ 1.4 → level 3
    """
    if body_font_size <= 0 or font_size <= 0:
        return 0
    ratio = font_size / body_font_size
    if ratio >= FONT_RATIO_HIGH:
        return 1
    elif ratio >= FONT_RATIO_MED:
        return 2
    elif ratio >= FONT_RATIO_LOW:
        return 3
    return 0


# ====================================================================
# 第三优先级：上下文修正
# ====================================================================

def _apply_context_correction(headings: List[dict]) -> None:
    """上下文修正。

    规则 1（堆叠标题前缀匹配）：
      如果相邻两个标题，后者的编号满足 "parent.number + '.'" 前缀：
        1.1 标题         (level 2)
        1.1.1 标题       (前缀 '1.1.' 匹配 1.1 + '.')
        → 强制 1.1.1 的 level = 1.1.level + 1

    规则 2（同页相邻层级递增）：
      不依赖编号，检测同一个页面内层级递增的特征。
    """
    for i in range(1, len(headings)):
        prev = headings[i - 1]
        curr = headings[i]

        # 规则 1：编号前缀匹配
        prev_text = prev.get("raw_text", "")
        curr_text = curr.get("raw_text", "")

        # 如果前一个标题有编号，后一个标题有更长的编号
        prev_has, prev_num = _has_number_prefix(prev_text)
        curr_has, curr_num = _has_number_prefix(curr_text)

        if prev_has and curr_has and len(curr_num) > len(prev_num):
            # 检查 curr_num 是否以 prev_num + "." 开头
            if curr_num.startswith(prev_num + "."):
                expected_level = prev.get("number_level", 0) + 1
                if 1 <= expected_level <= 3:
                    logger.debug(
                        f"Context correction: {curr.get('element_id','')} "
                        f"'{curr_text[:20]}' level {curr['level']} → {expected_level}"
                    )
                    curr["level"] = expected_level

        # 规则 2：同页内如果后一个标题字体小于前一个，且同页
        if (prev.get("page_no") == curr.get("page_no")
                and prev.get("level", 0) > 0
                and curr.get("level", 0) > 0):
            # 如果前一个标题字号更大，后一个层级应该更深
            if (prev.get("font_size", 0) > curr.get("font_size", 0)
                    and prev.get("level", 0) >= curr.get("level", 0)):
                curr["level"] = min(prev["level"] + 1, 3)
                logger.debug(
                    f"Context correction (font): {curr.get('element_id','')} "
                    f"→ level {curr['level']}"
                )


# ====================================================================
# 主入口：解析层级
# ====================================================================

def resolve_heading_levels(
    candidates: List[HeadingCandidate],
    layout_stats: LayoutStats,
    heading_threshold: float = 5.0,
) -> List[HeadingElement]:
    """确定标题层级，生成 HeadingElement 列表。

    流程：
      1. 筛选出 is_heading=True 或 is_candidate=True 的候选
      2. 第一优先级：编号推断
      3. 第二优先级：字体层级
      4. 第三优先级：上下文修正
      5. 生成 HeadingElement

    Args:
        candidates: 来自 detector 的评分结果。
        layout_stats: 布局统计。
        heading_threshold: 标题判定阈值（低于此值的保留但标记低置信度）。

    Returns:
        HeadingElement 列表，按阅读顺序排列。
    """
    # ── 筛选标题候选 ──────────────────────────────────────────
    heading_dicts = []
    for cand in candidates:
        # 双重保障：必须 is_heading/is_candidate + 分数达标 + 文本非空
        if not (cand.is_heading or cand.is_candidate):
            continue
        if cand.heading_score < heading_threshold:
            continue
        if not cand.text.strip():
            continue

        # 第一优先级：编号推断
        number_level = _level_from_number(cand.text)
        # 第二优先级：字体层级
        font_level = _level_from_font_ratio(cand.font_size, layout_stats.body_font_size)

        # 确定最终 level
        if number_level > 0:
            level = number_level
        elif font_level > 0:
            level = font_level
            level = min(font_level, 2)  # 无编号标题保守降一级
        else:
            level = 2  # 保守回退，避免大量误标为 L1

        heading_dicts.append({
            "element_id": cand.element_id,
            "raw_text": cand.text,
            "heading_text": cand.heading_text,
            "level": level,
            "number_level": number_level,
            "font_level": font_level,
            "font_size": cand.font_size,
            "page_no": cand.page_no,
            "heading_score": cand.heading_score,
            "is_definite": cand.is_heading,
        })

    # ── 第三优先级：上下文修正 ────────────────────────────────
    _apply_context_correction(heading_dicts)

    # ── 生成 HeadingElement ───────────────────────────────────
    heading_elements: List[HeadingElement] = []
    for idx, hd in enumerate(heading_dicts):
        conf = min(hd["heading_score"] / 10.0, 1.0)  # 归一化置信度
        he = HeadingElement(
            heading_id=f"hdg_{idx + 1:04d}",
            text=hd["heading_text"] or hd["raw_text"],
            level=hd["level"],
            confidence=conf,
            source_element_id=hd["element_id"],
            page_no=hd["page_no"],
            heading_score=hd["heading_score"],
        )
        heading_elements.append(he)

    logger.info(
        f"Heading Level Resolution: {len(heading_elements)} headings "
        f"(L1={sum(1 for h in heading_elements if h.level==1)}, "
        f"L2={sum(1 for h in heading_elements if h.level==2)}, "
        f"L3={sum(1 for h in heading_elements if h.level==3)})"
    )

    return heading_elements
