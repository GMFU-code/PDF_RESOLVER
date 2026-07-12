# 工具安装清单

> 项目: PDF_RAG_Processor
> 日期: 2026-07-11

## 已安装的工具

### 1. PyMuPDF (fitz)

| 项目 | 内容 |
|------|------|
| **名称** | PyMuPDF |
| **用途** | PDF 文档读取、元数据提取、文本提取、图片检测、目录(TOC)提取 |
| **版本** | 1.28.0 |
| **安装路径** | `d:\software\python3.13.7\python3.11\lib\site-packages\` |
| **安装命令** | `pip install pymupdf` |
| **文档** | https://pymupdf.readthedocs.io/ |

### 2. Python 标准库（无需安装）

| 模块 | 用途 |
|------|------|
| `hashlib` | MD5 (doc_id) + SHA256 (文件校验) |
| `json` | DocumentInfo 序列化/反序列化 |
| `logging` | 结构化日志 |
| `pathlib` | 跨平台路径操作 |
| `re` | 正则表达式（语言检测、文本分析等） |
| `dataclasses` | 数据类定义（DocumentInfo 及其子 Profile） |
| `datetime` | 时间戳处理 |
| `time` | 耗时统计 |
| `os` | 文件系统操作、时间戳读取 |
| `argparse` | CLI 参数解析 |

## Pipeline 策略说明

| 配置项 | 当前值 | 说明 |
|--------|--------|------|
| parser_engine | PyMuPDF | 数字原生 PDF 解析引擎 |
| need_layout_analysis | False | 单栏 PDF 不需要版面分析 |
| need_table_extraction | False | 后续阶段决定 |
| need_image_extraction | False | 后续阶段决定 |
| need_formula_detection | False | 后续阶段决定 |
| chunk_strategy | (待定) | 后续阶段填充 |
| embedding_model | (待定) | 后续阶段填充 |
| index_strategy | (待定) | 后续阶段填充 |

## Token 估算说明

当前使用启发式估算：中文 ≈ 1.5 tokens/char，英文 ≈ 1.3 tokens/word。
设计文档建议使用 Qwen Tokenizer 进行精确估算，可在后续阶段替换。
