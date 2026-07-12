"""
4_structure/renderer/markdown_renderer.py — Markdown 重建
=========================================================

从 StructuredDocument 生成可人工检查的 Markdown 文档。
"""

import importlib
import logging
from pathlib import Path
from typing import Dict, List, Optional

_models = importlib.import_module("parser.4_structure.models")
StructuredDocument = _models.StructuredDocument
CleanElement = _models.CleanElement
CleanTextElement = _models.CleanTextElement
CleanImageElement = _models.CleanImageElement
CleanTableElement = _models.CleanTableElement
HeadingElement = _models.HeadingElement
Section = _models.Section
Relation = _models.Relation

logger = logging.getLogger(__name__)


def render_markdown(
    document: StructuredDocument,
    ordered_elements: List[CleanElement],
) -> str:
    """生成 Markdown 重建文档。

    Args:
        document: StructuredDocument 对象。
        ordered_elements: 已排序的元素列表（用于遍历）。

    Returns:
        Markdown 文本。
    """
    # ── 构建索引 ────────────────────────────────────────────
    # element_id → HeadingElement
    elem_to_heading: Dict[str, HeadingElement] = {
        h.source_element_id: h for h in document.headings
    }
    # element_id → caption text（来自 relations）
    caption_map: Dict[str, str] = _build_caption_map(document.relations)

    lines: List[str] = []

    # 文档标题
    if document.title:
        lines.append(f"# {document.title}")
        lines.append("")

    # ── 遍历有序元素 ────────────────────────────────────────
    for elem in ordered_elements:
        if elem.removed:
            continue  # 软删除的元素不输出

        heading = elem_to_heading.get(elem.element_id)

        if heading is not None:
            # ── 标题 ──────────────────────────────────────────
            prefix = "#" * min(heading.level, 6)
            lines.append(f"{prefix} {heading.text}")
            lines.append("")

        elif isinstance(elem, CleanTextElement):
            # ── 正文文本 ──────────────────────────────────────
            text = elem.cleaned_text.strip()
            if text:
                lines.append(text)
                lines.append("")

        elif isinstance(elem, CleanImageElement):
            # ── 图片占位 ─────────────────────────────────────
            caption = caption_map.get(elem.element_id, "")
            caption_line = f"       caption: {caption}" if caption else ""
            img_path = elem.image_path or ""
            lines.append("[Image]")
            lines.append(f"       id: {elem.image_id or elem.element_id}")
            if caption_line:
                lines.append(caption_line)
            lines.append(f"       page: {elem.page_no}")
            if img_path:
                lines.append(f"       path: {img_path}")
            lines.append("")

        elif isinstance(elem, CleanTableElement):
            # ── 表格 ─────────────────────────────────────────
            caption = caption_map.get(elem.element_id, "")
            if caption:
                lines.append(f"*{caption}*")
                lines.append("")
            lines.extend(_render_table_md(elem))
            lines.append("")

    return "\n".join(lines)


def _build_caption_map(relations: List[Relation]) -> Dict[str, str]:
    """构建 {element_id → caption_text} 映射。

    从 Relation 中提取 source_id（Image/Table）→ caption。
    """
    caption_map: Dict[str, str] = {}
    for rel in relations:
        if rel.metadata and "caption" in rel.metadata:
            caption_map[rel.source_id] = rel.metadata["caption"]
    return caption_map


def _render_table_md(elem: CleanTableElement) -> List[str]:
    """将表格渲染为 Markdown 表格格式。

    注意：如果表格没有 cleaned_cells，仅输出占位信息。
    """
    lines: List[str] = []

    if not elem.cleaned_cells or elem.rows == 0:
        lines.append(f"[Table: {elem.table_id or elem.element_id}]")
        lines.append(f"       rows={elem.rows}, cols={elem.cols}")
        return lines

    # 表头
    header = _render_table_row(elem.cleaned_cells[0], elem.cols)
    lines.append(header)
    # 分隔行
    sep = "|" + "---|" * elem.cols
    lines.append(sep)
    # 数据行
    for row in elem.cleaned_cells[1:]:
        lines.append(_render_table_row(row, elem.cols))

    return lines


def _render_table_row(row: List[str], cols: int) -> str:
    """将一行单元格渲染为 Markdown 表格行。"""
    cells = []
    for i in range(min(len(row), cols)):
        cell = row[i].replace("\n", " ").replace("|", "\\|").strip()
        cells.append(f" {cell} ")
    # 补足缺失列
    while len(cells) < cols:
        cells.append(" ")
    return "|" + "|".join(cells) + "|"


# ====================================================================
# 文件输出
# ====================================================================

def save_markdown(
    document: StructuredDocument,
    ordered_elements: List[CleanElement],
    output_dir: Path,
) -> Path:
    """保存 reconstructed_document.md。

    Args:
        document: StructuredDocument 对象。
        ordered_elements: 已排序的元素列表。
        output_dir: 输出目录。

    Returns:
        保存的文件路径。
    """
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = output_dir / "reconstructed_document.md"

    md_text = render_markdown(document, ordered_elements)
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(md_text)

    logger.info(f"Markdown saved: {output_path}")
    return output_path
