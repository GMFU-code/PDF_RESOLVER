"""
4_structure/models.py — Stage 4 数据模型定义
=============================================

StructuredDocument 顶层容器，自包含 JSON（不依赖 clean_document.json）。

数据模型体系：
  StructuredDocument
    ├── elements:  List[CleanElement]   (完整拷贝)
    ├── headings:  List[HeadingElement] (标题索引)
    ├── sections:  List[Section]        (章节树)
    └── relations: List[Relation]       (图文/表文关联)

设计原则：
  - 不修改 CleanElement，只通过 source_element_id 引用
  - Section 树通过 section_id / parent_id / children 双向链接
  - Relation 描述任意两个元素之间的语义关系
  - 所有 ID 在单文档内唯一
"""

import importlib
from dataclasses import dataclass, field
from typing import List, Optional

# ── 动态导入 Stage 3 的 CleanElement 体系 ──────────────────────
# 模块名以数字开头，必须使用 importlib
_cleaner_mod = importlib.import_module("parser.3_cleaner.models")
CleanElement = _cleaner_mod.CleanElement
CleanTextElement = _cleaner_mod.CleanTextElement
CleanImageElement = _cleaner_mod.CleanImageElement
CleanTableElement = _cleaner_mod.CleanTableElement


# ====================================================================
# HeadingElement — 标题索引（不继承 CleanElement，采用引用关系）
# ====================================================================

@dataclass
class HeadingElement:
    """标题元素 — 指向一个 CleanElement，携带标题层级信息。

    字段:
      heading_id         标题唯一 ID (如 "hdg_001")
      text               标题文本
      level              标题层级 (1/2/3)
      confidence         评分模型置信度 (0.0 ~ 1.0)
      source_element_id  来源 CleanElement.element_id
      page_no            页码
      heading_score      HeadingScore 原始总分 (0~10，供调试和评估)
    """
    heading_id: str
    text: str
    level: int = 1
    confidence: float = 0.0
    source_element_id: str = ""
    page_no: int = 0
    heading_score: float = 0.0


# ====================================================================
# Section — 章节节点
# ====================================================================

@dataclass
class Section:
    """章节节点 — 章节树的组成单元。

    字段:
      section_id   章节唯一 ID (如 "sec_001")
      title        章节名称（取自 HeadingElement.text 或自动生成）
      level        层级 (0=前言/无标题区域, 1/2/3)
      parent_id    父章节 section_id（None 表示根节点）
      children     子章节 section_id 列表
      content_ids  本章节包含的 CleanElement.element_id 列表
      heading_id   关联的 HeadingElement.heading_id（可能为 None）
    """
    section_id: str
    title: str = ""
    level: int = 0
    parent_id: Optional[str] = None
    children: List[str] = field(default_factory=list)
    content_ids: List[str] = field(default_factory=list)
    heading_id: Optional[str] = None


# ====================================================================
# Relation — 元素间语义关系
# ====================================================================

RELATION_TYPE_IMAGE_CAPTION = "image_caption"
RELATION_TYPE_TABLE_CAPTION = "table_caption"
RELATION_TYPE_FIGURE = "figure"       # 图片→所属章节
RELATION_TYPE_TABLE_REF = "table_ref"  # 表格→所属章节


@dataclass
class Relation:
    """元素间语义关系。

    字段:
      relation_id   关系唯一 ID (如 "rel_001")
      source_id     源元素 element_id
      target_id     目标元素 element_id
      relation_type 关系类型枚举
      confidence    置信度 (0.0 ~ 1.0)
      metadata      额外信息（如 caption 文本）
    """
    relation_id: str
    source_id: str = ""
    target_id: str = ""
    relation_type: str = ""
    confidence: float = 0.0
    metadata: Optional[dict] = None


# ====================================================================
# StructuredDocument — 顶层容器
# ====================================================================

@dataclass
class StructuredDocument:
    """结构化文档 — Stage 4 的最终输出。

    自包含 JSON，所有元素完整拷贝。
    downstream（Stage 5 Chunker）只需读取此文件。

    字段:
      document_id   文档 ID（与 CleanDocument.document_id 一致）
      title         文档标题
      elements      完整 CleanElement 列表（全拷贝）
      headings      标题索引列表
      sections      章节树节点列表（平铺）
      relations     关系列表
    """
    document_id: str = ""
    title: str = ""
    elements: List[CleanElement] = field(default_factory=list)
    headings: List[HeadingElement] = field(default_factory=list)
    sections: List[Section] = field(default_factory=list)
    relations: List[Relation] = field(default_factory=list)


# ====================================================================
# HeadingResult — 标题检测中间结果（供内部传递）
# ====================================================================

@dataclass
class HeadingCandidate:
    """标题检测中间结果，在 Heading Detection 和 Level Correction 之间传递。"""
    element_id: str
    text: str
    page_no: int
    bbox: tuple
    font_size: float
    is_bold: bool
    font_name: str

    # 子分数
    font_score: float = 0.0
    number_score: float = 0.0
    spacing_score: float = 0.0
    length_score: float = 0.0
    position_score: float = 0.0
    heading_score: float = 0.0

    # 判定
    is_heading: bool = False
    is_candidate: bool = False
    detected_level: int = 0  # 候选层级
    heading_text: str = ""
