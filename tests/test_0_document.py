"""
test_0_document.py — 文档识别模块测试程序
==========================================

对 parser/0_document.py 进行端到端测试：
1. 用 data/ 下的 PDF 运行完整 DocumentInfo 提取流程
2. 验证所有 Profile 字段是否填充完整
3. 验证 JSON 持久化是否正常

用法:
  # 从项目根目录运行:
  python tests/test_0_document.py [--pdf <path>]
  # 或从 tests/ 目录运行:
  cd tests && python test_0_document.py [--pdf <path>]
"""

import importlib
import json
import sys
import time
from pathlib import Path

# 将项目根目录加入 sys.path（tests/ 的父目录）
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

# parser/0_document.py 的模块名以数字开头，需要用 importlib 导入
doc_mod = importlib.import_module("parser.0_document")

# 从模块中提取需要的类和函数
setup_logging = doc_mod.setup_logging
process_document = doc_mod.process_document
load_document_info = doc_mod.load_document_info
DocumentInfo = doc_mod.DocumentInfo


def validate_document_info(doc_info):
    """验证 DocumentInfo 各字段是否合理，返回错误列表。"""
    errors = []

    # ── BasicInfo ────────────────────────────────────────────────────
    bi = doc_info.basic_info
    if not bi.doc_id or len(bi.doc_id) != 32:
        errors.append(f"BasicInfo.doc_id 无效: {bi.doc_id}")
    if not bi.source_filename:
        errors.append("BasicInfo.source_filename 为空")
    if bi.file_extension != "pdf":
        errors.append(f"BasicInfo.file_extension 不是 pdf: {bi.file_extension}")
    if bi.file_size_bytes <= 0:
        errors.append(f"BasicInfo.file_size_bytes 异常: {bi.file_size_bytes}")
    if not bi.file_hash_sha256 or len(bi.file_hash_sha256) != 64:
        errors.append(f"BasicInfo.file_hash_sha256 无效: {bi.file_hash_sha256}")

    # ── PDFMetadata ──────────────────────────────────────────────────
    pm = doc_info.pdf_metadata
    if pm.is_encrypted:
        errors.append("PDFMetadata.is_encrypted 为 True，但前提是未加密")
    if not pm.pdf_version:
        errors.append("PDFMetadata.pdf_version 为空")

    # ── PageProfile ──────────────────────────────────────────────────
    pp = doc_info.page_profile
    if pp.total_pages <= 0:
        errors.append(f"PageProfile.total_pages 异常: {pp.total_pages}")
    if len(pp.page_sizes) != pp.total_pages:
        errors.append(
            f"PageProfile.page_sizes 数量 ({len(pp.page_sizes)}) "
            f"与 total_pages ({pp.total_pages}) 不一致"
        )
    if pp.avg_text_length <= 0:
        errors.append("PageProfile.avg_text_length <= 0，可能无文本内容")
    if pp.min_text_length < 0:
        errors.append(f"PageProfile.min_text_length 异常: {pp.min_text_length}")

    # ── StructureProfile ─────────────────────────────────────────────
    sp = doc_info.structure_profile
    if sp.has_toc:
        if sp.toc_depth <= 0 or sp.toc_entries <= 0:
            errors.append(
                f"StructureProfile has_toc=True 但 toc_depth={sp.toc_depth}, "
                f"toc_entries={sp.toc_entries}"
            )

    # ── ContentProfile ──────────────────────────────────────────────
    cp = doc_info.content_profile
    if cp.total_characters <= 0:
        errors.append("ContentProfile.total_characters <= 0")
    if cp.estimated_tokens <= 0:
        errors.append("ContentProfile.estimated_tokens <= 0")
    if cp.primary_language not in ("zh", "en", "mixed", "unknown"):
        errors.append(f"ContentProfile.primary_language 异常: {cp.primary_language}")
    if not (0.0 <= cp.chinese_ratio <= 1.0):
        errors.append(f"ContentProfile.chinese_ratio 超出 [0,1]: {cp.chinese_ratio}")

    # ── IntegrityProfile ─────────────────────────────────────────────
    ip = doc_info.integrity_profile
    if not ip.is_digital_pdf:
        errors.append("IntegrityProfile.is_digital_pdf 为 False，但前提是数字原生 PDF")
    if not ip.text_extractable:
        errors.append("IntegrityProfile.text_extractable 为 False")

    # ── ProcessingStatus ─────────────────────────────────────────────
    ps = doc_info.processing_status
    if ps.status != "completed":
        errors.append(f"ProcessingStatus.status 不是 completed: {ps.status}")
    if ps.processing_time_ms is None or ps.processing_time_ms <= 0:
        errors.append(f"ProcessingStatus.processing_time_ms 异常: {ps.processing_time_ms}")

    return errors


def print_summary(doc_info):
    """打印 DocumentInfo 概要。"""
    bi = doc_info.basic_info
    pp = doc_info.page_profile
    cp = doc_info.content_profile
    sp = doc_info.structure_profile
    ip = doc_info.integrity_profile
    ps = doc_info.processing_status

    print()
    print("=" * 56)
    print("  [DocInfo] DocumentInfo 概要")
    print("=" * 56)
    print(f"  文件名       : {bi.source_filename}")
    print(f"  文档 ID      : {bi.doc_id}")
    print(f"  文件大小     : {bi.file_size_bytes:,} bytes")
    print(f"  SHA256       : {bi.file_hash_sha256[:20]}...")
    print(f"  创建时间     : {bi.created_time}")
    print(f"  修改时间     : {bi.modified_time}")
    print("  ─────────────────────────────")
    print(f"  PDF 标题     : {doc_info.pdf_metadata.title or '(无)'}")
    print(f"  PDF 作者     : {doc_info.pdf_metadata.author or '(无)'}")
    print(f"  PDF 版本     : {doc_info.pdf_metadata.pdf_version}")
    print("  ─────────────────────────────")
    print(f"  总页数       : {pp.total_pages}")
    print(f"  页面尺寸     : {pp.page_sizes[:3]}..." if len(pp.page_sizes) > 3
          else f"  页面尺寸     : {pp.page_sizes}")
    print(f"  平均文本/页  : {pp.avg_text_length:.0f}")
    print(f"  含图页数     : {pp.image_pages}")
    print(f"  含表页数(粗): {pp.table_pages}")
    print("  ─────────────────────────────")
    print(f"  有目录书签   : {sp.has_toc}")
    if sp.has_toc:
        print(f"  目录层级     : {sp.toc_depth}")
        print(f"  目录条目     : {sp.toc_entries}")
        print(f"  预估章节数   : {sp.estimated_sections}")
        print(f"  标题层级数   : {sp.heading_levels}")
    print("  ─────────────────────────────")
    print(f"  主要语言     : {cp.primary_language}")
    print(f"  中文占比     : {cp.chinese_ratio:.2%}")
    print(f"  英文占比     : {cp.english_ratio:.2%}")
    print(f"  总字符数     : {cp.total_characters:,}")
    print(f"  估算Token    : {cp.estimated_tokens:,}")
    print(f"  含代码       : {cp.contains_code}")
    print("  ─────────────────────────────")
    print(f"  数字原生     : {ip.is_digital_pdf}")
    print(f"  文本可提取   : {ip.text_extractable}")
    print(f"  空白页       : {ip.empty_pages}")
    print(f"  验证通过     : {ip.validation_passed}")
    print("  ─────────────────────────────")
    print(f"  处理状态     : {ps.status}")
    print(f"  处理耗时     : {ps.processing_time_ms}ms")
    print("=" * 56)
    print()


def main():
    """测试入口。"""
    import argparse

    parser = argparse.ArgumentParser(description="文档识别模块测试")
    parser.add_argument(
        "--pdf", type=str, default=None,
        help="要测试的 PDF 路径（默认自动查找 data/ 下的 PDF）"
    )
    parser.add_argument(
        "--no-save", action="store_true",
        help="不保存 JSON 输出（仅测试 dataclass）"
    )
    parser.add_argument(
        "--validate-only", action="store_true",
        help="仅验证已存在的 JSON 文件（不重新处理）"
    )

    args = parser.parse_args()

    # ── 配置日志（测试时输出到控制台）──
    setup_logging("INFO")

    # ── 查找 PDF ─────────────────────────────────────────────────────
    if args.pdf:
        pdf_path = Path(args.pdf)
    else:
        data_dir = Path("data")
        pdf_files = list(data_dir.glob("*.pdf"))
        if not pdf_files:
            print("[ERR] data/ 下未找到 PDF 文件，请指定 --pdf <path>")
            return 1
        pdf_path = pdf_files[0]
        if len(pdf_files) > 1:
            print(f"[INFO]  找到多个 PDF，使用第一个: {pdf_path.name}")

    if not pdf_path.exists():
        print(f"[ERR] 文件不存在: {pdf_path}")
        return 1

    # ── 仅验证已存在的 JSON ─────────────────────────────────────────
    if args.validate_only:
        # 尝试找到已输出的 JSON
        candidates = list(Path("data").rglob("document_info.json"))
        if not candidates:
            print("[ERR] 未找到已存在的 document_info.json")
            return 1
        json_path = candidates[0]
        print(f"\n[Load] 加载已存在的 DocumentInfo: {json_path}")
        data = load_document_info(json_path)
        print(f"[OK] 加载成功，包含字段: {list(data.keys())}")
        return 0

    # ── 运行文档处理 ────────────────────────────────────────────────
    print(f"\n[Doc] 开始处理文档: {pdf_path.name}")
    print(f"   大小: {pdf_path.stat().st_size:,} bytes")
    print(f"   路径: {pdf_path.resolve()}")
    print()

    try:
        t0 = time.time()
        doc_info = process_document(pdf_path)
        elapsed = time.time() - t0

        print(f"\n[Time]  处理耗时(含保存): {elapsed*1000:.0f}ms")

    except Exception as e:
        print(f"\n[ERR] 处理失败: {e}")
        import traceback
        traceback.print_exc()
        return 1

    # ── 打印概要 ─────────────────────────────────────────────────────
    print_summary(doc_info)

    # ── 字段验证 ─────────────────────────────────────────────────────
    print("=" * 56)
    print("  [Verify] 字段验证")
    print("=" * 56)
    errors = validate_document_info(doc_info)

    if errors:
        print(f"\n[ERR] 发现 {len(errors)} 个验证问题:")
        for err in errors:
            print(f"   * {err}")
        return 1
    else:
        print("  [OK] 所有字段验证通过！")
        print()

    # ── JSON 加载验证 ────────────────────────────────────────────────
    json_path = Path("data") / doc_info.basic_info.doc_id / "document_info.json"
    if json_path.exists():
        print(f"[OK] JSON 已持久化: {json_path}")
        loaded = load_document_info(json_path)
        assert loaded["basic_info"]["doc_id"] == doc_info.basic_info.doc_id
        print("[OK] JSON 回读验证通过")
    else:
        if not args.no_save:
            print(f"[WARN]  JSON 未生成（预期路径: {json_path}）")

    print()
    print("[DONE] 测试全部通过！")
    return 0


if __name__ == "__main__":
    exit(main())
