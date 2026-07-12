"""
2_parser/orchestrator.py — 第二步编排入口
============================================

协调整个解析流程：
  1. Page Parser → PageInfo
  2. Block Parser → BlockInfo
  3. Image Parser → ImageElement (保存 PNG)
  4. Table Parser → TableElement
  5. Element Builder → Element
  6. 组装 ParsedDocument → 持久化 JSON

用法:
  python -m parser.parser_2.orchestrator <pdf_path>
  python tests/test_2_parser.py
"""

import importlib
import logging
import time
from pathlib import Path
from typing import Optional

import fitz  # PyMuPDF

from .models import (
    DocumentInfo,
    PageInfo,
    BlockInfo,
    BlockType,
    Element,
    ParsedDocument,
)

# ── 导入各子模块 ───────────────────────────────────────────────────
from . import page_parser as pp
from . import block_parser as bp
from . import image_parser as ip
from . import table_parser as tp
from . import element_builder as eb
from . import utils

logger = logging.getLogger(__name__)


def parse_document(
    pdf_path: Path,
    doc_info: Optional[DocumentInfo] = None,
    output_dir: Optional[Path] = None,
    extract_images: bool = True,
    detect_tables: bool = True,
) -> ParsedDocument:
    """执行完整的第二阶段解析流程。

    Args:
        pdf_path: PDF 文件路径。
        doc_info: Stage 0 输出的 DocumentInfo（可选，会自动加载）。
        output_dir: 输出目录（默认 data/<doc_id>/）。
        extract_images: 是否提取并保存图片。
        detect_tables: 是否检测表格。

    Returns:
        ParsedDocument 完整解析结果。
    """
    start_time = time.time()
    logger.info(f"{'='*60}")
    logger.info(f"Stage 2 开始: {pdf_path.name}")
    logger.info(f"{'='*60}")

    pdf_path = Path(pdf_path)
    if not pdf_path.exists():
        raise FileNotFoundError(f"PDF 文件不存在: {pdf_path}")

    # ── 加载 / 发现 DocumentInfo ───────────────────────────────────
    if doc_info is None:
        doc_info = _find_or_create_doc_info(pdf_path)

    doc_id = doc_info.basic_info.doc_id

    # ── 打开 PDF ───────────────────────────────────────────────────
    logger.info("打开 PDF...")
    doc = fitz.open(str(pdf_path))
    logger.info(f"页面数: {doc.page_count}")

    try:
        # ── Step 1: Page Parser ──────────────────────────────────
        logger.info("[1/5] 解析页面...")
        pages, raw_blocks_per_page = pp.parse_pages(doc)

        # ── Step 2: Block Parser ────────────────────────────────
        logger.info("[2/5] 解析文本块...")
        all_blocks, text_blocks, image_blocks = bp.parse_blocks(raw_blocks_per_page)

        # 回填 PageInfo.block_ids
        _fill_page_block_ids(pages, all_blocks)

        # ── Step 3: Image Parser ────────────────────────────────
        image_elements: list = []
        if extract_images:
            logger.info("[3/5] 提取图片...")
            image_elements = ip.extract_images(doc, doc_id, text_blocks, image_blocks)
        else:
            logger.info("[3/5] 跳过图片提取")

        # ── Step 4: Table Parser ────────────────────────────────
        table_elements: list = []
        if detect_tables:
            logger.info("[4/5] 检测表格...")
            table_elements = tp.detect_tables(doc)
        else:
            logger.info("[4/5] 跳过表格检测")

        # 更新 PageInfo 中的表格计数
        _update_page_table_counts(pages, table_elements)

        # ── Step 5: Element Builder ─────────────────────────────
        logger.info("[5/5] 构建 Element...")
        elements = eb.build_elements(all_blocks, image_elements, table_elements)

        # table_parser 和 image_parser 可能检测到额外的元素
        #（它们不在 all_blocks 的 1:1 映射中），追加到 elements
        existing_ids = {e.element_id for e in elements}
        for te in table_elements:
            if te.element_id not in existing_ids:
                elements.append(te)
                existing_ids.add(te.element_id)
        for ie in image_elements:
            if ie.element_id not in existing_ids:
                elements.append(ie)
                existing_ids.add(ie.element_id)

        # ── 组装 ParsedDocument ─────────────────────────────────
        parsed = ParsedDocument(
            document_info=doc_info,
            pages=pages,
            blocks=all_blocks,
            elements=elements,
        )

    except Exception as e:
        logger.error(f"解析异常: {e}", exc_info=True)
        raise
    finally:
        doc.close()

    # ── 持久化 ──────────────────────────────────────────────────────
    output_dir = output_dir or (Path("data") / doc_id)
    utils.save_parsed_document(parsed, output_dir)

    elapsed_ms = int((time.time() - start_time) * 1000)
    logger.info(f"Stage 2 完成，耗时 {elapsed_ms}ms")
    logger.info(f"  页面: {len(pages)}, Block: {len(all_blocks)}, Element: {len(elements)}"
                f" (含额外 table={len(table_elements)}, image={len(image_elements)} 的元素)")

    return parsed


def _fill_page_block_ids(pages: list, blocks: list):
    """将 block_ids 回填到 PageInfo。"""
    page_map = {p.page_no: p for p in pages}
    for block in blocks:
        page = page_map.get(block.page_no)
        if page:
            page.block_ids.append(block.block_id)
            block_ids = page.block_ids  # noqa


def _update_page_table_counts(pages: list, table_elements: list):
    """更新 PageInfo 中的表格计数。"""
    page_counts = {}
    for tbl in table_elements:
        pn = tbl.page_no
        page_counts[pn] = page_counts.get(pn, 0) + 1
    for page in pages:
        page.table_count = page_counts.get(page.page_no, 0)


def _find_or_create_doc_info(pdf_path: Path) -> DocumentInfo:
    """查找已有 DocumentInfo，不存在则临时生成。"""
    import hashlib

    # 计算 doc_id
    h = hashlib.md5()
    with open(pdf_path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    doc_id = h.hexdigest()

    # 尝试加载已有 JSON
    json_path = Path("data") / doc_id / "document_info.json"
    if json_path.exists():
        logger.info(f"加载已有 DocumentInfo: {json_path}")
        return _dict_to_doc_info(utils.load_json(json_path))

    # 临时构建一个最小版本
    logger.warning(f"未找到 DocumentInfo，临时构建 (doc_id={doc_id})")
    doc_mod = importlib.import_module("parser.0_document")
    return doc_mod.process_document(pdf_path)


def _dict_to_doc_info(data: dict) -> DocumentInfo:
    """从 JSON dict 重建 DocumentInfo。"""
    doc_mod = importlib.import_module("parser.0_document")

    def _rebuild(field_name: str, cls_name: str):
        cls = getattr(doc_mod, cls_name)
        field_data = data.get(field_name, {})
        valid_fields = cls.__dataclass_fields__
        return cls(**{k: v for k, v in field_data.items() if k in valid_fields})

    return DocumentInfo(
        basic_info=_rebuild("basic_info", "BasicInfo"),
        pdf_metadata=_rebuild("pdf_metadata", "PDFMetadata"),
        processing_status=_rebuild("processing_status", "ProcessingStatus"),
    )


def _dict_to_status(data: dict):
    from .models import _doc_mod
    ps_cls = getattr(_doc_mod, "ProcessingStatus")
    return ps_cls(**{k: v for k, v in data.items() if k in ps_cls.__dataclass_fields__})


# ── CLI 入口 ─────────────────────────────────────────────────────

def main():
    """CLI 入口。"""
    import argparse

    parser = argparse.ArgumentParser(
        description="PDF_RAG_Processor — Stage 2: Block Parser"
    )
    parser.add_argument("pdf_path", type=str, help="PDF 文件路径")
    parser.add_argument("--output-dir", "-o", type=str, default=None)
    parser.add_argument("--log-level", "-l", type=str, default="INFO",
                        choices=["DEBUG", "INFO", "WARNING", "ERROR"])
    parser.add_argument("--no-images", action="store_true", help="跳过图片提取")
    parser.add_argument("--no-tables", action="store_true", help="跳过表格检测")

    args = parser.parse_args()

    utils.setup_logging(args.log_level)
    output_dir = Path(args.output_dir) if args.output_dir else None

    try:
        parsed = parse_document(
            pdf_path=Path(args.pdf_path),
            output_dir=output_dir,
            extract_images=not args.no_images,
            detect_tables=not args.no_tables,
        )
        print(f"\n{'='*50}")
        print(f"  Stage 2 完成!")
        print(f"  页面: {len(parsed.pages)}")
        print(f"  Blocks: {len(parsed.blocks)}")
        print(f"  Elements: {len(parsed.elements)}")
        print(f"{'='*50}")
        return 0
    except Exception as e:
        logger.error(f"处理失败: {e}", exc_info=True)
        print(f"\n[ERR] 处理失败: {e}")
        return 1


if __name__ == "__main__":
    main()
