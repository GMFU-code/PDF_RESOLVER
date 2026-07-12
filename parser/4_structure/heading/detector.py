"""
4_structure/heading/detector.py — 标题检测评分模型
===================================================

实现 HeadingScore 评分模型（设计文档 4.5 节）：

  HeadingScore = FontScore + NumberScore + SpacingScore + LengthScore + PositionScore

总分范围 0~10，阈值：
  >= 7  确定标题
  5~7   候选标题（进入 Level Correction 上下文判断）
  < 5   正文
"""

import importlib
import logging
import re
from typing import List, Tuple

# ── 动态导入本包（4_structure）────────────────────────────
# 模块名含数字，必须用 importlib
_models = importlib.import_module("parser.4_structure.models")
HeadingCandidate = _models.HeadingCandidate
_order = importlib.import_module("parser.4_structure.ordering.element_order")
LayoutStats = _order.LayoutStats

# ── 动态导入 Stage 3 ──────────────────────────────────────
_cleaner = importlib.import_module("parser.3_cleaner.models")
CleanElement = _cleaner.CleanElement
CleanTextElement = _cleaner.CleanTextElement
CleanPageInfo = _cleaner.CleanPageInfo

logger = logging.getLogger(__name__)

# ── 评分阈值常量 ───────────────────────────────────────────
FONT_RATIO_LOW = 1.2       # ratio < 1.2 → 0
FONT_RATIO_MED = 1.4       # 1.2 ~ 1.4 → 1
FONT_RATIO_HIGH = 1.8      # 1.4 ~ 1.8 → 2 / > 1.8 → 3

SPACING_LOW = 1.5          # gap < 1.5× avg → 0
SPACING_HIGH = 3.0         # 1.5~3× → 1 / > 3× → 2

LENGTH_MIN = 5             # 最短标题字符数
LENGTH_MAX = 50            # 最长标题字符数

POSITION_TOP_RATIO = 0.15  # 页面顶部 15% 区域

HEADING_THRESHOLD_DEFINITE = 7.0   # 确定标题
HEADING_THRESHOLD_CANDIDATE = 5.0  # 候选标题

LIST_MIN_CONSECUTIVE = 3   # 连续 N 个列表项触发降级
LIST_FONT_SCORE_MAX = 1.0  # 列表项 FontScore 阈值


# ====================================================================
# 编号正则
# ====================================================================

# 一级章节: "1 xxx", "2 xxx" 等
RE_CHAPTER_TOP = re.compile(r"^\d+\s+")
# 多级章节: "1.1", "1.1.1" 等
RE_CHAPTER_MULTI = re.compile(r"^\d+(\.\d+)+")
# 中文章节: "第一章", "第二节", "第三条" 等
RE_CHAPTER_CN = re.compile(r"^第[一二三四五六七八九十\d]+[章节条]")


def _has_number_prefix(text: str) -> Tuple[bool, str]:
    """检查文本是否以章节编号开头，返回 (是否匹配, 匹配的编号)。"""
    if RE_CHAPTER_CN.match(text):
        return True, text.split("第", 1)[1].split("节")[0].split("章")[0].split("条")[0][:3]
    m = RE_CHAPTER_MULTI.match(text)
    if m:
        return True, m.group()
    m = RE_CHAPTER_TOP.match(text)
    if m:
        return True, m.group().strip()
    return False, ""


def _count_number_segments(number: str) -> int:
    """统计编号的层级数，如 '1' = 1, '1.1' = 2, '1.1.1' = 3。"""
    return number.count(".") + 1 if number else 0


# ====================================================================
# 子评分函数
# ====================================================================

def _calc_font_score(elem: CleanTextElement, body_font_size: float) -> float:
    """FontScore：基于相对基准字号 + 粗体加分。

    范围：0 ~ 4
    """
    if body_font_size <= 0 or elem.font_size <= 0:
        return 0.0

    ratio = elem.font_size / body_font_size

    if ratio < FONT_RATIO_LOW:
        score = 0.0
    elif ratio < FONT_RATIO_MED:
        score = 1.0
    elif ratio < FONT_RATIO_HIGH:
        score = 2.0
    else:
        score = 3.0

    if elem.is_bold:
        score += 1.0

    return min(score, 4.0)


def _calc_number_score(text: str, body_font_size: float, font_size: float) -> float:
    """NumberScore：编号匹配。

    规则：
      - 匹配到章节编号 → +3
      - 列表误判防护在 _apply_list_protection 中处理

    范围：0 ~ 3
    """
    has_num, _ = _has_number_prefix(text)
    return 3.0 if has_num else 0.0


def _calc_spacing_score(
    elem: CleanElement,
    ordered_elements: List[CleanElement],
    index: int,
    avg_body_gap: float,
) -> float:
    """SpacingScore：通过前后间距判断标题可能性。

    范围：0 ~ 2
    """
    if avg_body_gap <= 0:
        return 0.0

    # 计算前间距
    gap_before = 0.0
    if index > 0:
        prev = ordered_elements[index - 1]
        if prev.page_no == elem.page_no:  # 同页
            gap_before = elem.bbox[1] - prev.bbox[3]

    # 计算后间距
    gap_after = 0.0
    if index < len(ordered_elements) - 1:
        nxt = ordered_elements[index + 1]
        if nxt.page_no == elem.page_no:  # 同页
            gap_after = nxt.bbox[1] - elem.bbox[3]

    # 取较大值作为 spacing 特征
    max_gap = max(gap_before, gap_after)
    ratio = max_gap / avg_body_gap

    if ratio < SPACING_LOW:
        return 0.0
    elif ratio < SPACING_HIGH:
        return 1.0
    else:
        return 2.0


def _calc_length_score(text: str) -> float:
    """LengthScore：标题通常 5~50 字符。

    范围：0 ~ 1
    """
    length = len(text)
    if LENGTH_MIN <= length <= LENGTH_MAX:
        return 1.0
    return 0.0


def _calc_position_score(
    elem: CleanElement,
    page_height: float,
    was_header: bool,
) -> float:
    """PositionScore：页面顶部区域加分。

    范围：0 ~ 1
    """
    if was_header:
        return 0.0
    if page_height > 0 and elem.bbox[1] < page_height * POSITION_TOP_RATIO:
        return 1.0
    return 0.0


# ====================================================================
# 列表误判防护
# ====================================================================

def _apply_list_protection(candidates: List[HeadingCandidate]) -> None:
    """列表误判防护。

    检测连续 ≥3 个元素同时满足：
      - NumberScore >= 3（匹配了 ^\\d+\\s+）
      - FontScore <= 1（字号接近正文）
      - 但 NOT 多级编号（不匹配 ^\\d+\\.\\d+）

    满足条件 → 这些元素的 NumberScore 降为 0。
    """
    n = len(candidates)
    i = 0
    while i < n:
        # 查找连续块
        start = i
        while i < n and _is_list_like(candidates[i]):
            i += 1
        if i - start >= LIST_MIN_CONSECUTIVE:
            # 降级这个块
            for j in range(start, i):
                candidates[j].number_score = 0.0
                candidates[j].heading_score = (
                    candidates[j].font_score
                    + candidates[j].number_score
                    + candidates[j].spacing_score
                    + candidates[j].length_score
                    + candidates[j].position_score
                )
                logger.debug(
                    f"List protection降级: {candidates[j].element_id} "
                    f"'{candidates[j].text[:30]}'"
                )
        else:
            i += 1


def _is_list_like(cand: HeadingCandidate) -> bool:
    """判断一个候选元素是否表现为列表项特征。"""
    return (
        cand.number_score >= 3.0
        and cand.font_score <= LIST_FONT_SCORE_MAX
        # 排除多级编号（1.1, 1.1.1 等肯定是标题不是列表）
        and not bool(RE_CHAPTER_MULTI.match(cand.text.strip()))
    )


# ====================================================================
# 主检测函数
# ====================================================================

def detect_headings(
    ordered_elements: List[CleanElement],
    layout_stats: LayoutStats,
    pages: List[CleanPageInfo],
) -> List[HeadingCandidate]:
    """对已排序的元素序列执行标题检测。

    Args:
        ordered_elements: 经过过滤 + 排序的元素列表。
        layout_stats: 布局统计信息。
        pages: CleanDocument.pages（用于页面高度查询）。

    Returns:
        HeadingCandidate 列表，包含每个元素的评分结果和是否标题的判断。
    """
    page_height_map = {p.page_no: p.height for p in pages}

    # ── 第一步：计算每个元素的评分 ──────────────────────────────
    candidates: List[HeadingCandidate] = []
    for idx, elem in enumerate(ordered_elements):
        # 只处理文本元素
        if not isinstance(elem, CleanTextElement):
            candidates.append(HeadingCandidate(
                element_id=elem.element_id,
                text="",
                page_no=elem.page_no,
                bbox=elem.bbox,
                font_size=0.0,
                is_bold=False,
                font_name="",
            ))
            continue

        text = elem.cleaned_text.strip()
        page_height = page_height_map.get(elem.page_no, 0.0)

        # 计算各子分数
        fs = _calc_font_score(elem, layout_stats.body_font_size)
        ns = _calc_number_score(text, layout_stats.body_font_size, elem.font_size)
        ss = _calc_spacing_score(elem, ordered_elements, idx, layout_stats.avg_body_gap)
        ls = _calc_length_score(text)
        ps = _calc_position_score(elem, page_height, elem.was_header)

        total = fs + ns + ss + ls + ps

        cand = HeadingCandidate(
            element_id=elem.element_id,
            text=text,
            page_no=elem.page_no,
            bbox=elem.bbox,
            font_size=elem.font_size,
            is_bold=elem.is_bold,
            font_name=elem.font_name,
            font_score=fs,
            number_score=ns,
            spacing_score=ss,
            length_score=ls,
            position_score=ps,
            heading_score=total,
            is_heading=(total >= HEADING_THRESHOLD_DEFINITE),
            is_candidate=(HEADING_THRESHOLD_CANDIDATE <= total < HEADING_THRESHOLD_DEFINITE),
        )
        candidates.append(cand)

    # ── 第二步：列表误判防护 ──────────────────────────────────
    _apply_list_protection(candidates)

    # ── 第三步：无编号标题处理 ─────────────────────────────────
    _apply_unnumbered_heading_rules(candidates)

    # ── 第四步：提取 heading_text（去掉编号前缀）───────────────
    for cand in candidates:
        if cand.is_heading or cand.is_candidate:
            cand.heading_text = _extract_heading_text(cand.text)

    # 统计
    definite = sum(1 for c in candidates if c.is_heading)
    candidate_count = sum(1 for c in candidates if c.is_candidate)
    logger.info(
        f"Heading Detection: {len(candidates)} elements, "
        f"{definite} definite, {candidate_count} candidates"
    )

    return candidates


def _apply_unnumbered_heading_rules(candidates: List[HeadingCandidate]) -> None:
    """无编号标题处理。

    对 NumberScore=0 但 FontScore>=3、SpacingScore>=1、LengthScore>=1 的元素，
    提升为候选标题。
    """
    for cand in candidates:
        if cand.number_score > 0:
            continue
        if (cand.font_score >= 3.0
                and cand.spacing_score >= 1.0
                and cand.length_score >= 1.0):
            cand.is_candidate = True
            cand.heading_score = max(cand.heading_score, HEADING_THRESHOLD_CANDIDATE)
            logger.debug(f"Unnumbered heading: '{cand.text[:30]}' → candidate")


def _extract_heading_text(text: str) -> str:
    """从标题文本中去除编号前缀，保留纯标题文字。

    例：
      "1 公差基础" → "公差基础"
      "1.1 尺寸公差" → "尺寸公差"
      "第一章 概述" → "概述"
      "目录" → "目录"（无编号）
    """
    # 尝试匹配 "第X章 XXX" → "XXX"
    m = re.match(r"^第[一二三四五六七八九十\d]+[章节条]\s*", text)
    if m:
        return text[m.end():].strip()

    # 尝试匹配 "1 xxx" → "xxx"
    m = re.match(r"^\d+(\.\d+)*\s+", text)
    if m:
        return text[m.end():].strip()

    return text.strip()
