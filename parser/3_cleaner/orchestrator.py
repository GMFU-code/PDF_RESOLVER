"""
3_cleaner/orchestrator.py — 第三步编排入口
============================================

协调整个清洗流程：
  1. Convert: ParsedDocument → CleanDocument
  2. HeaderFooterCleaner
  3. WhitespaceCleaner
  4. EncodingCleaner
  5. LayoutCleaner
  6. TableCleaner
  7. Serialize: clean_document.json

用法:
  python -m parser.parser_3.orchestrator <pdf_path>
"""

import logging
import time
from pathlib import Path
from typing import Optional, List

from .converter import convert as convert_model
from .serializer import save_clean_document
from .models import CleanDocument, CleanerResult, CleanPageInfo, CleanElementType
from .models import CleanTextElement, CleanImageElement, CleanTableElement

# 导入所有 Cleaner
from . import cleaners
from .cleaners import (
    header_footer,
    whitespace,
    encoding,
    layout,
    table,
)

logger = logging.getLogger(__name__)


def run_clean_pipeline(
    parsed_document,
    output_dir: Optional[Path] = None,
) -> CleanDocument:
    """执行完整的第三步清洗流程。

    Args:
        parsed_document: Stage 2 输出的 ParsedDocument。
        output_dir: 输出目录（默认 data/<doc_id>/）。

    Returns:
        清洗后的 CleanDocument。
    """
    start_time = time.time()
    logger.info(f"{'='*60}")
    logger.info("Stage 3: Content Cleaning — 开始")
    logger.info(f"{'='*60}")

    # ── Step 1: Converter ──────────────────────────────────────
    logger.info("[1/7] Converter: ParsedDocument → CleanDocument")
    document = convert_model(parsed_document)

    # ── Step 2-6: Cleaner Pipeline ─────────────────────────────
    pipeline_steps = [
        ("HeaderFooterCleaner", header_footer.clean),
        ("WhitespaceCleaner", whitespace.clean),
        ("EncodingCleaner", encoding.clean),
        ("LayoutCleaner", layout.clean),
        ("TableCleaner", table.clean),
    ]

    results: List[CleanerResult] = []

    for step_name, step_fn in pipeline_steps:
        logger.info(f"[{pipeline_steps.index((step_name, step_fn)) + 2}/8] {step_name}")
        try:
            document = step_fn(document)
            results.append(CleanerResult(
                success=True,
                cleaner=step_name,
                processed_count=len(document.elements),
            ))
        except Exception as e:
            logger.error(f"{step_name} 执行异常: {e}", exc_info=True)
            results.append(CleanerResult(
                success=False,
                cleaner=step_name,
                processed_count=0,
                error=str(e),
            ))
            # 不终止 Pipeline，继续下一个 Cleaner

    # ── Step 7: 重新计算页面统计 ───────────────────────────────
    logger.info("[7/8] 重新计算 CleanPageInfo 统计")
    _recalculate_page_stats(document)

    # ── Step 8: 持久化 ─────────────────────────────────────────
    logger.info("[8/8] 序列化 CleanDocument")
    doc_id = document.document_id
    save_clean_document(document, output_dir)

    elapsed_ms = int((time.time() - start_time) * 1000)
    logger.info(f"{'='*60}")
    logger.info(f"Stage 3 完成，耗时 {elapsed_ms}ms")
    logger.info(f"  doc_id: {doc_id}")
    logger.info(f"  页面: {len(document.pages)}")
    logger.info(f"  元素: {len(document.elements)}")
    logger.info(f"  Cleaner 结果: {len([r for r in results if r.success])}/{len(results)} 成功")
    logger.info(f"{'='*60}")

    return document


def run_clean_pipeline_from_stage2(
    pdf_path: Path,
    doc_id: Optional[str] = None,
    output_dir: Optional[Path] = None,
    extract_images: bool = True,
    detect_tables: bool = True,
) -> CleanDocument:
    """从 PDF 或已有 ParsedDocument 启动，依次执行 Stage2 + Stage3。

    Args:
        pdf_path: PDF 文件路径。
        doc_id: 文档 ID（可选，自动计算）。
        output_dir: 输出目录（可选）。
        extract_images: 是否提取图片（传给 Stage2）。
        detect_tables: 是否检测表格（传给 Stage2）。

    Returns:
        清洗后的 CleanDocument。
    """
    import importlib

    # 导入 Stage 2 orchestrator
    parser_mod = importlib.import_module("parser.2_parser.orchestrator")
    parsed = parser_mod.parse_document(
        pdf_path=pdf_path,
        extract_images=extract_images,
        detect_tables=detect_tables,
    )

    return run_clean_pipeline(parsed, output_dir=output_dir)


# ── CLI 入口 ─────────────────────────────────────────────────────

def main():
    """CLI 入口。"""
    import argparse

    parser = argparse.ArgumentParser(
        description="PDF_RAG_Processor — Stage 3: Content Cleaning"
    )
    parser.add_argument("pdf_path", type=str, help="PDF 文件路径")
    parser.add_argument("--output-dir", "-o", type=str, default=None)
    parser.add_argument("--log-level", "-l", type=str, default="INFO",
                        choices=["DEBUG", "INFO", "WARNING", "ERROR"])
    parser.add_argument("--no-images", action="store_true", help="跳过图片提取")
    parser.add_argument("--no-tables", action="store_true", help="跳过表格检测")
    parser.add_argument("--from-parsed", type=str, default=None,
                        help="直接加载已存在的 parsed_document.json，跳过 Stage2")

    args = parser.parse_args()

    from .utils import setup_logging
    setup_logging(args.log_level)
    output_dir = Path(args.output_dir) if args.output_dir else None

    try:
        if args.from_parsed:
            # 从已有的 parsed_document.json 加载
            import json
            from .serializer import load_clean_document
            from .models import _dict_to_document  # 内部工具

            parsed_path = Path(args.from_parsed)
            if not parsed_path.exists():
                print(f"[ERR] ParsedDocument JSON 不存在: {parsed_path}")
                return 1

            logger.info(f"从已有解析结果加载: {parsed_path}")
            # 直接跑 Stage 2 orchestrator 的加载逻辑
            import importlib
            parser_mod = importlib.import_module("parser.2_parser.orchestrator")
            parsed = parser_mod._find_or_create_doc_info(Path(args.pdf_path))

            # 重新解析（从 JSON 恢复 ParsedDocument 比较复杂，直接用文件）
            utils_mod = importlib.import_module("parser.2_parser.utils")
            data = utils_mod.load_json(parsed_path)
            # 构建一个简易 ParsedDocument
            doc_mod = importlib.import_module("parser.0_document")
            # 直接传递原始数据给 Stage2 重建
            from .serializer import load_clean_document

            # 最简方式：重新跑 Stage2 + Stage3
            print("[INFO] 从 JSON 恢复 ParsedDocument，重新执行 Stage2 + Stage3...")
            clean_doc = run_clean_pipeline_from_stage2(
                Path(args.pdf_path),
                output_dir=output_dir,
                extract_images=not args.no_images,
                detect_tables=not args.no_tables,
            )
        else:
            clean_doc = run_clean_pipeline_from_stage2(
                Path(args.pdf_path),
                output_dir=output_dir,
                extract_images=not args.no_images,
                detect_tables=not args.no_tables,
            )

        print(f"\n{'='*50}")
        print(f"  Stage 3 完成!")
        print(f"  页面: {len(clean_doc.pages)}")
        print(f"  元素: {len(clean_doc.elements)}")
        print(f"  clean_document.json 已保存")
        print(f"{'='*50}")
        return 0

    except Exception as e:
        logger.error(f"处理失败: {e}", exc_info=True)
        print(f"\n[ERR] 处理失败: {e}")
        return 1


def _recalculate_page_stats(document: CleanDocument):
    """在 Pipeline 执行后重新计算所有 CleanPageInfo 统计。

    Converter 构建时的统计是基于清洗前的状态（所有 removed=False），
    必须在 Cleaner 执行完毕后重新计算才能反映真实情况。
    """
    # 按页码索引元素
    elements_by_page = {}
    for elem in document.elements:
        pn = elem.page_no
        if pn not in elements_by_page:
            elements_by_page[pn] = []
        elements_by_page[pn].append(elem)

    # 对每页重新计算
    for page in document.pages:
        page_elements = elements_by_page.get(page.page_no, [])

        element_ids = [e.element_id for e in page_elements]
        element_count = len(page_elements)
        active_count = sum(1 for e in page_elements if not e.removed)
        removed_count = element_count - active_count

        text_count = sum(1 for e in page_elements if isinstance(e, CleanTextElement))
        image_count = sum(1 for e in page_elements if isinstance(e, CleanImageElement))
        table_count = sum(1 for e in page_elements if isinstance(e, CleanTableElement))

        # char_count 只统计有效（非 removed）文本
        char_count = sum(
            len(e.cleaned_text) if isinstance(e, CleanTextElement) and not e.removed else 0
            for e in page_elements
        )

        page.element_ids = element_ids
        page.element_count = element_count
        page.active_element_count = active_count
        page.removed_element_count = removed_count
        page.text_count = text_count
        page.image_count = image_count
        page.table_count = table_count
        page.char_count = char_count


if __name__ == "__main__":
    main()
