"""
test_2_parser.py — 第二步 Block Parser 端到端测试
=====================================================

测试场景:
  1. 加载已有 DocumentInfo，运行完整解析流程
  2. 验证 PageInfo（数量、尺寸、统计）
  3. 验证 BlockInfo（数量、类型、内容、spans、raw_block）
  4. 验证 Element（1:1 映射关系）
  5. 验证图片提取（如有）
  6. 验证表格检测（如有）
  7. 验证 JSON 持久化

用法:
  python tests/test_2_parser.py [--pdf <path>]
"""

import importlib
import sys
import time
from pathlib import Path

# ── 将项目根目录加入 sys.path ─────────────────────────────────────
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

# ── 导入 2_parser 模块 ────────────────────────────────────────────
parser_mod = importlib.import_module("parser.2_parser.orchestrator")
models_mod = importlib.import_module("parser.2_parser.models")

parse_document = parser_mod.parse_document
PageInfo = models_mod.PageInfo
BlockInfo = models_mod.BlockInfo
BlockType = models_mod.BlockType
Element = models_mod.Element
ElementType = models_mod.ElementType
TextElement = models_mod.TextElement
ImageElement = models_mod.ImageElement
TableElement = models_mod.TableElement
ParsedDocument = models_mod.ParsedDocument
SpanInfo = models_mod.SpanInfo

# ── 导入 Stage 0 工具 ─────────────────────────────────────────────
doc_mod = importlib.import_module("parser.0_document")
setup_logging = doc_mod.setup_logging


def validate_parsed_document(parsed: ParsedDocument) -> list:
    """验证 ParsedDocument 完整性，返回错误列表。"""
    errors = []

    # ── 顶层容器 ──────────────────────────────────────────────────
    if parsed.document_info is None:
        errors.append("ParsedDocument.document_info 为空")
    if not parsed.pages:
        errors.append("ParsedDocument.pages 为空")
    if not parsed.blocks:
        errors.append("ParsedDocument.blocks 为空")

    # ── PageInfo ──────────────────────────────────────────────────
    total_pages = len(parsed.pages)
    for page in parsed.pages:
        if page.page_no < 1 or page.page_no > total_pages:
            errors.append(f"PageInfo.page_no 越界: {page.page_no}")
        if page.width <= 0 or page.height <= 0:
            errors.append(f"PageInfo 尺寸异常: {page.width}x{page.height}")
        if page.block_count <= 0:
            errors.append(f"PageInfo[{page.page_no}].block_count <= 0")
        # block_ids 应该非空
        if not page.block_ids:
            errors.append(f"PageInfo[{page.page_no}].block_ids 为空")
        else:
            # 验证 block_ids 都在全局 blocks 中
            for bid in page.block_ids:
                if not any(b.block_id == bid for b in parsed.blocks):
                    errors.append(f"PageInfo[{page.page_no}] 引用不存在的 block: {bid}")

    # ── BlockInfo ─────────────────────────────────────────────────
    if parsed.blocks:
        block_types = set()
        for block in parsed.blocks:
            if not block.block_id:
                errors.append("Block 缺少 block_id")
            if block.page_no < 1:
                errors.append(f"Block {block.block_id} page_no 异常")
            bbox = block.bbox
            if bbox[2] <= bbox[0] or bbox[3] <= bbox[1]:
                errors.append(f"Block {block.block_id} bbox 异常: {bbox}")
            block_types.add(block.block_type)

            # SpanInfo 验证
            for span in block.spans:
                if not isinstance(span, SpanInfo):
                    errors.append(f"Block {block.block_id} 包含非 SpanInfo 对象")
                    break

            # raw_block 验证
            if not block.raw_block:
                errors.append(f"Block {block.block_id} raw_block 为空")

        # 至少包含文本 block
        if BlockType.TEXT not in block_types:
            errors.append("Blocks 中缺少 TEXT 类型")

    # ── Element ───────────────────────────────────────────────────
    if parsed.elements:
        # 1:1 映射的 elements（text + 匹配到 block 的 image）
        core_elements = [
            e for e in parsed.elements
            if any(b.block_id == e.block_id for b in parsed.blocks)
        ]
        core_block_ids = {e.block_id for e in core_elements}
        if core_block_ids != {b.block_id for b in parsed.blocks}:
            missing = {b.block_id for b in parsed.blocks} - core_block_ids
            if missing:
                errors.append(f"有 {len(missing)} 个 Block 缺少对应的核心 Element")

        # 额外元素（表格、未匹配图片）允许没有对应 block
        extra_elements = [
            e for e in parsed.elements
            if not any(b.block_id == e.block_id for b in parsed.blocks)
        ]

        for elem in parsed.elements:
            if elem.element_id != elem.block_id:
                errors.append(
                    f"Element {elem.element_id} 与 block_id {elem.block_id} 不一致"
                )

            # 验证类型一致性
            if isinstance(elem, TextElement):
                if elem.element_type != ElementType.TEXT:
                    errors.append(
                        f"TextElement {elem.element_id} element_type 不是 TEXT"
                    )
            elif isinstance(elem, ImageElement):
                if elem.element_type != ElementType.IMAGE:
                    errors.append(
                        f"ImageElement {elem.element_id} element_type 不是 IMAGE"
                    )
            elif isinstance(elem, TableElement):
                if elem.element_type != ElementType.TABLE:
                    errors.append(
                        f"TableElement {elem.element_id} element_type 不是 TABLE"
                    )

    # ── 图片验证（如果有） ─────────────────────────────────────────
    for block in parsed.blocks:
        if block.block_type == BlockType.IMAGE and block.image_id:
            img_path = Path("data") / parsed.document_info.basic_info.doc_id / "images"
            # 图片可能已保存，也可能提取失败
            # 我们通过 ImageElement 验证
            img_elements = [
                e for e in parsed.elements
                if isinstance(e, ImageElement) and e.block_id == block.block_id
            ]
            if img_elements and img_elements[0].image_path:
                img_file = Path(img_elements[0].image_path)
                if not img_file.exists():
                    errors.append(f"图片文件不存在: {img_file}")

    return errors


def print_statistics(parsed: ParsedDocument):
    """打印解析统计。"""
    text_blocks = sum(1 for b in parsed.blocks if b.block_type == BlockType.TEXT)
    image_blocks = sum(1 for b in parsed.blocks if b.block_type == BlockType.IMAGE)
    img_elements = sum(1 for e in parsed.elements if e.element_type == ElementType.IMAGE)
    tbl_elements = sum(1 for e in parsed.elements if e.element_type == ElementType.TABLE)

    print()
    print("=" * 56)
    print("  Stage 2 解析统计")
    print("=" * 56)
    print(f"  页面             : {len(parsed.pages)}")
    print(f"  Blocks (总)      : {len(parsed.blocks)}")
    print(f"    文本 Block     : {text_blocks}")
    print(f"    图片 Block     : {image_blocks}")
    print(f"  Elements (总)    : {len(parsed.elements)}")
    print(f"    TextElement    : {len(parsed.elements) - img_elements - tbl_elements}")
    print(f"    ImageElement   : {img_elements}")
    print(f"    TableElement   : {tbl_elements}")
    print(f"  图片文件         : 已保存至 data/<doc_id>/images/")

    # 抽样显示
    if parsed.blocks:
        sample = parsed.blocks[0]
        print(f"  ─────────────────────────────")
        print(f"  首个 Block: {sample.block_id}")
        print(f"    类型: {sample.block_type.name}")
        print(f"    文本: {sample.text[:60]}...")
        print(f"    Spans: {sample.span_count}")
        print(f"    raw_block keys: {list(sample.raw_block.keys())}")
    print("=" * 56)
    print()


def check_table_elements(parsed: ParsedDocument):
    """检查表格检测结果。"""
    tables = [e for e in parsed.elements if isinstance(e, TableElement)]
    if tables:
        print(f"  [Table] 检测到 {len(tables)} 个表格:")
        for t in tables[:5]:  # 只显示前5个
            print(f"    {t.table_id}: 页{t.page_no} "
                  f"({t.rows}行 x {t.cols}列) "
                  f"bbox=({t.bbox[0]:.0f},{t.bbox[1]:.0f},{t.bbox[2]:.0f},{t.bbox[3]:.0f})")
        if len(tables) > 5:
            print(f"    ... 还有 {len(tables) - 5} 个")
    else:
        print("  [Table] 未检测到表格")


def check_image_elements(parsed: ParsedDocument):
    """检查图片提取结果。"""
    images = [e for e in parsed.elements if isinstance(e, ImageElement)]
    if images:
        print(f"  [Image] 提取了 {len(images)} 张图片:")
        for img in images[:3]:
            print(f"    {img.image_id}: 页{img.page_no} "
                  f"({img.width:.0f}x{img.height:.0f}) "
                  f"路径={img.image_path}")
        if len(images) > 3:
            print(f"    ... 还有 {len(images) - 3} 张")
    else:
        print("  [Image] 未提取到图片")


def main():
    """测试入口。"""
    import argparse

    parser = argparse.ArgumentParser(description="Stage 2 端到端测试")
    parser.add_argument("--pdf", type=str, default=None, help="PDF 路径")
    parser.add_argument("--no-images", action="store_true", help="跳过图片提取")
    parser.add_argument("--no-tables", action="store_true", help="跳过表格检测")
    args = parser.parse_args()

    setup_logging("INFO")

    # ── 查找 PDF ──────────────────────────────────────────────────
    if args.pdf:
        pdf_path = Path(args.pdf)
    else:
        data_dir = Path("data")
        pdf_files = list(data_dir.glob("*.pdf"))
        if not pdf_files:
            print("[ERR] data/ 下未找到 PDF 文件")
            return 1
        pdf_path = pdf_files[0]

    print(f"\n[Doc] 开始解析: {pdf_path.name}")
    print(f"       大小: {pdf_path.stat().st_size:,} bytes")

    # ── 运行解析 ──────────────────────────────────────────────────
    try:
        t0 = time.time()
        parsed = parse_document(
            pdf_path=pdf_path,
            extract_images=not args.no_images,
            detect_tables=not args.no_tables,
        )
        elapsed = time.time() - t0
        print(f"\n[Time] 解析耗时: {elapsed*1000:.0f}ms")
    except Exception as e:
        print(f"\n[ERR] 解析失败: {e}")
        import traceback
        traceback.print_exc()
        return 1

    # ── 统计 ──────────────────────────────────────────────────────
    print_statistics(parsed)
    check_table_elements(parsed)
    check_image_elements(parsed)

    # ── 验证 ──────────────────────────────────────────────────────
    print("=" * 56)
    print("  [Verify] 数据验证")
    print("=" * 56)
    errors = validate_parsed_document(parsed)
    if errors:
        print(f"\n[ERR] 发现 {len(errors)} 个问题:")
        for e in errors:
            print(f"    * {e}")
        return 1

    print("  [OK] 所有验证通过!")
    print()

    # ── JSON 验证 ─────────────────────────────────────────────────
    doc_id = parsed.document_info.basic_info.doc_id
    json_path = Path("data") / doc_id / "parsed_document.json"
    if json_path.exists():
        print(f"  [OK] JSON 已持久化: {json_path}")
        print(f"  [OK] JSON 大小: {json_path.stat().st_size:,} bytes")
    else:
        print(f"  [WARN] JSON 未生成 (预期: {json_path})")

    print()
    print("[DONE] 测试全部通过!")
    return 0


if __name__ == "__main__":
    exit(main())
