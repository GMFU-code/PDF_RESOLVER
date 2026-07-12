"""
0_document.py — Document Information Extraction Module
=======================================================

第一阶段：文档识别
读取数字原生 PDF 的基本信息，生成 DocumentInfo（文档画像），
作为整个 Pipeline 的输入。

输入:
  数字原生 PDF（单栏，未加密）
输出:
  1. DocumentInfo (dataclass) → 内存中传参给下游 (dataclass)
  2. data/<doc_id>/document_info.json → 磁盘持久化 (JSON)

依赖:
  - PyMuPDF (fitz) >= 1.23.0
  - Python 标准库 (hashlib, json, logging, pathlib, re, time, dataclasses)
"""

import hashlib
import json
import logging
import os
import re
import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Optional, List, Tuple

import fitz  # PyMuPDF

# ── Logging ────────────────────────────────────────────────────────────────

logger = logging.getLogger(__name__)


def setup_logging(log_level: str = "INFO", log_file: Optional[Path] = None):
    """配置日志系统。"""
    handlers = [logging.StreamHandler()]
    if log_file:
        handlers.append(logging.FileHandler(log_file, encoding="utf-8"))

    logging.basicConfig(
        level=getattr(logging, log_level.upper(), logging.INFO),
        format="%(asctime)s [%(levelname)s] %(name)s.%(funcName)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
        handlers=handlers,
    )


# ====================================================================
# 数据类定义 (Data Classes)
# ====================================================================

@dataclass
class BasicInfo:
    """文档基础信息"""
    doc_id: str                         # MD5 (文档唯一ID)
    source_filename: str                # 原始文件名
    source_path: str                    # 文件完整路径
    file_extension: str                 # 文件扩展名 (pdf)
    file_size_bytes: int                # 文件大小 (Byte)
    file_hash_sha256: str               # 文件 SHA256 哈希
    created_time: Optional[str] = None  # 文件创建时间 (OS, ISO格式)
    modified_time: Optional[str] = None # 文件修改时间 (OS, ISO格式)


@dataclass
class PDFMetadata:
    """PDF 内部 Metadata（从 PDF 文件头读取）"""
    title: Optional[str] = None
    author: Optional[str] = None
    subject: Optional[str] = None
    keywords: Optional[str] = None
    creation_date: Optional[str] = None      # ISO格式
    modification_date: Optional[str] = None  # ISO格式
    pdf_version: str = ""
    is_encrypted: bool = False


@dataclass
class PageProfile:
    """页面画像"""
    total_pages: int = 0
    page_sizes: List[Tuple[float, float]] = field(default_factory=list)  # [(w,h), ...]
    avg_text_length: float = 0.0            # 每页平均文本长度
    max_text_length: int = 0                # 最长页文本长度
    min_text_length: int = 0                # 最短页文本长度
    image_pages: int = 0                    # 含图片页数
    table_pages: int = 0                    # 含表格页数（粗统计）


@dataclass
class StructureProfile:
    """文档结构画像（基于 PDF 书签 / TOC）"""
    has_toc: bool = False          # 是否存在目录书签
    toc_depth: int = 0             # 目录最大层级
    toc_entries: int = 0           # 目录条目总数
    has_bookmarks: bool = False    # 是否有书签（同 TOC）
    heading_levels: int = 0        # 推测标题层级数量
    estimated_sections: int = 0    # 预估章节数量（一级目录条目数）


@dataclass
class ContentProfile:
    """内容画像（文本内容层面的统计）"""
    primary_language: str = ""            # zh / en / mixed
    chinese_ratio: float = 0.0           # 中文字符占比
    english_ratio: float = 0.0           # 英文字符占比
    digit_ratio: float = 0.0             # 数字字符占比
    punctuation_ratio: float = 0.0       # 标点符号占比
    total_characters: int = 0            # 总字符数
    estimated_tokens: int = 0            # 预估 Token 数（启发式估算）
    average_paragraph_length: float = 0.0
    average_sentence_length: float = 0.0
    contains_code: bool = False          # 是否含代码片段


@dataclass
class IntegrityProfile:
    """完整性检查"""
    is_digital_pdf: bool = True       # 是否为数字原生 PDF
    text_extractable: bool = True     # 文本是否可提取
    damaged_pages: int = 0            # 损坏页数
    empty_pages: int = 0              # 空白页数
    unreadable_pages: int = 0         # 不可读页数
    validation_passed: bool = True    # 完整性是否通过


@dataclass
class ProcessingProfile:
    """Pipeline 策略（由下游阶段填充）"""
    parser_engine: str = "PyMuPDF"
    need_layout_analysis: bool = False
    need_table_extraction: bool = False
    need_image_extraction: bool = False
    need_formula_detection: bool = False
    chunk_strategy: str = ""           # 后续填入
    embedding_model: str = ""          # 后续填入
    index_strategy: str = ""           # 后续填入


@dataclass
class ProcessingStatus:
    """Pipeline 状态"""
    current_stage: str = "document_loading"
    status: str = "pending"                  # pending / processing / completed / error
    progress: float = 0.0                    # 0.0 ~ 1.0
    error_message: Optional[str] = None
    started_at: Optional[str] = None
    finished_at: Optional[str] = None
    processing_time_ms: Optional[int] = None


@dataclass
class DocumentInfo:
    """文档画像（顶层容器，包含所有子 Profile）"""
    basic_info: BasicInfo = field(default_factory=BasicInfo)
    pdf_metadata: PDFMetadata = field(default_factory=PDFMetadata)
    page_profile: PageProfile = field(default_factory=PageProfile)
    structure_profile: StructureProfile = field(default_factory=StructureProfile)
    content_profile: ContentProfile = field(default_factory=ContentProfile)
    integrity_profile: IntegrityProfile = field(default_factory=IntegrityProfile)
    processing_profile: ProcessingProfile = field(default_factory=ProcessingProfile)
    processing_status: ProcessingStatus = field(default_factory=ProcessingStatus)


# ====================================================================
# 内部工具函数 (Internal Helpers)
# ====================================================================

def _compute_file_hash(filepath: Path, algorithm: str = "sha256") -> str:
    """计算文件哈希值。"""
    h = hashlib.new(algorithm)
    with open(filepath, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _compute_md5(filepath: Path) -> str:
    """计算 MD5 哈希（用作 doc_id）。"""
    return _compute_file_hash(filepath, "md5")


def _get_os_timestamps(filepath: Path) -> Tuple[Optional[str], Optional[str]]:
    """获取操作系统级的文件创建和修改时间。"""
    try:
        if os.name == "nt":
            # Windows: os.path.getctime = 创建时间
            created = datetime.fromtimestamp(os.path.getctime(filepath)).isoformat()
            modified = datetime.fromtimestamp(os.path.getmtime(filepath)).isoformat()
        else:
            # macOS/Linux: st_birthtime 是创建时间
            st = filepath.stat()
            created = datetime.fromtimestamp(st.st_birthtime).isoformat()
            modified = datetime.fromtimestamp(st.st_mtime).isoformat()
        return created, modified
    except Exception as e:
        logger.warning(f"无法读取文件时间戳: {e}")
        return None, None


def _parse_pdf_date(date_str: Optional[str]) -> Optional[str]:
    """将 PDF 日期格式 (D:YYYYMMDDHHmmSS...) 转为 ISO 格式字符串。

    PDF 日期格式示例: D:20240101120000+08'00'
    返回 ISO 格式如: 2024-01-01T12:00:00
    """
    if not date_str:
        return None
    try:
        raw = date_str
        if raw.startswith("D:"):
            raw = raw[2:]
        # 提取基本时间部分: YYYYMMDDHHmmSS
        m = re.match(r"(\d{4})(\d{2})(\d{2})(\d{2})(\d{2})(\d{2})", raw)
        if m:
            parts = [int(g) for g in m.groups()]
            dt = datetime(*parts)
            return dt.isoformat()
        return date_str  # 无法解析则原样返回
    except Exception as e:
        logger.warning(f"解析PDF日期失败 '{date_str}': {e}")
        return date_str


def _detect_primary_language(text: str) -> Tuple[str, float, float, float, float]:
    """基于字符分类统计检测主要语言。

    Returns:
        (primary_language, chinese_ratio, english_ratio, digit_ratio, punctuation_ratio)
    """
    if not text:
        return "unknown", 0.0, 0.0, 0.0, 0.0

    total = len(text)
    if total == 0:
        return "unknown", 0.0, 0.0, 0.0, 0.0

    chinese_chars = sum(1 for c in text if '一' <= c <= '鿿' or '豈' <= c <= '﫿')
    english_chars = sum(1 for c in text if 'a' <= c <= 'z' or 'A' <= c <= 'Z')
    digit_chars = sum(1 for c in text if '0' <= c <= '9')
    # 常见中文 + 英文标点
    punct_set = set('，。、；：？！""''（）【】《》——…·–—.,;:?!""''()[]{}-\'\"@#\$%^&*+/\\<>～〜')
    punct_chars = sum(1 for c in text if c in punct_set)

    chinese_ratio = chinese_chars / total
    english_ratio = english_chars / total
    digit_ratio = digit_chars / total
    punct_ratio = punct_chars / total

    if chinese_ratio > 0.1:
        primary = "zh"
    elif english_ratio > 0.5:
        primary = "en"
    else:
        primary = "mixed"

    return primary, chinese_ratio, english_ratio, digit_ratio, punct_ratio


def _estimate_tokens(text: str) -> int:
    """启发式估算 Token 数。

    中文字符 ≈ 1.5 tokens/char
    英文单词 ≈ 1.3 tokens/word
    注意：这是一个粗略估算，精确 Token 数需调用实际 Tokenizer。
    """
    if not text:
        return 0

    chinese_chars = sum(1 for c in text if '一' <= c <= '鿿')
    english_words = len(re.findall(r'\b[a-zA-Z]+\b', text))
    digits = sum(1 for c in text if '0' <= c <= '9')

    estimated = int(chinese_chars * 1.5 + english_words * 1.3 + digits * 0.5)
    return max(1, estimated)


def _detect_code_in_text(text: str) -> bool:
    """启发式检测文档中是否包含代码片段。

    检测依据:
      - 缩进行中包含特殊字符 {}();=<> 的比例
      - 代码关键字出现 (import, def, class, function 等)
      - URL/路径出现
    """
    if not text or len(text) < 500:
        return False

    score = 0.0
    lines = text.split('\n')

    # 1) 缩进行中带有代码特殊字符
    indented_code_lines = 0
    for line in lines:
        stripped = line.strip()
        if not stripped:
            continue
        if line[0] in ' \t' and any(c in stripped for c in '{}();=<>'):
            indented_code_lines += 1

    if indented_code_lines > 30:
        score += 2.0
    elif indented_code_lines > 15:
        score += 1.0

    # 2) 代码关键字
    code_keywords = [
        '#include', 'import ', 'def ', 'class ', 'function', 'int main',
        'printf', 'console.log', 'System.out', 'return;', 'var ', 'let ',
        'const ', 'if __name__', '#define', 'typedef', 'namespace', 'using ',
    ]
    for kw in code_keywords:
        if kw in text:
            score += 1.0
            break

    # 3) 代码注释风格
    if re.search(r'//[^\n]*|/\*.*\*/', text):
        score += 0.5
    if text.count('  == ') > 3 or text.count(' != ') > 3:
        score += 0.5
    if text.count('    ') > 20:  # 4空格缩进
        score += 0.5

    return score >= 2.0


def _rough_table_detection(page_text: str) -> bool:
    """粗略判断一页是否包含表格。

    启发式: 存在多行具有一致分隔模式的文本 → 类似表格。
    """
    if not page_text or len(page_text) < 50:
        return False

    lines = [l for l in page_text.split('\n') if l.strip()]
    if len(lines) < 5:
        return False

    # 多行具有连续空格分隔 → 可能为表格
    spaced_lines = sum(1 for l in lines if '  ' in l or '\t' in l)
    ratio = spaced_lines / len(lines)
    return ratio > 0.3 and spaced_lines > 8


def _dataclass_to_dict(obj):
    """递归将 dataclass 转为可 JSON 序列化的 dict。"""
    if hasattr(obj, "__dataclass_fields__"):
        return {
            f.name: _dataclass_to_dict(getattr(obj, f.name))
            for f in obj.__dataclass_fields__.values()
        }
    elif isinstance(obj, (list, tuple)):
        return [_dataclass_to_dict(item) for item in obj]
    else:
        return obj


# ====================================================================
# 核心提取函数 (Core Extraction)
# ====================================================================

def extract_basic_info(filepath: Path) -> BasicInfo:
    """提取文件基础信息。"""
    logger.info(f"提取基础信息: {filepath.name}")

    doc_id = _compute_md5(filepath)
    sha256 = _compute_file_hash(filepath, "sha256")
    created_time, modified_time = _get_os_timestamps(filepath)
    file_size = filepath.stat().st_size

    return BasicInfo(
        doc_id=doc_id,
        source_filename=filepath.name,
        source_path=str(filepath.resolve()),
        file_extension=filepath.suffix.lower().lstrip('.'),
        file_size_bytes=file_size,
        file_hash_sha256=sha256,
        created_time=created_time,
        modified_time=modified_time,
    )


def _read_pdf_version_from_file(filepath: Path) -> str:
    """从 PDF 文件头读取版本号（第一行 %PDF-X.Y）。"""
    try:
        with open(filepath, "rb") as f:
            header = f.read(20).decode("latin-1").strip()
        m = re.search(r"%PDF-(\d+\.\d+)", header)
        return m.group(1) if m else "unknown"
    except Exception as e:
        logger.warning(f"读取 PDF 版本失败: {e}")
        return "unknown"


def extract_pdf_metadata(doc, filepath: Optional[Path] = None) -> PDFMetadata:
    """从 PDF 文档对象中提取内部元数据。

    Args:
        doc: PyMuPDF 文档对象。
        filepath: PDF 文件路径（用于读取版本号）。
    """
    logger.info("提取 PDF 内部 Metadata")

    meta = doc.metadata or {}

    # PyMuPDF 不同版本对 pdf_version 的支持不同，后备从文件头读取
    pdf_version = getattr(doc, "pdf_version", None)
    if not pdf_version and filepath:
        pdf_version = _read_pdf_version_from_file(filepath)
    pdf_version = str(pdf_version or "unknown")

    return PDFMetadata(
        title=meta.get("title"),
        author=meta.get("author"),
        subject=meta.get("subject"),
        keywords=meta.get("keywords"),
        creation_date=_parse_pdf_date(meta.get("creationDate")),
        modification_date=_parse_pdf_date(meta.get("modDate")),
        pdf_version=str(pdf_version),
        is_encrypted=doc.is_encrypted or False,
    )


def extract_page_profile(doc) -> Tuple[PageProfile, List[str]]:
    """提取页面级画像，同时返回每页文本列表供后续分析。"""
    logger.info("提取页面画像")

    total_pages = doc.page_count
    page_sizes: List[Tuple[float, float]] = []
    text_lengths: List[int] = []
    image_pages = 0
    table_pages = 0
    page_texts: List[str] = []

    for page_num in range(total_pages):
        page = doc.load_page(page_num)
        rect = page.rect
        page_sizes.append((rect.width, rect.height))

        text = page.get_text("text") or ""
        page_texts.append(text)
        text_len = len(text)
        text_lengths.append(text_len)

        # 图片检测
        if page.get_images(full=True):
            image_pages += 1

        # 表格粗略检测
        if _rough_table_detection(text):
            table_pages += 1

    if not text_lengths:
        logger.warning("未提取到任何文本内容！")
        return PageProfile(total_pages=total_pages), page_texts

    return PageProfile(
        total_pages=total_pages,
        page_sizes=page_sizes,
        avg_text_length=round(sum(text_lengths) / len(text_lengths), 2),
        max_text_length=max(text_lengths),
        min_text_length=min(text_lengths),
        image_pages=image_pages,
        table_pages=table_pages,
    ), page_texts


def extract_structure_profile(doc) -> StructureProfile:
    """提取文档结构画像（基于 PDF TOC/书签）。"""
    logger.info("提取文档结构画像")

    toc = doc.get_toc()

    has_toc = len(toc) > 0
    has_bookmarks = has_toc

    if has_toc:
        toc_depth = max(item[0] for item in toc)
        toc_entries = len(toc)
        estimated_sections = len([item for item in toc if item[0] == 1])
        heading_levels = toc_depth
    else:
        toc_depth = 0
        toc_entries = 0
        estimated_sections = 0
        heading_levels = 0

    logger.info(
        f"TOC: {'有' if has_toc else '无'} "
        f"(层级={toc_depth}, 条目={toc_entries})"
    )

    return StructureProfile(
        has_toc=has_toc,
        toc_depth=toc_depth,
        toc_entries=toc_entries,
        has_bookmarks=has_bookmarks,
        heading_levels=heading_levels,
        estimated_sections=estimated_sections,
    )


def extract_content_profile(page_texts: List[str]) -> ContentProfile:
    """提取内容画像。"""
    logger.info("提取内容画像")

    full_text = "\n".join(page_texts)
    total_chars = len(full_text)

    if not full_text:
        logger.warning("全文为空，无法提取内容画像")
        return ContentProfile()

    # 语言检测
    primary_lang, zh_ratio, en_ratio, digit_ratio, punct_ratio = \
        _detect_primary_language(full_text)

    # Token 估算
    estimated = _estimate_tokens(full_text)

    # 段落分析
    paragraphs = [p.strip() for p in full_text.split('\n\n') if p.strip()]
    avg_para_len = round(
        sum(len(p) for p in paragraphs) / max(len(paragraphs), 1), 2
    )

    # 句子分析（中英文句号拆分）
    sentences = re.split(r'[。！？.!?\n]', full_text)
    sentences = [s.strip() for s in sentences if len(s.strip()) > 10]
    avg_sent_len = round(
        sum(len(s) for s in sentences) / max(len(sentences), 1), 2
    )

    # 代码检测
    contains_code = _detect_code_in_text(full_text)

    logger.info(
        f"语言={primary_lang}, 总字符={total_chars}, "
        f"估算Token={estimated}, 段落数={len(paragraphs)}"
    )

    return ContentProfile(
        primary_language=primary_lang,
        chinese_ratio=round(zh_ratio, 4),
        english_ratio=round(en_ratio, 4),
        digit_ratio=round(digit_ratio, 4),
        punctuation_ratio=round(punct_ratio, 4),
        total_characters=total_chars,
        estimated_tokens=estimated,
        average_paragraph_length=avg_para_len,
        average_sentence_length=avg_sent_len,
        contains_code=contains_code,
    )


def check_integrity(doc, page_texts: List[str]) -> IntegrityProfile:
    """完整性检查：是否为数字原生 PDF，有无损坏/空白页。"""
    logger.info("检查文档完整性")

    total_pages = doc.page_count
    empty_pages = 0
    damaged_pages = 0
    unreadable_pages = 0

    for page_num, text in enumerate(page_texts):
        text_len = len(text.strip())
        if text_len == 0:
            empty_pages += 1
            # 空白且无图片 → 可能为损坏页
            page = doc.load_page(page_num)
            if not page.get_images(full=True):
                damaged_pages += 1
        elif text_len > 100 and len(set(text)) < 10:
            # 长文本但字符种类极少 → 可能是乱码/不可读
            unreadable_pages += 1

    total_text_chars = sum(len(t) for t in page_texts)
    text_extractable = total_text_chars > 0
    non_empty_ratio = (total_pages - empty_pages) / max(total_pages, 1)
    is_digital = text_extractable and non_empty_ratio >= 0.5
    validation_passed = is_digital and text_extractable and damaged_pages == 0

    logger.info(
        f"数字原生={is_digital}, 可提取={text_extractable}, "
        f"空白页={empty_pages}, 损坏页={damaged_pages}"
    )

    return IntegrityProfile(
        is_digital_pdf=is_digital,
        text_extractable=text_extractable,
        damaged_pages=damaged_pages,
        empty_pages=empty_pages,
        unreadable_pages=unreadable_pages,
        validation_passed=validation_passed,
    )


def _build_processing_status() -> ProcessingStatus:
    """初始化处理状态。"""
    return ProcessingStatus(
        current_stage="document_loading",
        status="processing",
        progress=0.0,
        started_at=datetime.now().isoformat(),
    )


def _build_processing_profile() -> ProcessingProfile:
    """生成默认的 Pipeline 策略画像，后续阶段会填充完整。"""
    return ProcessingProfile(
        parser_engine="PyMuPDF",
        need_layout_analysis=False,
        need_table_extraction=False,
        need_image_extraction=False,
        need_formula_detection=False,
        chunk_strategy="",
        embedding_model="",
        index_strategy="",
    )


# ====================================================================
# 主处理流程 (Main Processing)
# ====================================================================

def process_document(filepath: Path, output_dir: Optional[Path] = None) -> DocumentInfo:
    """处理一个 PDF 文档，构建完整的 DocumentInfo。

    Args:
        filepath:  PDF 文件路径。
        output_dir: 输出目录。默认为 data/<doc_id>/。

    Returns:
        DocumentInfo dataclass。
    """
    start_time = time.time()
    logger.info(f"{'='*60}")
    logger.info(f"开始处理文档: {filepath.name}")
    logger.info(f"{'='*60}")

    # ── 验证输入 ────────────────────────────────────────────────────
    filepath = Path(filepath)
    if not filepath.exists():
        raise FileNotFoundError(f"PDF 文件不存在: {filepath}")
    if filepath.suffix.lower() != ".pdf":
        raise ValueError(f"文件不是 PDF 格式: {filepath}")

    # ── Step 1: 基础信息 ────────────────────────────────────────────
    basic_info = extract_basic_info(filepath)
    logger.info(f"doc_id (MD5): {basic_info.doc_id}")

    # ── Step 2: 打开 PDF ────────────────────────────────────────────
    logger.info("使用 PyMuPDF 打开文档...")
    doc = fitz.open(str(filepath))
    logger.info(f"页面数: {doc.page_count}")

    try:
        # ── Step 3: PDF 内部元数据 ──────────────────────────────────
        pdf_metadata = extract_pdf_metadata(doc, filepath)
        logger.info(
            f"PDF版本: {pdf_metadata.pdf_version}, "
            f"加密: {pdf_metadata.is_encrypted}"
        )

        # ── Step 4: 页面画像 ────────────────────────────────────────
        page_profile, page_texts = extract_page_profile(doc)
        logger.info(
            f"每页文本(avg/max/min): "
            f"{page_profile.avg_text_length:.0f}/"
            f"{page_profile.max_text_length}/"
            f"{page_profile.min_text_length}"
        )

        # ── Step 5: 结构画像 ────────────────────────────────────────
        structure_profile = extract_structure_profile(doc)

        # ── Step 6: 内容画像 ────────────────────────────────────────
        content_profile = extract_content_profile(page_texts)

        # ── Step 7: 完整性检查 ──────────────────────────────────────
        integrity_profile = check_integrity(doc, page_texts)

        # ── Step 8: Pipeline 策略 & 状态 ────────────────────────────
        processing_profile = _build_processing_profile()
        processing_status = _build_processing_status()

        # ── 组装 DocumentInfo ───────────────────────────────────────
        doc_info = DocumentInfo(
            basic_info=basic_info,
            pdf_metadata=pdf_metadata,
            page_profile=page_profile,
            structure_profile=structure_profile,
            content_profile=content_profile,
            integrity_profile=integrity_profile,
            processing_profile=processing_profile,
            processing_status=processing_status,
        )

    except Exception as e:
        logger.error(f"文档处理异常: {e}", exc_info=True)
        raise
    finally:
        doc.close()

    # ── 更新处理状态 ────────────────────────────────────────────────
    elapsed_ms = int((time.time() - start_time) * 1000)
    doc_info.processing_status.progress = 1.0
    doc_info.processing_status.status = "completed"
    doc_info.processing_status.finished_at = datetime.now().isoformat()
    doc_info.processing_status.processing_time_ms = elapsed_ms
    doc_info.processing_status.current_stage = "document_loading_complete"

    logger.info(f"处理完成，耗时 {elapsed_ms}ms")

    # ── 持久化 ──────────────────────────────────────────────────────
    output_dir = output_dir or (Path("data") / basic_info.doc_id)
    save_document_info(doc_info, output_dir)

    return doc_info


def save_document_info(doc_info: DocumentInfo, output_dir: Path):
    """将 DocumentInfo 保存为 JSON 到指定目录。

    Args:
        doc_info: DocumentInfo dataclass。
        output_dir: 输出目录路径。
    """
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    output_path = output_dir / "document_info.json"

    data = _dataclass_to_dict(doc_info)
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

    logger.info(f"DocumentInfo 已保存: {output_path}")


def load_document_info(json_path: Path) -> dict:
    """从 JSON 文件加载 DocumentInfo（返回 dict）。"""
    json_path = Path(json_path)
    if not json_path.exists():
        raise FileNotFoundError(f"DocumentInfo 文件不存在: {json_path}")

    with open(json_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    logger.info(f"DocumentInfo 已加载: {json_path}")
    return data


# ====================================================================
# 命令行入口 (CLI)
# ====================================================================

def main():
    """CLI 入口：python parser/0_document.py <pdf_path> [options]"""
    import argparse

    parser = argparse.ArgumentParser(
        description="PDF_RAG_Processor — Stage 0: Document Info Extraction"
    )
    parser.add_argument(
        "pdf_path", type=str,
        help="待处理的 PDF 文件路径"
    )
    parser.add_argument(
        "--output-dir", "-o", type=str, default=None,
        help="输出目录（默认: data/<doc_id>/）"
    )
    parser.add_argument(
        "--log-level", "-l", type=str, default="INFO",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        help="日志级别（默认: INFO）"
    )
    parser.add_argument(
        "--log-file", type=str, default=None,
        help="日志输出文件路径（可选）"
    )

    args = parser.parse_args()

    # 配置日志
    log_file = Path(args.log_file) if args.log_file else None
    setup_logging(args.log_level, log_file)

    # 处理文档
    pdf_path = Path(args.pdf_path)
    output_dir = Path(args.output_dir) if args.output_dir else None

    try:
        doc_info = process_document(pdf_path, output_dir)

        print(f"\n{'='*50}")
        print(f"  ✅ 文档处理成功！")
        print(f"  📄 文件名 : {doc_info.basic_info.source_filename}")
        print(f"  🆔 文档 ID: {doc_info.basic_info.doc_id}")
        print(f"  📊 页数   : {doc_info.page_profile.total_pages}")
        print(f"  🌐 语言   : {doc_info.content_profile.primary_language}")
        print(f"  📝 总字符 : {doc_info.content_profile.total_characters:,}")
        print(f"  🔤 估算Tok: {doc_info.content_profile.estimated_tokens:,}")
        print(f"  💾 输出   : data/{doc_info.basic_info.doc_id}/document_info.json")
        print(f"  ⏱ 耗时   : {doc_info.processing_status.processing_time_ms}ms")
        print(f"{'='*50}")
        return 0

    except Exception as e:
        logger.error(f"处理失败: {e}", exc_info=True)
        print(f"\n❌ 处理失败: {e}")
        return 1


if __name__ == "__main__":
    main()
