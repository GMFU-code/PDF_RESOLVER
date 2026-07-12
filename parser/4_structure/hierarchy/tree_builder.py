"""
4_structure/hierarchy/tree_builder.py — 章节树构建 + 内容归属
=============================================================

实现设计文档 4.7 / 4.8 节。

章节树构建（Stack 算法）：
  1. 按阅读顺序遍历元素
  2. 遇到标题 → 弹出栈直到找到父层级 → 压入新章节
  3. 非标题元素 → 归属到当前章节（栈顶）

边缘情况：
  - 第一个标题前的元素 → 归入前言伪章节（level=0）
  - 超出 3 级的标题 → 归入最近的父章节
  - removed=True 的元素 → 仍然分配章节（不下游生成 Markdown）
"""

import importlib
import logging
from typing import List

# ── 动态导入 ───────────────────────────────────────────────
_models = importlib.import_module("parser.4_structure.models")
CleanElement = _models.CleanElement
CleanTextElement = _models.CleanTextElement
HeadingElement = _models.HeadingElement
Section = _models.Section

logger = logging.getLogger(__name__)

# 前言伪章节 ID
PREAMBLE_SECTION_ID = "sec_preamble"


# ====================================================================
# 章节树构建
# ====================================================================

def build_section_tree(
    ordered_elements: List[CleanElement],
    headings: List[HeadingElement],
) -> List[Section]:
    """构建章节树 + 内容归属。

    流程：
      Step 1: 建立 heading 到 element 的查找映射
      Step 2: 初始化栈（放入前言章节）
      Step 3: 遍历有序元素，遇到标题就压栈/弹栈，非标题就归属
      Step 4: 构建 parent/children 双向链接
      Step 5: 平铺返回

    Args:
        ordered_elements: 已排序的元素列表。
        headings: 已解析层级的标题列表。

    Returns:
        平铺的 Section 列表（根节点在前）。
    """
    # ── Step 1: 构建映射 ──────────────────────────────────
    # element_id → HeadingElement
    elem_to_heading: dict = {h.source_element_id: h for h in headings}
    # heading_id → Section（稍后填充）
    heading_to_section: dict = {}
    # 存储所有 section
    sections: List[Section] = []

    # ── Step 2: 初始化前言章节 ─────────────────────────────
    preamble = Section(
        section_id=PREAMBLE_SECTION_ID,
        title="__前言__",
        level=0,
        parent_id=None,
        children=[],
        content_ids=[],
        heading_id=None,
    )
    sections.append(preamble)
    # 栈：存储 Section 对象
    stack = [preamble]

    section_counter = 1  # 用于生成 section_id

    # ── Step 3: 遍历有序元素 ───────────────────────────────
    for elem in ordered_elements:
        # 检查当前元素是否是标题
        heading = elem_to_heading.get(elem.element_id)
        if heading is not None:
            # ── 这是标题 → 弹栈 + 压栈 ──────────────────────
            heading_level = heading.level

            # 从栈顶弹出，直到栈顶章节的 level < heading_level
            while len(stack) > 1 and stack[-1].level >= heading_level:
                stack.pop()

            # 当前父章节是栈顶
            parent = stack[-1]

            # 创建新章节
            sec_id = f"sec_{section_counter:04d}"
            section_counter += 1
            new_section = Section(
                section_id=sec_id,
                title=heading.text,
                level=heading_level,
                parent_id=parent.section_id,
                children=[],
                content_ids=[elem.element_id],
                heading_id=heading.heading_id,
            )
            sections.append(new_section)
            parent.children.append(sec_id)
            stack.append(new_section)
            heading_to_section[heading.heading_id] = new_section

        else:
            # ── 非标题元素 → 归属到当前章节 ────────────────
            if stack:
                stack[-1].content_ids.append(elem.element_id)

    # ── Step 4: 构建 parent 对象引用 ─────────────────────────
    # （sections 已通过 section_id/parent_id/children 实现双向链接）
    # 不再需要额外操作

    # 统计
    section_count = len(sections) - 1  # 排除前言
    logger.info(
        f"Section Tree: {section_count} sections, "
        f"{sum(len(s.children) for s in sections)} total items"
    )

    return sections


# ====================================================================
# 辅助函数
# ====================================================================

def find_section_by_content_id(
    sections: List[Section],
    element_id: str,
) -> Section:
    """根据元素 ID 查找所属章节。

    Args:
        sections: Section 列表。
        element_id: 目标元素 ID。

    Returns:
        对应的 Section，未找到则返回前言章节。
    """
    for sec in sections:
        if element_id in sec.content_ids:
            return sec
    # 回退：返回前言
    for sec in sections:
        if sec.section_id == PREAMBLE_SECTION_ID:
            return sec
    return sections[0] if sections else None
