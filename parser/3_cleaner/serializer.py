"""
3_cleaner/serializer.py — CleanDocument 持久化
================================================

职责：
  - save_clean_document(document, output_dir) → JSON
  - load_clean_document(json_path) → CleanDocument

Stage 4（Structure）固定读取 clean_document.json。
"""

import json
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional

from .models import (
    CleanDocument,
    CleanElement,
    CleanTextElement,
    CleanImageElement,
    CleanTableElement,
    CleanElementType,
    CleanPageInfo,
)
from .utils import get_clean_json_path

logger = logging.getLogger(__name__)


# ── 序列化 ───────────────────────────────────────────────────────

def _element_to_dict(elem: CleanElement) -> dict:
    """将单个 CleanElement 序列化为 dict。"""
    base = {
        "element_id": elem.element_id,
        "source_block_ids": list(elem.source_block_ids),
        "page_no": elem.page_no,
        "element_type": elem.element_type.value,
        "bbox": list(elem.bbox) if isinstance(elem.bbox, tuple) else elem.bbox,
        "removed": elem.removed,
        "cleaning_log": list(elem.cleaning_log),
    }

    if isinstance(elem, CleanTextElement):
        base.update({
            "cleaned_text": elem.cleaned_text,
            "language": elem.language,
            "font_name": elem.font_name,
            "font_size": elem.font_size,
            "is_bold": elem.is_bold,
            "was_header": elem.was_header,
            "was_footer": elem.was_footer,
        })

    elif isinstance(elem, CleanImageElement):
        base.update({
            "image_id": elem.image_id,
            "width": elem.width,
            "height": elem.height,
            "image_path": elem.image_path,
        })

    elif isinstance(elem, CleanTableElement):
        base.update({
            "table_id": elem.table_id,
            "rows": elem.rows,
            "cols": elem.cols,
            "cleaned_cells": elem.cleaned_cells,
        })

    return base


def _page_info_to_dict(page: CleanPageInfo) -> dict:
    """将 CleanPageInfo 序列化为 dict。"""
    return {
        "page_id": page.page_id,
        "page_no": page.page_no,
        "width": page.width,
        "height": page.height,
        "bbox": list(page.bbox) if isinstance(page.bbox, tuple) else page.bbox,
        "reading_direction": page.reading_direction,
        "element_ids": list(page.element_ids),
        "element_count": page.element_count,
        "active_element_count": page.active_element_count,
        "removed_element_count": page.removed_element_count,
        "text_count": page.text_count,
        "image_count": page.image_count,
        "table_count": page.table_count,
        "char_count": page.char_count,
    }


def _document_to_dict(document: CleanDocument) -> dict:
    """将完整 CleanDocument 序列化为 dict。"""
    return {
        "document_id": document.document_id,
        "pages": [_page_info_to_dict(p) for p in document.pages],
        "elements": [_element_to_dict(e) for e in document.elements],
    }


# ── 反序列化 ─────────────────────────────────────────────────────

TYPE_MAP = {
    "text": CleanTextElement,
    "image": CleanImageElement,
    "table": CleanTableElement,
}


def _dict_to_element(data: dict) -> CleanElement:
    """从 dict 重建 CleanElement（及其子类）。"""
    elem_type = data.get("element_type", "text")
    cls = TYPE_MAP.get(elem_type)

    if cls is None:
        logger.warning(f"未知 element_type '{elem_type}'，按 text 处理")
        cls = CleanTextElement

    # 准备 kwargs — 只保留该子类 __init__ 接受的字段
    kwargs = {}
    for field_name in cls.__dataclass_fields__:
        if field_name == "element_type":
            # 枚举处理
            kwargs[field_name] = CleanElementType(elem_type)
        elif field_name == "bbox":
            val = data.get("bbox", [0.0, 0.0, 0.0, 0.0])
            kwargs[field_name] = tuple(val) if isinstance(val, (list, tuple)) else (0.0, 0.0, 0.0, 0.0)
        elif field_name == "source_block_ids":
            kwargs[field_name] = list(data.get("source_block_ids", []))
        elif field_name == "cleaning_log":
            kwargs[field_name] = list(data.get("cleaning_log", []))
        elif field_name == "cleaned_cells":
            kwargs[field_name] = list(data.get("cleaned_cells", []))
        elif field_name in data:
            kwargs[field_name] = data[field_name]
        # 忽略不在 data 中的字段（使用默认值）

    return cls(**kwargs)


def _dict_to_page_info(data: dict) -> CleanPageInfo:
    """从 dict 重建 CleanPageInfo。"""
    kwargs = {}
    for field_name in CleanPageInfo.__dataclass_fields__:
        if field_name == "bbox":
            val = data.get("bbox", [0.0, 0.0, 0.0, 0.0])
            kwargs[field_name] = tuple(val) if isinstance(val, (list, tuple)) else (0.0, 0.0, 0.0, 0.0)
        elif field_name == "element_ids":
            kwargs[field_name] = list(data.get("element_ids", []))
        elif field_name in data:
            kwargs[field_name] = data[field_name]
    return CleanPageInfo(**kwargs)


def _dict_to_document(data: dict) -> CleanDocument:
    """从 dict 重建完整 CleanDocument。"""
    doc = CleanDocument(
        document_id=data.get("document_id", ""),
        pages=[_dict_to_page_info(p) for p in data.get("pages", [])],
        elements=[_dict_to_element(e) for e in data.get("elements", [])],
    )
    return doc


# ── 公开接口 ─────────────────────────────────────────────────────

def save_clean_document(document: CleanDocument, output_dir: Optional[Path] = None) -> Path:
    """将 CleanDocument 保存为 JSON 文件。

    Args:
        document: CleanDocument 对象。
        output_dir: 输出目录（默认 data/<doc_id>/）。

    Returns:
        保存的文件路径。
    """
    output_dir = Path(output_dir) if output_dir else (
        Path("data") / document.document_id
    )
    output_dir.mkdir(parents=True, exist_ok=True)

    output_path = output_dir / "clean_document.json"
    data = _document_to_dict(document)

    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

    logger.info(f"CleanDocument 已保存: {output_path}")
    return output_path


def load_clean_document(json_path: Path) -> CleanDocument:
    """从 JSON 文件加载 CleanDocument。

    Args:
        json_path: JSON 文件路径。

    Returns:
        CleanDocument 对象。
    """
    json_path = Path(json_path)
    if not json_path.exists():
        raise FileNotFoundError(f"CleanDocument 文件不存在: {json_path}")

    with open(json_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    document = _dict_to_document(data)
    logger.info(f"CleanDocument 已加载: {json_path}")
    return document
