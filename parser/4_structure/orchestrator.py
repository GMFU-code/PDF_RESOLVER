"""
4_structure/orchestrator.py — Stage 4 管线编排
===============================================

执行 11 步管线，将 CleanDocument 转换为 StructuredDocument + Markdown + 评估报告。

执行顺序（与设计文档 4.1 节一致）：
  1.  Element Filtering（预处理）
  2.  Element Ordering（排序）
  3.  Global Layout Statistics
  4.  Heading Detection（评分模型）
  5.  Heading Level Correction
  6.  Section Tree Builder
  7.  Content Assignment（归属章节）
  8.  Image/Table Relation（关联）
  9.  StructuredDocument 生成
  10. Markdown Renderer
  11. Evaluation
"""

import importlib
import json
import logging
from pathlib import Path
from typing import Dict, List, Optional, Tuple

# ── 动态导入各子模块 ───────────────────────────────────────
_order = importlib.import_module("parser.4_structure.ordering.element_order")
filter_elements = _order.filter_elements
order_elements = _order.order_elements
compute_layout_stats = _order.compute_layout_stats
LayoutStats = _order.LayoutStats

_detector = importlib.import_module("parser.4_structure.heading.detector")
detect_headings = _detector.detect_headings

_analyzer = importlib.import_module("parser.4_structure.heading.analyzer")
resolve_heading_levels = _analyzer.resolve_heading_levels

_tree = importlib.import_module("parser.4_structure.hierarchy.tree_builder")
build_section_tree = _tree.build_section_tree

_img_rel = importlib.import_module("parser.4_structure.relation.image_relation")
build_image_relations = _img_rel.build_image_relations
_tab_rel = importlib.import_module("parser.4_structure.relation.table_relation")
build_table_relations = _tab_rel.build_table_relations

_serializer = importlib.import_module("parser.4_structure.serializer")
save_structured_document = _serializer.save_structured_document

_renderer = importlib.import_module("parser.4_structure.renderer.markdown_renderer")
render_markdown = _renderer.render_markdown
save_markdown = _renderer.save_markdown

_eval_content = importlib.import_module("parser.4_structure.evaluator.content_eval")
evaluate_content = _eval_content.evaluate_content
_eval_structure = importlib.import_module("parser.4_structure.evaluator.structure_eval")
evaluate_structure = _eval_structure.evaluate_structure

# ── Stage 3 ──────────────────────────────────────────────────
_cleaner = importlib.import_module("parser.3_cleaner.models")
CleanDocument = _cleaner.CleanDocument
CleanElement = _cleaner.CleanElement
CleanTextElement = _cleaner.CleanTextElement
CleanPageInfo = _cleaner.CleanPageInfo

# ── 本包模型 ────────────────────────────────────────────────
_models = importlib.import_module("parser.4_structure.models")
StructuredDocument = _models.StructuredDocument

logger = logging.getLogger(__name__)


def run_structure_pipeline(
    clean_document: CleanDocument,
    output_dir: Optional[Path] = None,
) -> Tuple[StructuredDocument, str, dict]:
    """执行 Stage 4 完整管线。

    Args:
        clean_document: Stage 3 输出的 CleanDocument 对象。
        output_dir: 输出目录（默认 data/<doc_id>/）。

    Returns:
        (structured_doc, markdown_text, eval_report) 三元组。
    """
    logger.info("=" * 60)
    logger.info("Stage 4: Structure Recovery — 开始")
    logger.info("=" * 60)

    doc_id = clean_document.document_id
    if output_dir is None:
        output_dir = Path("data") / doc_id

    # ═══════════════════════════════════════════════════════════
    # Step 1: Element Filtering
    # ═══════════════════════════════════════════════════════════
    logger.info("[1/11] Element Filtering")
    valid_elements, excluded_ids = filter_elements(clean_document)

    # ═══════════════════════════════════════════════════════════
    # Step 2: Element Ordering
    # ═══════════════════════════════════════════════════════════
    logger.info("[2/11] Element Ordering")
    ordered_elements = order_elements(valid_elements)

    # ═══════════════════════════════════════════════════════════
    # Step 3: Global Layout Statistics
    # ═══════════════════════════════════════════════════════════
    logger.info("[3/11] Global Layout Statistics")
    layout_stats = compute_layout_stats(ordered_elements)

    # ═══════════════════════════════════════════════════════════
    # Step 4: Heading Detection
    # ═══════════════════════════════════════════════════════════
    logger.info("[4/11] Heading Detection")
    heading_candidates = detect_headings(
        ordered_elements=ordered_elements,
        layout_stats=layout_stats,
        pages=clean_document.pages,
    )

    # ═══════════════════════════════════════════════════════════
    # Step 5: Heading Level Correction
    # ═══════════════════════════════════════════════════════════
    logger.info("[5/11] Heading Level Correction")
    heading_elements = resolve_heading_levels(
        candidates=heading_candidates,
        layout_stats=layout_stats,
    )

    # ═══════════════════════════════════════════════════════════
    # Step 6-7: Section Tree Builder + Content Assignment
    # ═══════════════════════════════════════════════════════════
    logger.info("[6-7/11] Section Tree + Content Assignment")
    sections = build_section_tree(
        ordered_elements=ordered_elements,
        headings=heading_elements,
    )

    # ═══════════════════════════════════════════════════════════
    # Step 8: Image/Table Relation
    # ═══════════════════════════════════════════════════════════
    logger.info("[8/11] Image/Table Relation")
    image_relations = build_image_relations(ordered_elements)
    table_relations = build_table_relations(ordered_elements)
    all_relations = image_relations + table_relations

    # ═══════════════════════════════════════════════════════════
    # Step 9: StructuredDocument 生成
    # ═══════════════════════════════════════════════════════════
    logger.info("[9/11] StructuredDocument 生成")
    # 使用原始元素列表（包含 removed 元素，满足自包含要求）
    all_clean_elements = clean_document.elements

    structured_doc = StructuredDocument(
        document_id=doc_id,
        title="",
        elements=list(all_clean_elements),
        headings=heading_elements,
        sections=sections,
        relations=all_relations,
    )

    # 保存 JSON
    save_structured_document(structured_doc, output_dir)

    # ═══════════════════════════════════════════════════════════
    # Step 10: Markdown Renderer
    # ═══════════════════════════════════════════════════════════
    logger.info("[10/11] Markdown Renderer")
    markdown_text = render_markdown(structured_doc, ordered_elements)
    save_markdown(structured_doc, ordered_elements, output_dir)

    # ═══════════════════════════════════════════════════════════
    # Step 11: Evaluation
    # ═══════════════════════════════════════════════════════════
    logger.info("[11/11] Evaluation")

    # 构建 text_map 供 structure_eval 使用
    text_map: Dict[str, str] = {}
    for e in clean_document.elements:
        if isinstance(e, CleanTextElement):
            text_map[e.element_id] = e.cleaned_text

    content_result = evaluate_content(
        clean_elements=clean_document.elements,
        document=structured_doc,
        markdown_text=markdown_text,
    )
    structure_result = evaluate_structure(
        document=structured_doc,
        clean_text_map=text_map,
    )

    eval_report = {
        "document_id": doc_id,
        "content": content_result.to_dict(),
        "structure": structure_result.to_dict(),
        "layout_stats": {
            "body_font_size": layout_stats.body_font_size,
            "avg_body_gap": layout_stats.avg_body_gap,
            "valid_element_count": layout_stats.valid_count,
        },
        "excluded_element_count": len(excluded_ids),
    }

    # 保存评估报告
    eval_path = output_dir / "evaluation_report.json"
    with open(eval_path, "w", encoding="utf-8") as f:
        json.dump(eval_report, f, ensure_ascii=False, indent=2)
    logger.info(f"Evaluation report saved: {eval_path}")

    # ── 完成 ────────────────────────────────────────────────
    logger.info("=" * 60)
    logger.info(f"Stage 4 完成")
    logger.info(f"  doc_id: {doc_id}")
    logger.info(f"  headings: {len(heading_elements)}")
    logger.info(f"  sections: {len([s for s in sections if s.level > 0])}")
    logger.info(f"  relations: {len(all_relations)}")
    logger.info("=" * 60)

    return structured_doc, markdown_text, eval_report
