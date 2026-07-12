"""
3_cleaner/models.py — 第三步数据模型定义
========================================

CleanElement 继承体系（与 Element 平行）：
  CleanElement (base)
  ├── CleanTextElement
  ├── CleanImageElement
  └── CleanTableElement

CleanDocument — 顶层容器
CleanPageInfo — 页面级清洗后信息
CleanerResult — Cleaner 执行结果

设计原则：
  - 不修改 ParsedDocument，只创建 CleanDocument
  - source_block_ids: List[str] 记录来源（支持 Split/Merge 场景）
  - removed=True 表示软删除，不真正删除元素
  - cleaning_log 记录每个 Cleaner 的操作标签
"""

from dataclasses import dataclass, field
from enum import Enum
from typing import List, Optional


# ====================================================================
# CleanElement 基类
# ====================================================================

class CleanElementType(Enum):
    """清洗后元素类型枚举。"""
    TEXT = "text"
    IMAGE = "image"
    TABLE = "table"


@dataclass
class CleanElement:
    """CleanElement 基类 — 清洗后的统一数据抽象层。

    与原始 Element 通过 source_block_ids 保持关联。
    """
    element_id: str                               # clean_<block_id> 或 clean_<block_id>_<seq>
    source_block_ids: List[str] = field(default_factory=list)  # 来源 BlockInfo 的 block_id 列表
    page_no: int = 0
    element_type: CleanElementType = CleanElementType.TEXT
    bbox: tuple = (0.0, 0.0, 0.0, 0.0)           # (x0, y0, x1, y1)
    removed: bool = False                         # True = 软删除
    cleaning_log: List[str] = field(default_factory=list)  # 操作记录，如 ["remove_header", "normalize_space"]


# ====================================================================
# CleanTextElement
# ====================================================================

@dataclass
class CleanTextElement(CleanElement):
    """清洗后的文本元素。

    新增字体字段 (2026-07-12):
      font_name  — 第一个 span 的字体名称（供 Stage 4 标题检测使用）
      font_size  — 第一个 span 的字号（pt）
      is_bold    — 第一个 span 是否粗体
    """
    cleaned_text: str = ""                        # 清洗后文本
    language: str = ""                            # 语言
    font_name: str = ""                           # 主要字体名称（第一个 span）
    font_size: float = 0.0                       # 字体大小（pt）
    is_bold: bool = False                         # 是否粗体
    was_header: bool = False                      # Cleaner 检测为页眉
    was_footer: bool = False                      # Cleaner 检测为页脚
    element_type: CleanElementType = CleanElementType.TEXT


# ====================================================================
# CleanImageElement
# ====================================================================

@dataclass
class CleanImageElement(CleanElement):
    """清洗后的图片元素。"""
    image_id: str = ""
    width: float = 0.0
    height: float = 0.0
    image_path: Optional[str] = None
    element_type: CleanElementType = CleanElementType.IMAGE


# ====================================================================
# CleanTableElement
# ====================================================================

@dataclass
class CleanTableElement(CleanElement):
    """清洗后的表格元素。"""
    table_id: str = ""
    rows: int = 0
    cols: int = 0
    cleaned_cells: List[List[str]] = field(default_factory=list)  # 清洗后的单元格
    element_type: CleanElementType = CleanElementType.TABLE


# ====================================================================
# CleanPageInfo
# ====================================================================

@dataclass
class CleanPageInfo:
    """清洗后的页面信息 — 统计全部重新计算。"""
    page_id: str                                  # page_{p:03d}
    page_no: int                                  # 页码 (1-based)
    width: float = 0.0
    height: float = 0.0
    bbox: tuple = (0.0, 0.0, 0.0, 0.0)
    reading_direction: str = "ltr"
    element_ids: List[str] = field(default_factory=list)       # 本页所有 CleanElement ID
    element_count: int = 0                                      # 全部元素数（含 removed）
    active_element_count: int = 0                               # 有效元素数（removed=False）
    removed_element_count: int = 0                              # 已删除元素数（removed=True）
    text_count: int = 0                                         # 文本元素数
    image_count: int = 0                                        # 图片元素数
    table_count: int = 0                                        # 表格元素数
    char_count: int = 0                                         # 有效文本总字符数（removed 不计入）


# ====================================================================
# CleanDocument
# ====================================================================

@dataclass
class CleanDocument:
    """清洗后的完整文档对象 — Stage 4 的唯一输入。"""
    document_id: str                              # 文档唯一 ID
    pages: List[CleanPageInfo] = field(default_factory=list)
    elements: List[CleanElement] = field(default_factory=list)  # 全局平铺索引


# ====================================================================
# CleanerResult
# ====================================================================

@dataclass
class CleanerResult:
    """Cleaner 执行结果 — 用于 Pipeline 错误追踪。"""
    success: bool = True
    cleaner: str = ""                             # 如 "HeaderFooterCleaner"
    processed_count: int = 0
    error: Optional[str] = None
