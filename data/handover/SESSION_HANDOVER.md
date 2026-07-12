# 项目交接文档 — PDF_RAG_Processor

> 日期：2026-07-12
> 用途：给完全没有上下文的后续会话阅读，快速接续工作

---

## 一、项目是什么

这是一个 **PDF → RAG 知识库** 的处理管线（Pipeline），将数字原生 PDF（机械说明书、操作手册、技术文档）逐步转换为可供 RAG 检索的 Chunk + Embedding。

### 整体架构（7 个 Stage）

```
PDF
  │
  ▼
Stage 0: DocumentInfo 提取      ← 已完成
  │
  ▼
Stage 1: (预留/跳过)             ← 未实现，空占位
  │
  ▼
Stage 2: Block Parser (DOM)     ← 已完成
  │
  ▼
Stage 3: Content Cleaning       ← 刚完成 ✅
  │
  ▼
Stage 4: Structure Recovery     ← 下一步❗
  │
  ▼
Stage 5: Chunker
  │
  ▼
Stage 6: Metadata
  │
  ▼
Stage 7: Embedding → Index
```

### 项目目录结构

```
PDF_RAG_Processor/
├── parser/
│   ├── 0_document.py            # Stage 0: 文档信息提取（完整实现）
│   ├── 2_parser/                # Stage 2: Block Parser（子包，完整实现）
│   │   ├── models.py            #   Element/BlockInfo/PageInfo/ParsedDocument
│   │   ├── orchestrator.py
│   │   ├── block_parser.py
│   │   ├── page_parser.py
│   │   ├── image_parser.py
│   │   ├── table_parser.py
│   │   ├── element_builder.py
│   │   └── utils.py
│   ├── 3_cleaner/               # Stage 3: Content Cleaning（子包，刚完成 ✅）
│   │   ├── orchestrator.py
│   │   ├── converter.py
│   │   ├── models.py
│   │   ├── serializer.py
│   │   ├── utils.py
│   │   ├── normalizer/
│   │   │   ├── whitespace.py
│   │   │   └── unicode.py
│   │   └── cleaners/
│   │       ├── header_footer.py
│   │       ├── whitespace.py
│   │       ├── encoding.py
│   │       ├── layout.py
│   │       └── table.py
│   ├── 4_structure.py           # Stage 4: stub
│   ├── 5_chunker.py             # Stage 5: stub
│   ├── 6_metadata.py            # Stage 6: stub
│   └── 7_embedding.py           # Stage 7: stub
├── index/
│   └── vector_store.py          # stub
├── ingest.py                    # stub
├── data/
│   ├── <doc_id>/                # 各文档的处理产物
│   │   ├── document_info.json   # Stage 0 输出
│   │   ├── parsed_document.json # Stage 2 输出
│   │   └── clean_document.json  # Stage 3 输出 ✅
│   └── design/
│       ├── 0_document.md
│       ├── 1_extraction_logic.md
│       ├── 2_BlockParser.md
│       ├── 3_Cleaner.md         # 经过 3 轮 Review 的最终设计
│       └── Stage4_Structure_Recovery_详细规划文档.md
└── tests/
    ├── test_0_document.py
    └── test_2_parser.py
```

---

## 二、已完成的工作

### Stage 2 — Block Parser（DOM 构建）

- 完整的 PDF → ParsedDocument 解析管线
- 支持 Page/Block/Element 三层结构
- Image 提取并保存为 PNG
- Table 检测（bbox + rows + cols + cells）
- SpanInfo 级字体信息保留（供后续标题检测使用）
- `raw_block` 保留 PyMuPDF 原始 dict（方便 debug）
- 测试文件 `tests/test_2_parser.py`
- **后续开发中修改了**：`TableElement` 增加了 `cells: List[List[str]]` 字段（原始单元格内容）

### Stage 3 — Content Cleaning（本轮完成 ✅）

经过 **3 轮设计方案 Review** 后实现，核心设计原则：

1. **Pipeline 插件架构**：每个 Cleaner 实现 `clean(document) -> document` 接口，注册即可
2. **Converter 独立**：先做 ParsedDocument → CleanDocument 类型转换，再跑 Cleaner 链（单一职责）
3. **Normalizer 分离**：Whitespace 和 Unicode 各自独立的 normalizer，Text 和 Table 公用
4. **软删除**：`removed=True` 标记，不真正删除
5. **可追溯**：`cleaning_log` 记录每个操作 + `source_block_ids` 追踪来源

#### 实现的 5 个 Cleaner

| Cleaner | 职责 | 算法 |
|---------|------|------|
| HeaderFooter | 页眉/页脚清洗 | 区域过滤（页面上/下部 10%）+ 跨页连续 N≥3 重复检测 + difflib 相似度≥0.9 + 页码正则 + Logo 区域判定 |
| Whitespace | 空白规范化 | 8 条规则：连续空格折叠、Tab→空格、NBSP→空格、Zero Width 删除、行首尾 trim、连续空行压缩、保留单换行、不改中英间距 |
| Encoding | Unicode 清洗 | NFKC + 中文标点保护名单（。，、；：？！《》——…·），括号不保护 |
| Layout | bbox 修正 | clip_to_page_rect()，所有元素类型（Text/Image/Table）统一处理 |
| Table | 表格单元格清洗 | 调用 whitespace normalizer + 空单元格统一为 "" |

#### 数据模型

```
CleanElement (base)
├── CleanTextElement   (cleaned_text, language, was_header, was_footer)
├── CleanImageElement  (image_id, width, height, image_path)
└── CleanTableElement  (table_id, rows, cols, cleaned_cells)
```

`CleanPageInfo` 统计字段（全部在 Pipeline 执行**后**重新计算）：
- `element_count` — 所有元素（含 removed）
- `active_element_count` — 有效元素（removed=False）
- `removed_element_count` — 删除元素（removed=True）
- `char_count` — 仅统计有效文本

#### 验证结果（298 页中文机械手册）

```
Stage 3: 298 pages, 6541 elements, 0.29s
Active: 6251, Removed: 290 (页眉)
Page stats match element stats ✅
```

---

## 三、当前执行到哪里

**Stage 3 已全部完成，下一步是 Stage 4（Structure Recovery）**。

Stage 4 的详细规划文档已就绪：`data/design/Stage4_Structure_Recovery_详细规划文档.md`

### 已知的待办事项

1. **Stage 4 开发**：从 clean_document.json 中恢复文档结构（标题层级、段落合并、章节拆分）
2. **Stage 5-7**：Chunker、Metadata、Embedding
3. **ingest.py**：目前是 stub，需要串联整个管线
4. **测试用例**：目前只有 Stage 0 和 Stage 2 的测试，缺少 Stage 3 的单元测试
5. **处理非单栏 PDF**：当前所有阶段假设单栏 PDF，未来需支持双栏

---

## 四、踩过的坑（以后不要再踩）

### 🔴 坑 1：CleanElement 的继承体系（第一轮 Review）

**问题**：最初设计用扁平的 `CleanElement`（只有 `cleaned_text` 字段），但 Stage 2 的 `Element` 有 `TextElement` / `ImageElement` / `TableElement` 三个子类，每个有不同的专有字段。扁平结构会丢失 Image 的 `image_path`、Table 的 `rows/cols`。

**教训**：**数据模型的设计必须和上下游对齐**，不要为了"看起来简单"丢掉字段。最终方案采用**平行继承体系**，每个子类独立保留所有字段。

### 🔴 坑 2：Table 单元格内容的阶段归属

**问题**：设计文档说 TableCleaner 要做 `空单元格 → ""` 等清洗。但 Stage 2 的 `TableElement` 只有 `rows/cols`，**没有单元格内容**！`table.extract()` 的结果被丢弃了。

**教训**：**跨阶段的数据依赖必须在设计阶段就确认**。最终方案回改 Stage 2，在 `TableElement` 中新增 `cells: List[List[str]]` 保存原始单元格。

### 🔴 坑 3：Stats 在 Cleaner 执行前计算（bug）

**问题**：Converter 在 Cleaner 执行之前就计算了 `CleanPageInfo` 的统计（那时所有 `removed=False`），导致 `removed_element_count` 始终为 0。

**教训**：**初始值的状态取决于执行时机**。修复方式：在 Pipeline 执行完毕后 `_recalculate_page_stats()` 重新计算。设计文档也增加了这条修正。

### 🟡 坑 4：Unicode 保护名单在 NFKC 后检查无效

**问题**：最初实现是先对整个字符串做 NFKC，然后遍历结果检查是否在保护名单中。但 NFKC 已经把 `：`（U+FF1A）转成了 `:`（U+003A），保护名单中查 `:` 当然查不到，保护失效。

**教训**：**NFKC 保护名单的检查必须在 NFKC 之前，基于原始字符**。最终算法：**逐字符处理**，如果原字符在保护名单中就直接保留原字符，否则才应用 NFKC。

### 🟡 坑 5：不同 Unicode 字符的 NFKC 行为不同

**问题**：不是所有全角字符都会被 NFKC 转换。例如 `【】（U+3010/3011）` 是 CJK 符号，不是 Fullwidth Form（U+FF00-FF5E），NFKC **不会**把它们变成 `[]`。但设计文档的表格里写成 `【】 → []`。

**教训**：**写设计文档时不要猜测 Unicode 行为，要实测**。修正：设计文档的字符转换表已更正，【】保持原样。

### 🟡 坑 6：`parser/3_cleaner.py` 与 `parser/3_cleaner/` 冲突

**问题**：旧的占位文件 `parser/3_cleaner.py` 和新的子包 `parser/3_cleaner/` 同时存在时，Python 会优先加载 `.py` 文件，导致新的子包无法导入。

**教训**：**创建子包前必须删除同名的 `.py` 文件**。实现第 3 步时要先 `rm parser/3_cleaner.py`。

### 🟡 坑 7：序列化时区分元素类型

**问题**：`CleanTextElement` / `CleanImageElement` / `CleanTableElement` 序列化到 JSON 后，反序列化时需要用字段区分类型。

**教训**：**每个子类序列化时写入 `element_type`（"text"/"image"/"table"）**，反序列化时通过 TYPE_MAP 映射回正确的子类构造函数。

### 🟢 坑 8：HeaderFooter 区域与内容检测需要两层算法

仅靠位置（页面上部 10%）不够——有些页面顶点附近有正文内容。仅靠内容重复也不够——不知道哪些区域可能包含页眉。

**教训**：**两层过滤更可靠**：先区域过滤缩小候选范围，再对候选内容做跨页重复检测。

---

## 五、如何接续工作

### 快速上手

```bash
# 1. 验证 Stage 3 可以运行
cd PDF_RAG_Processor
python -c "
import importlib
orch = importlib.import_module('parser.3_cleaner.orchestrator')

# 测试 Normalizer
wn = importlib.import_module('parser.3_cleaner.normalizer.whitespace')
un = importlib.import_module('parser.3_cleaner.normalizer.unicode')
assert wn.normalize_whitespace('A    B') == 'A B'
assert un.normalize_unicode('１２３') == '123'
print('Normalizer OK')
"

# 2. 端到端运行
python -c "
from pathlib import Path
import importlib
doc_mod = importlib.import_module('parser.0_document')
doc_mod.setup_logging('INFO')
parser_mod = importlib.import_module('parser.2_parser.orchestrator')
parsed = parser_mod.parse_document(Path('data/<your-pdf>.pdf'))
orch = importlib.import_module('parser.3_cleaner.orchestrator')
clean_doc = orch.run_clean_pipeline(parsed)
"

# 3. 查看 clean_document.json
python -c "
import json
with open('data/<doc_id>/clean_document.json') as f:
    data = json.load(f)
print(f'{len(data[\"pages\"])} pages, {len(data[\"elements\"])} elements')
"
```

### 下一步：Stage 4 Structure Recovery

设计文档在 `data/design/Stage4_Structure_Recovery_详细规划文档.md`，主要工作：
- 从 `clean_document.json` 读取 `CleanElement[]`
- 通过字体/字号/位置规则识别标题层级
- 将扁平的 Element 列表组织成章节树
- 输出 `StructuredDocument`

### 关键文件速查

| 文件 | 作用 |
|------|------|
| `parser/3_cleaner/models.py` | CleanElement 所有数据类 |
| `parser/3_cleaner/orchestrator.py` | Pipeline 编排（8 步） |
| `parser/3_cleaner/converter.py` | ParsedDocument → CleanDocument |
| `parser/3_cleaner/serializer.py` | JSON 持久化/反序列化 |
| `parser/3_cleaner/cleaners/header_footer.py` | 最复杂的 Cleaner（两层算法） |
| `data/design/3_Cleaner.md` | 经过 3 轮 Review 的最终设计 |
| `data/design/Stage4_Structure_Recovery_详细规划文档.md` | 下一步的设计文档 |
