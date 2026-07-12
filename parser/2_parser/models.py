"""
2_parser/models.py — 数据模型定义
====================================

定义第二步所有数据结构：
  - SpanInfo, BlockInfo, PageInfo
  - Element (基类) / TextElement / ImageElement / TableElement
  - ParsedDocument (顶层容器)

设计约定:
  - BlockInfo 是 PyMuPDF 原始 block 的 1:1 映射（Fact Layer）
  - Element 是语义抽象层（Semantic Layer），与 BlockInfo 1:1 关联
  - PageInfo 只保存 block_ids 索引，不冗余存储完整 BlockInfo
"""

import importlib
from dataclasses import dataclass, field
from enum import Enum
from typing import Optional, List, Tuple, Dict, Any

# ── 从 Stage 0 导入 DocumentInfo ──────────────────────────────────
# parser/0_document.py 以数字开头，需用 importlib
_doc_mod = importlib.import_module("parser.0_document")
DocumentInfo = _doc_mod.DocumentInfo


# ====================================================================
# 字体/跨度信息 (Span Level)
# ====================================================================

@dataclass
class SpanInfo:
    """字体跨度信息 — PyMuPDF 的 span 级数据。"""
    text: str                                        # 文本内容
    font_name: str = ""                              # 字体名称
    font_size: float = 0.0                          # 字号
    font_flags: int = 0                              # 字体标志（bold/italic 等）
    color: int = 0                                   # 颜色值
    bbox: Tuple[float, float, float, float] = (0.0, 0.0, 0.0, 0.0)  # (x0,y0,x1,y1)


# ====================================================================
# 块信息 (Block Level) — Fact Layer
# ====================================================================

class BlockType(Enum):
    """块类型，对应 PyMuPDF block['type']。"""
    TEXT = 0
    IMAGE = 1
    TABLE = 2  # 由 table_parser 检测后标记


@dataclass
class BlockInfo:
    """块信息 — 解析器输出的"事实层"，不修改、不推断、不丢失。"""
    block_id: str                                    # page_{p:03d}_block_{b:03d}
    page_no: int                                     # 页码 (1-based)
    block_type: BlockType                            # TEXT / IMAGE / TABLE
    bbox: Tuple[float, float, float, float]          # (x0,y0,x1,y1)
    reading_order: int = 0                           # 页内阅读顺序 (0-based)
    text: str = ""                                   # 文本内容（块拼接）
    line_count: int = 0                              # 行数
    span_count: int = 0                              # span 数
    spans: List[SpanInfo] = field(default_factory=list)  # span 列表
    image_id: Optional[str] = None                   # 关联图片 ID（image block）
    table_id: Optional[str] = None                   # 关联表格 ID（table block）
    raw_block: Dict[str, Any] = field(default_factory=dict)  # PyMuPDF 原始 dict


# ====================================================================
# 页面信息 (Page Level)
# ====================================================================

class ReadingDirection(Enum):
    """阅读方向枚举。"""
    LTR = "ltr"      # Left To Right（默认）
    RTL = "rtl"      # Right To Left
    TTB = "ttb"      # Top To Bottom
    BTT = "btt"      # Bottom To Top


@dataclass
class PageInfo:
    """页面级信息。"""
    page_id: str                                     # page_{p:03d}
    page_no: int                                     # 页码 (1-based)
    width: float = 0.0                              # 页面宽度 (pt)
    height: float = 0.0                             # 页面高度 (pt)
    bbox: Tuple[float, float, float, float] = (0.0, 0.0, 0.0, 0.0)
    reading_direction: ReadingDirection = ReadingDirection.LTR
    block_count: int = 0                             # 总 block 数
    text_block_count: int = 0                        # 文本 block 数
    image_count: int = 0                             # 图片 block 数
    table_count: int = 0                             # 表格 block 数
    char_count: int = 0                              # 字符总数
    block_ids: List[str] = field(default_factory=list)  # 本页 block ID 列表


# ====================================================================
# 元素信息 (Semantic Layer) — 供后续阶段使用
# ====================================================================

class ElementType(Enum):
    """元素类型枚举。"""
    TEXT = "text"
    IMAGE = "image"
    TABLE = "table"


@dataclass
class Element:
    """元素基类 — 系统统一数据抽象层（Semantic Layer）。

    与 BlockInfo 通过 block_id 保持 1:1 关联。
    具体数据放在子类中。
    """
    element_id: str                                  # 与 block_id 一致（1:1）
    block_id: str                                    # 关联的 BlockInfo
    page_no: int
    element_type: ElementType
    bbox: Tuple[float, float, float, float]


@dataclass
class TextElement(Element):
    """文本元素。"""
    text: str = ""
    language: str = ""
    is_title: bool = False
    is_header: bool = False
    is_footer: bool = False


@dataclass
class ImageElement(Element):
    """图片元素 — 第二步只建立 Image Object，不 OCR / Caption。"""
    image_id: str = ""
    width: float = 0.0
    height: float = 0.0
    image_path: Optional[str] = None


@dataclass
class TableElement(Element):
    """表格元素 — 第二步只做定位 + 原始单元格提取。"""
    table_id: str = ""
    rows: int = 0
    cols: int = 0
    cells: List[List[str]] = field(default_factory=list)  # 原始单元格内容


# ====================================================================
# 顶层容器
# ====================================================================

@dataclass
class ParsedDocument:
    """解析后的完整文档对象（DOM）。"""
    document_info: Optional[DocumentInfo] = None     # Stage 0 输出
    pages: List[PageInfo] = field(default_factory=list)
    blocks: List[BlockInfo] = field(default_factory=list)    # 全局平铺索引
    elements: List[Element] = field(default_factory=list)    # 全局平铺索引
