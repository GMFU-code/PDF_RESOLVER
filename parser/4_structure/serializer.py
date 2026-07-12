"""
4_structure/serializer.py — StructuredDocument 序列化
=====================================================

输出：
  - structured_document.json（自包含 JSON，供 Stage 5 Chunker 使用）
  - reconstructed_document.md（Markdown 重建文档，供人工检查）
"""

import importlib
import json
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional

_models = importlib.import_module("parser.4_structure.models")
StructuredDocument = _models.StructuredDocument
Section = _models.Section
HeadingElement = _models.HeadingElement
Relation = _models.Relation
CleanElement = _models.CleanElement
CleanTextElement = _models.CleanTextElement
CleanImageElement = _models.CleanImageElement
CleanTableElement = _models.CleanTableElement

logger = logging.getLogger(__name__)


# ====================================================================
# 序列化辅助
# ====================================================================

def _serialize_clean_element(elem: CleanElement) -> dict:
    """将 CleanElement 序列化为 dict。"""
    base = {
        "element_id": elem.element_id,
        "source_block_ids": list(elem.source_block_ids),
        "page_no": elem.page_no,
        "element_type": elem.element_type.value,
        "bbox": list(elem.bbox),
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


def _serialize_section(sec: Section) -> dict:
    return {
        "section_id": sec.section_id,
        "title": sec.title,
        "level": sec.level,
        "parent_id": sec.parent_id,
        "children": list(sec.children),
        "content_ids": list(sec.content_ids),
        "heading_id": sec.heading_id,
    }


def _serialize_heading(h: HeadingElement) -> dict:
    return {
        "heading_id": h.heading_id,
        "text": h.text,
        "level": h.level,
        "confidence": h.confidence,
        "source_element_id": h.source_element_id,
        "page_no": h.page_no,
        "heading_score": h.heading_score,
    }


def _serialize_relation(r: Relation) -> dict:
    return {
        "relation_id": r.relation_id,
        "source_id": r.source_id,
        "target_id": r.target_id,
        "relation_type": r.relation_type,
        "confidence": r.confidence,
        "metadata": r.metadata or {},
    }


def _document_to_dict(doc: StructuredDocument) -> dict:
    return {
        "document_id": doc.document_id,
        "title": doc.title,
        "elements": [_serialize_clean_element(e) for e in doc.elements],
        "headings": [_serialize_heading(h) for h in doc.headings],
        "sections": [_serialize_section(s) for s in doc.sections],
        "relations": [_serialize_relation(r) for r in doc.relations],
    }


# ====================================================================
# 公开接口
# ====================================================================

def save_structured_document(
    document: StructuredDocument,
    output_dir: Path,
) -> Path:
    """保存 structured_document.json。

    Args:
        document: StructuredDocument 对象。
        output_dir: 输出目录（通常为 data/<doc_id>/）。

    Returns:
        保存的文件路径。
    """
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = output_dir / "structured_document.json"

    data = _document_to_dict(document)
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

    logger.info(f"StructuredDocument saved: {output_path}")
    return output_path
