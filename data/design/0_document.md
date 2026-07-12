#


# 输入
数字原生PDF文件

现阶段只做一栏的数字原生PDF的处理

# 输出
```text
DocumentInfo
│
├── BasicInfo                    # 文档基础信息
│   ├── doc_id                   # 文档唯一ID(UUID)
│   ├── source_filename          # 原始文件名
│   ├── source_path              # 文件路径
│   ├── file_extension           # pdf
│   ├── file_size_bytes          # 文件大小(Byte)
│   ├── file_hash_sha256         # 文件SHA256
│   ├── created_time             # 文件创建时间(OS)
│   └── modified_time            # 文件修改时间(OS)
│
├── PDFMetadata                  # PDF内部Metadata
│   ├── title
│   ├── author
│   ├── subject
│   ├── keywords
│   ├── creator                  # 创建软件      ￥暂时不需要
│   ├── producer                 # 导出软件      ￥暂时不需要
│   ├── creation_date
│   ├── modification_date
│   ├── pdf_version
│   └── is_encrypted                 ￥默认不需要解密  
│
├── PageProfile                  # 页面画像
│   ├── total_pages
│   ├── page_sizes               # [(w,h),...]
│   ├── portrait_pages           # 纵向页数量      ￥暂时不需要
│   ├── landscape_pages          # 横向页数量      ￥暂时不需要
│   ├── rotated_pages            # 旋转页数量      ￥暂时不需要
│   ├── avg_text_length
│   ├── max_text_length
│   ├── min_text_length
│   ├── image_pages              # 含图片页数
│   └── table_pages              # 含表格页数(粗统计)
│
├── StructureProfile             # 文档结构画像
│   ├── has_toc                  # 是否存在目录(Bookmarks)
│   ├── toc_depth
│   ├── toc_entries
│   ├── has_bookmarks
│   ├── heading_levels           # 推测标题层级数量
│   └── estimated_sections       # 预计章节数量
│
├── ContentProfile               # 内容画像
│   ├── primary_language         # zh / en / mixed
│   ├── chinese_ratio
│   ├── english_ratio
│   ├── digit_ratio
│   ├── punctuation_ratio
│   ├── total_characters
│   ├── estimated_tokens              ￥调用Tokenizer。例如Qwen Tokenizer。
│   ├── average_paragraph_length
│   ├── average_sentence_length
│   └── contains_code            # 是否含代码(可选)
│
├── IntegrityProfile             # 完整性检查
│   ├── is_digital_pdf
│   ├── text_extractable
│   ├── damaged_pages
│   ├── empty_pages
│   ├── unreadable_pages
│   └── validation_passed
│
├── ProcessingProfile            # Pipeline策略
│   ├── parser_engine            # PyMuPDF
│   ├── need_layout_analysis
│   ├── need_table_extraction
│   ├── need_image_extraction
│   ├── need_formula_detection
│   ├── chunk_strategy
│   ├── embedding_model
│   └── index_strategy
│
└── ProcessingStatus             # Pipeline状态
    ├── current_stage
    ├── status
    ├── progress
    ├── error_message
    ├── started_at
    ├── finished_at
    └── processing_time_ms
```

# 澄清的需求
1. **输出格式偏好**：
- **JSON 文件**`data/document_info.json`
- **Python dataclass 对象**（内存中传递，可序列化）：**两者都要**，按推荐的

2. **doc_id 生成策略**：
- 文件内容的 **MD5 hash**，按推荐

3. **文档画像保存位置**：
- `data/<doc_id>/` 子目录放该文档的所有产物

4. **数字原生检测**：
- 默认数字原生PDF，但要注意输出DocumentInfo的字段

5. **语言检测**：
- 查看输出
