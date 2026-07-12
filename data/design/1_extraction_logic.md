# DocumentInfo 参数提取逻辑

> 依据 [0_document.md](0_document.md) 设计，移除所有"暂时不需要"字段。

## BasicInfo

| 字段 | 提取逻辑 | 来源 |
|------|----------|------|
| `doc_id` | 文件内容 MD5 (`hashlib.md5`) | 文件内容 |
| `source_filename` | `Path.name` | 文件名 |
| `source_path` | `Path.resolve()` | 完整路径 |
| `file_extension` | `Path.suffix` → `"pdf"` | 扩展名 |
| `file_size_bytes` | `Path.stat().st_size` | 文件系统 |
| `file_hash_sha256` | 文件内容 SHA256 (`hashlib.sha256`) | 文件内容 |
| `created_time` | Windows: `os.path.getctime`; macOS/Linux: `st_birthtime` | 文件系统 |
| `modified_time` | `os.path.getmtime` | 文件系统 |

## PDFMetadata

| 字段 | 提取逻辑 | 来源 |
|------|----------|------|
| `title` | `doc.metadata["title"]` | PyMuPDF metadata |
| `author` | `doc.metadata["author"]` | PyMuPDF metadata |
| `subject` | `doc.metadata["subject"]` | PyMuPDF metadata |
| `keywords` | `doc.metadata["keywords"]` | PyMuPDF metadata |
| `creation_date` | `doc.metadata["creationDate"]` → 解析 `D:YYYYMMDDHHmmSS` → ISO | PyMuPDF |
| `modification_date` | `doc.metadata["modDate"]` → 同上解析 | PyMuPDF |
| `pdf_version` | 文件头正则 `%PDF-(\d+\.\d+)` | PDF 文件头 |
| `is_encrypted` | `doc.is_encrypted` | PyMuPDF 属性 |

## PageProfile

| 字段 | 提取逻辑 | 来源 |
|------|----------|------|
| `total_pages` | `doc.page_count` | PyMuPDF 属性 |
| `page_sizes` | 遍历每页 `page.rect` → `(width, height)` | PyMuPDF |
| `avg_text_length` | `sum(text_lengths) / len(text_lengths)` | 文本统计 |
| `max_text_length` | `max(text_lengths)` | 文本统计 |
| `min_text_length` | `min(text_lengths)` | 文本统计 |
| `image_pages` | `page.get_images(full=True)` 不为空的页数 | PyMuPDF |
| `table_pages` | 启发式：多行含连续空格分隔 → 判定为表格页 | 文本分析 |

## StructureProfile

| 字段 | 提取逻辑 | 来源 |
|------|----------|------|
| `has_toc` | `len(doc.get_toc()) > 0` | PyMuPDF TOC |
| `toc_depth` | TOC 列表中的最大 level | PyMuPDF TOC |
| `toc_entries` | TOC 列表长度 | PyMuPDF TOC |
| `has_bookmarks` | 同 `has_toc` | PyMuPDF TOC |
| `heading_levels` | 同 `toc_depth`（TOC 最大层级） | PyMuPDF TOC |
| `estimated_sections` | TOC 中 level==1 的条目数 | PyMuPDF TOC |

## ContentProfile

| 字段 | 提取逻辑 | 来源 |
|------|----------|------|
| `primary_language` | Unicode 区间判定：`zh` / `en` / `mixed` | 字符分类 |
| `chinese_ratio` | CJK 字符数 / 总字符数 | 字符统计 |
| `english_ratio` | `[a-zA-Z]` 字符数 / 总字符数 | 字符统计 |
| `digit_ratio` | `[0-9]` 字符数 / 总字符数 | 字符统计 |
| `punctuation_ratio` | 常见标点字符数 / 总字符数 | 字符统计 |
| `total_characters` | `len(full_text)` | 全文拼接 |
| `estimated_tokens` | `中文×1.5 + 英文单词×1.3 + 数字×0.5`（启发式） | 字符类型估算 |
| `average_paragraph_length` | 按 `\n\n` 分割 → 平均段落长度 | 文本分析 |
| `average_sentence_length` | 按 `。！？.!?\n` 分割 → 平均句长 | 文本分析 |
| `contains_code` | 缩进特殊字符 + 代码关键字 → 综合评分 | 启发式检测 |

## IntegrityProfile

| 字段 | 提取逻辑 | 来源 |
|------|----------|------|
| `is_digital_pdf` | 非空页比例 ≥ 50% → 数字原生 | 文本可提取性 |
| `text_extractable` | `total_text_chars > 0` | 全文统计 |
| `damaged_pages` | 空白页且无图片 | PyMuPDF + 文本 |
| `empty_pages` | `len(text.strip()) == 0` 的页数 | 文本检测 |
| `unreadable_pages` | `len(set(text)) < 10` 且 `len(text) > 100` | 字符多样性 |
| `validation_passed` | `is_digital AND text_extractable AND damaged==0` | 综合判定 |

## ProcessingProfile

| 字段 | 提取逻辑 | 来源 |
|------|----------|------|
| `parser_engine` | 固定 `"PyMuPDF"` | 硬编码 |
| `need_layout_analysis` | 默认 `False`（当前仅单栏） | Pipeline 策略 |
| `need_table_extraction` | 默认 `False` | Pipeline 策略 |
| `need_image_extraction` | 默认 `False` | Pipeline 策略 |
| `need_formula_detection` | 默认 `False` | Pipeline 策略 |
| `chunk_strategy` | 空字符串，后续阶段填充 | Pipeline 策略 |
| `embedding_model` | 空字符串，后续阶段填充 | Pipeline 策略 |
| `index_strategy` | 空字符串，后续阶段填充 | Pipeline 策略 |

## ProcessingStatus

| 字段 | 提取逻辑 | 来源 |
|------|----------|------|
| `current_stage` | `"document_loading"` → `"document_loading_complete"` | 阶段标记 |
| `status` | `pending` → `processing` → `completed` / `error` | 生命周期 |
| `progress` | `0.0` → `1.0` | 进度标记 |
| `error_message` | `None` 或异常信息 | 异常捕获 |
| `started_at` | `datetime.now().isoformat()` | 开始时间戳 |
| `finished_at` | `datetime.now().isoformat()` | 结束时间戳 |
| `processing_time_ms` | `(time.time() - start) * 1000` | 计时 |
