# 第三步：Content Cleaning（内容清洗）
目标：在不改变文档语义的前提下，消除 PDF 带来的噪声，把解析结果转换成干净、统一、稳定的数据
注意：第三步**不是 NLP**。
不做：摘要、实体识别、关键词提取、标题识别（建议放第四步）、Chunk
第三步只做：Normalize（规范化）

# 第三步输入输出
输入：
```text
ParsedDocument
│
├── DocumentInfo
├── PageInfo
├── BlockInfo
└── Element
```

输出：
```text
CleanDocument
│
├── DocumentInfo
├── PageInfo
└── CleanElement[]
```
这里开始，后续所有模块只操作 CleanElement。Raw Block 不再修改。

# 第三步的目录结构
```text
parser/

├── 3_cleaner/
│
├── __init__.py
│
├── orchestrator.py
│
├── models.py
│
├── text_cleaner.py
│
├── layout_cleaner.py
│
├── header_footer_cleaner.py
│
├── whitespace_cleaner.py
│
├── encoding_cleaner.py
│
├── table_cleaner.py
│
└── utils.py
```
每个 Cleaner，一个职责。

# 第三步处理流程
```text
ParsedDocument
        │
        ▼
HeaderFooterCleaner
        │
        ▼
WhitespaceCleaner
        │
        ▼
EncodingCleaner
        │
        ▼
LayoutCleaner
        │
        ▼
TableCleaner
        │
        ▼
CleanDocument
```

# 第一类：Header / Footer Cleaner
目标：删除  第 5 页、Page 5、版权所有、ABB Ltd.、Confidential等 这些没有Embedding价值的元素。
规则：连续 N 页位置相同内容高度重复的即可删除。
注意：这里只标记 removed=True，不要真正删除，方便debug。

# 第二类：Whitespace Cleaner
统一空白：
例如：`Motor      Speed` --> `Motor Speed`
再例如：
```text
安全

注意
```
这样的要保持
不要跨段合并。
主要处理：多个空格、Tab、连续空行、不可见字符、NBSP、Zero Width Space

# 第三类：Encoding Cleaner
解决PDF乱码问题
例如：`（） 【】 全角： 半角 Unicode` 统一。
例如：`ＡＢＣ` --> `ABC`；`１２０` --> `120`；建议统一Unicode NFC。

# 第四类：Layout Cleaner
注意这里不是结构恢复，只是做结构规范。
对 TextElement、ImageElement、TableElement 统一处理：
  - bbox 超出页面边界（x0<0, y0<0, x1>page.width, y1>page.height）
  - clip_to_page_rect() 修正，不删除

# 第五类：Table Cleaner
这里只规范Table
例如：统一  `空单元格` --> `""`
统一换行、统一Markdown格式
不要理解表格。

# CleanElement 怎么设计？
不要修改Element，而是建立新的对象。
例如：
```text
CleanElement
│
├── element_id
├── source_block_id
├── page_no
├── element_type
├── cleaned_text
├── bbox
├── removed
└── cleaning_log
```
例如：
```text
cleaning_log

↓

[
 remove_header,

 normalize_space,

 unicode_nfc
]
```
以后debug方便。

# 是否保留原始数据？
必须保留，建议 ParsedDocument 永远只读。
Cleaner 生成新的 CleanDocument ，不要修改 ParsedDocument 。

# 第三步结束后的数据
建议：
```text
CleanDocument

├── DocumentInfo

├── PageInfo

└── CleanElements

      Text

      Table

      Image
```
这时候文本已经没有：页眉、页脚、多余空格、编码异常、无意义字符。
但也还没有章节信息，这是第四步的工作。

# 优化建议
相比很多 RAG 项目，我建议把第三步定义为一个**规则链（Rule Pipeline）**，而不是多个相互调用的函数：
```text
CleanPipeline
│
├── HeaderFooterCleaner
├── WhitespaceCleaner
├── EncodingCleaner
├── LayoutCleaner
└── TableCleaner
```

每个 Cleaner 都实现统一接口，例如：
```python
clean(document) -> document
```

这样以后新增规则（例如 `UnitNormalizer`、`OCRNoiseCleaner`、`SymbolCleaner`）时，只需要注册到 Pipeline 中即可，无需修改已有代码。这种插件式规则链也是很多企业级 ETL 和文档处理系统常用的设计方式。


---
# 需求澄清
整体评价：**这一轮 Review 非常到位。**

其中 **1、2、3、6、7** 我认为属于**必须在开发前确定的设计**；**4、5、8、9、10、11** 属于实现细节，也建议在设计文档中明确。

下面逐条给出我的最终设计决策。

---

# 1. CleanElement 与 Element 的关系

**接受你的建议。**

不采用一个扁平 `CleanElement`，而采用**平行继承体系**。

```text
Element
├── TextElement
├── ImageElement
└── TableElement

↓

CleanElement
├── CleanTextElement
├── CleanImageElement
└── CleanTableElement
```

对应关系：

```
TextElement  → CleanTextElement
ImageElement → CleanImageElement
TableElement → CleanTableElement
```

原因：

- 避免丢失 Image/Table 专有字段。
    
- 后续 Stage4 不需要再回查 Stage2。
    

这是最终方案。

---

# 2. TableCleaner 如何处理表格内容

这一条需要修正我之前的方案。

**最终方案：**

第二步的 `TableParser` 就应该完成**结构化提取**。

也就是说：

```text
PDF
 ↓
TableParser
 ↓
TableElement
    ├── rows
    ├── cols
    ├── cells   ← 新增
    └── bbox
```

其中：

```python
cells: List[List[str]]
```

保存原始单元格。

第三步：

只负责：

```
cells
 ↓
clean_cells()
 ↓
CleanTableElement.cleaned_cells
```

例如：

- 去除 NBSP
    
- 去除多余空格
    
- 去除空字符串
    
- 统一换行
    

**Markdown 转换放第四步（Structure）或第五步（Chunk）**，而不是第三步。

---

# 3. Header/Footer 判定标准

这里直接固化规则。

```text
连续页数(N)：>=3

位置容差：5 pt

文本相似度：>=0.9

算法：
difflib.SequenceMatcher
```

页码采用正则：

```python
r"^\s*(\d+|[—–-]?\s*\d+\s*[—–-]?)\s*$"
```

对于：

```
Page 5
5
—5—
- 5 -
```

全部识别。

另外：

Stage2 的：

```
is_header=False

is_footer=False
```

只是初始化。

真正判断：

**完全由第三步重新计算。**

---

# 4. Image Cleaner 怎么处理

你的建议我接受。

Pipeline 明确：

|Cleaner|ImageElement|
|---|---|
|HeaderFooterCleaner|可能 removed|
|WhitespaceCleaner|Skip|
|EncodingCleaner|Skip|
|LayoutCleaner|检查 bbox|
|TableCleaner|Skip|

所以：

如果 Logo 位于 Header 区域：

```
ImageElement.removed=True
```

---

# 5. 中文空白规则

直接固定规则：

```
① 连续空格 → 一个空格

② Tab → 一个空格

③ NBSP → 空格

④ Zero Width → 删除

⑤ 行首尾空格 → 删除

⑥ 连续空行≥2 → 保留两个换行

⑦ 保留单个 \n

⑧ 不主动修改中英文之间空格
```

最后一条很重要。

例如：

```
PDF文件
```

和

```
PDF 文件
```

属于**排版风格**。

第三步不要改。

---

# 6. CleanDocument 的 PageInfo

这一条我采纳你的第一个方案。

重新生成：

```
CleanPageInfo
```

结构：

```
CleanPageInfo

↓

element_ids
```

而不是：

```
block_ids
```

关系变成：

```
ParsedDocument

PageInfo
 └── block_ids

↓

CleanDocument

CleanPageInfo
 └── element_ids
```

避免引用失效。

---

# 7. Split / Merge ID

这里直接定义规则。

### 1:1

```
clean_<block_id>
```

例如：

```
clean_blk_000123
```

---

### Split

```
clean_<block_id>_<seq>
```

例如：

```
clean_blk_000123_01

clean_blk_000123_02
```

---

### Merge

```
clean_<first_block>_merged
```

例如：

```
clean_blk_000123_merged
```

同时：

新增：

```python
source_block_ids: List[str]
```

不要只保存：

一个：

```
source_block_id
```

---

# 8. NFC / NFKC

这一点你说得完全正确。

我的上一版有错误。

最终采用：

```
NFKC
```

原因：

机械说明书：

大量：

```
ＡＢＣ

１２３

㎡

㎜
```

都需要统一。

但：

增加：

保护名单。

例如：

```
。

，

、

《》
```

保持。

---

# 9. LayoutCleaner 的修正

明确：

超出定义：

```
bbox.x0<0

bbox.y0<0

bbox.x1>page.width

bbox.y1>page.height
```

修正：

```
clip_to_page_rect()
```

例如：

```
(-5,100,620,300)

↓

(0,100,595,300)
```

不删除。

---

# 10. Image/Table Pass-through

明确：

|Cleaner|Image|Table|
|---|---|---|
|HeaderFooter|Header Logo 可 removed|Skip|
|Whitespace|Skip|Skip|
|Encoding|Skip|Cells Only|
|Layout|bbox|bbox|
|TableCleaner|Skip|Clean Cells|

以后：

所有 Cleaner：

都有：

Pass-through。

---

# 11. 测试策略

这一点必须补充。

建议：

```
tests/

test_header_footer.py

test_whitespace.py

test_encoding.py

test_layout.py

test_table.py

test_pipeline.py
```

集成测试：

至少准备：

五类 PDF：

- 普通文字
    
- 图文混排
    
- 含页眉页脚
    
- 含复杂表格
    
- 机械设备说明书（综合场景）
    

验证：

- 清洗结果
    
- 删除标记
    
- ID 映射
    
- PageInfo 引用
    
- 表格内容
    
- 图片路径
    

---

## 最终结论

经过这轮修正后，我认为**第三步的职责可以最终固化为一句话**：

> **第三步（Content Cleaning）是一个"无损规范化（Lossless Normalization）"阶段。它只做清洗和标准化，不改变文档结构、不进行语义推断、不做章节恢复。所有修改都可追溯，所有原始数据都可回溯，所有 ID 映射都保持稳定，为第四步 Structure Recovery 提供一致、干净且完整的输入。**

这是企业级文档处理流水线最重要的设计原则之一，也是后续 Chunk、Embedding 和知识库质量稳定的基础。



---
# 第二次问题澄清
我重新审查第三步设计方案，这 6 个问题中：

|编号|是否存在|严重程度|处理|
|---|---|---|---|
|1|✅ 存在|🔴 必须修正|修改 Pipeline 架构|
|2|✅ 存在|🔴 必须修正|统一文本规范化入口|
|3|✅ 存在|🟡 阶段依赖|回补 Stage2|
|4|✅ 存在|🟡 必须补充|增加持久化设计|
|5|✅ 存在|🟡 必须补充|明确 CleanPageInfo|
|6|✅ 存在|🟢 需要修正|修正 Unicode 策略|

下面给出修正后的第三步设计方案。

---

# 问题1：ParsedDocument → CleanDocument 转换位置

## 原设计问题

原设计：

```text
ParsedDocument
      |
      ▼
HeaderFooterCleaner
      |
      ▼
CleanDocument
```

存在职责混乱：

HeaderFooterCleaner 同时：

1. 创建 CleanElement
    
2. 执行 Header/Footer 清洗
    

违反单一职责。

---

# 修正方案

增加一个独立转换阶段：

```text
ParsedDocument
        |
        ▼
ModelConverter
        |
        ▼
CleanDocument
        |
        ▼
Cleaner Pipeline
        |
        ▼
CleanDocument
```

---

## 新 Pipeline

最终：

```text
Stage2

ParsedDocument
        |
        |
        ▼

ConvertToCleanModel

        |
        ▼

CleanDocument
        |
        |
        ▼

HeaderFooterCleaner

        |
        ▼

WhitespaceCleaner

        |
        ▼

EncodingCleaner

        |
        ▼

LayoutCleaner

        |
        ▼

TableCleaner

        |
        ▼

CleanDocument
```

---

# Converter 映射规则

ModelConverter 负责 Element → CleanElement 的 1:1 映射：

| 源 (Element) | 目标 (CleanElement) | 映射方式 |
|---|---|---|
| `TextElement.element_id` | `CleanTextElement.element_id` | 直接复制 |
| `TextElement.page_no` | `CleanTextElement.page_no` | 直接复制 |
| `TextElement.bbox` | `CleanTextElement.bbox` | 直接复制 |
| `TextElement.text` | `CleanTextElement.cleaned_text` | 直接复制（后续 Cleaner 修改） |
| `TextElement.language` | `CleanTextElement.language` | 直接复制 |
| — | `CleanTextElement.was_header` | 初始 `False`（HeaderFooterCleaner 设置） |
| — | `CleanTextElement.was_footer` | 初始 `False`（HeaderFooterCleaner 设置） |
| — | `CleanTextElement.removed` | 初始 `False`（Cleaner 可改为 `True`） |
| — | `CleanTextElement.cleaning_log` | 初始 `[]`（Cleaner 逐步追加） |
| — | `CleanTextElement.source_block_ids` | `[block_id]`（1:1 映射时） |
| `ImageElement.*` | `CleanImageElement.*` | 同上模式，所有字段直接复制 |
| `TableElement.*` | `CleanTableElement.*` | 同上模式，`cells` → `cleaned_cells` |

关键规则：
- `source_block_ids` 在 1:1 映射时固定为 `[block_id]`（长度为 1 的列表），由 Split / Merge 场景自然扩展
- `was_header` / `was_footer` 不从 Stage2 继承，统一初始化为 `False`，由 HeaderFooterCleaner 重新计算
- `removed` 初始为 `False`，仅 Cleaner 在判定后可改为 `True`
- `cleaning_log` 初始为空列表，每个 Cleaner 在操作后 append 标签

---

# 新增文件

第三步目录：

```text
parser/
└── 3_cleaner/

    ├── orchestrator.py

    ├── converter.py        # 新增

    ├── models.py

    ├── header_footer_cleaner.py

    ├── whitespace_cleaner.py

    ├── encoding_cleaner.py

    ├── layout_cleaner.py

    ├── table_cleaner.py

    └── utils.py
```

---

# 所有 Cleaner 接口统一

全部：

```python
clean(document: CleanDocument)
        |
        ▼
CleanDocument
```

不允许：

```python
ParsedDocument → CleanDocument
```

发生在 Cleaner 内。

---

# 问题2：Table Cleaner 与 Whitespace 重复

## 原设计问题

存在重复。

例如：

TableCleaner：

```text
去空格
去NBSP
去零宽字符
```

WhitespaceCleaner：

也做：

```text
去空格
去NBSP
去零宽字符
```

以后规则修改会分裂。

---

# 修正方案

采用：

## 方案B（推荐）

抽取公共 Normalizer。

新增：

```text
utils/

text_normalizer.py
```

---

结构：

```text
WhitespaceCleaner

        |
        ▼

TextNormalizer.normalize()

        ▲

        |

TableCleaner
```

---

统一入口：

```python
normalize_text(text)
```

负责：

- 空格
    
- Tab
    
- NBSP
    
- Zero Width
    
- Unicode
    

---

所以：

## WhitespaceCleaner

处理：

TextElement

调用：

```python
normalize_text()
```

## TableCleaner

处理：

cells

调用：

```python
normalize_text()
```

不存在重复。

---

# 问题3：Table cells 是否回改 Stage2

## 存在。

这是 Stage2 设计遗漏。

原因：

TableCleaner 必须知道：

```python
cells
```

否则无法工作。

---

# Stage2 修改：

## TableElement 增加：

```python
TableElement

    table_id

    bbox

    rows

    cols

    cells: List[List[str]]
```

---

## table_parser.py 修改：

原：

```python
rows=len(table.extract())
```

改：

```python
cells = table.extract()

rows=len(cells)

cols=max(
    len(row)
    for row in cells
)
```

保存：

```python
cells=cells
```

---

## element_builder.py

增加：

```python
TableElement(
    cells=block.cells
)
```

---

## Stage3 开发前置任务：

增加：

```
Task 0:

Update Stage2 TableElement

Update parser tests

Regenerate parsed_document.json
```

---

# 问题4：CleanDocument 持久化

## 原设计缺失。

补充。

目录：

```text
data/

└── <doc_id>/

    ├── document_info.json

    ├── parsed_document.json

    └── clean_document.json   ⭐新增
```

---

# JSON结构

例如：

```json
{
 "document_id":"xxx",

 "pages":[],

 "elements":[
   {
    "element_type":"text",
    "element_id":"clean_blk_001",
    "cleaned_text":"xxx"
   }
 ]
}
```

---

# 反序列化

依靠：

```json
element_type
```

例如：

```json
{
"type":"text"
}
```

恢复：

```python
CleanTextElement
```

---

类型映射：

```python
{
"text":CleanTextElement,

"image":CleanImageElement,

"table":CleanTableElement
}
```

---

# Stage4 输入

固定：

```text
Stage4 Structure

读取：

clean_document.json
```

不是：

parsed_document.json。

---

# 问题5：CleanPageInfo 定义

存在。

需要明确。

---

最终：

```python
CleanPageInfo

page_id

page_no

width

height

bbox

reading_direction

element_ids

element_count

text_count

image_count

table_count

char_count
```

---

统计：

全部重新计算。

原因：

Clean 后：

可能：

删除：

页眉

Logo

空文本。

所以：

旧统计失效。

---

例如：

原：

```text
text_block_count=20
```

清洗：

删除页眉：

```text
18
```

应该反映真实状态。

---

# 问题6：NFKC保护策略

存在。

之前定义不准确。

---

最终方案：

采用：

## 两级策略

---

## 第一层：

NFKC

处理：

全角数字：

```text
１２３
```

↓

```text
123
```

英文：

```text
ＡＢＣ
```

↓

```text
ABC
```

---

## 第二层：

中文标点保护。

定义：

```python
NFKC_SAFE_CHARS = {

"。",

"，

",

"、",

"；",

"：",

"？",

"！",

"《",

"》",

"——",

"…",

"·"

}
```

---

但是：

括号：

不保护。

即：

```text
（）
```

↓

```text
()
```

原因：

机械文档中：

括号通常表示：

编号、参数。

半角更适合检索。

---

最终：

转换：

|字符|结果|
|---|---|
|Ａ|A|
|１２|12|
|（）|()|
|【】|[]|
|：|:|
|；|;|
|。|。|
|，|，|
|《》|《》|

---

# 修正后的第三步最终架构

```text
ParsedDocument

      |
      ▼

Converter

      |
      ▼

CleanDocument

      |
      |
      ▼

Cleaner Pipeline


HeaderFooterCleaner

WhitespaceCleaner

EncodingCleaner

LayoutCleaner

TableCleaner


      |
      ▼


clean_document.json
```

---

# 最终设计原则修正

第三步最终定义：

> **Stage3 不负责创建语义结构，只负责将 Stage2 的原始解析结果转换为稳定、可追踪、无损的 CleanDocument。模型转换独立完成，所有 Cleaner 只修改 CleanDocument。所有文本规范化逻辑集中管理，Text、Table 共用 Normalizer。CleanDocument 作为 Stage4 唯一输入。**

经过这次修正，第三步设计和第二步的架构已经闭环，不存在数据丢失、职责混乱和阶段依赖不明确的问题。


---
# 第三次需求澄清
我重新审查第三步设计方案，这 6 个问题**全部存在**，其中：

- **#1、#2 属于实现前必须修正的问题**
    
- **#3、#4、#5、#6 属于设计文档一致性问题**
    

下面给出最终修正版。

---

# 问题1：TextNormalizer 与 WhitespaceCleaner / EncodingCleaner 职责边界

## 问题确认

存在。

当前设计：

```
WhitespaceCleaner
        |
        ↓
normalize_text()

EncodingCleaner
        |
        ↓
normalize_text()
```

导致：

- Whitespace 做 Unicode
    
- Encoding 又做 Unicode
    
- 重复处理
    

职责不清。

---

# 最终方案：拆分 Normalizer

不再使用：

```
normalize_text()
```

改为：

```
text_normalizer/
│
├── whitespace.py
└── unicode.py
```

---

目录调整：

```text
parser/
└── 3_cleaner/

    ├── orchestrator.py
    ├── converter.py

    ├── cleaners/
    │
    │── header_footer_cleaner.py
    │── whitespace_cleaner.py
    │── encoding_cleaner.py
    │── layout_cleaner.py
    │── table_cleaner.py
    │
    └── normalizer/
        │
        ├── whitespace.py
        └── unicode.py
```

---

## WhitespaceCleaner

只负责：

```python
normalize_whitespace(text)
```

处理：

```
Tab
连续空格
NBSP
Zero Width Space
行首尾空白
连续空行
```

不处理：

```
NFKC
全角字符
Unicode
```

---

## EncodingCleaner

只负责：

```python
normalize_unicode(text)
```

处理：

```
NFKC
全角数字
全角英文
特殊Unicode
```

不处理：

```
空格
换行
Tab
```

---

最终 Pipeline：

```
Converter

↓

HeaderFooterCleaner

↓

WhitespaceCleaner

↓

EncodingCleaner

↓

LayoutCleaner

↓

TableCleaner
```

职责完全隔离。

---

# 问题2：HeaderFooterCleaner 空间判定算法

## 问题确认

存在。

之前只有：

```
重复文本判断
```

没有：

```
空间区域判断
```

实现会产生歧义。

---

# 最终设计

采用：

## 第一层：区域过滤

定义页面区域：

```python
HEADER_RATIO = 0.10
FOOTER_RATIO = 0.10
```

即：

页面高度：

```
842pt
```

那么：

页眉：

```
0 ~ 84pt
```

页脚：

```
758 ~ 842pt
```

---

计算：

```python
header_zone = (
    0,
    page.height * 0.1
)


footer_zone = (
    page.height * 0.9,
    page.height
)
```

---

判断：

Element bbox：

```python
center_y =
(y0+y1)/2
```

如果：

```
center_y < header_zone.bottom
```

进入页眉候选。

如果：

```
center_y > footer_zone.top
```

进入页脚候选。

---

# 第二层：重复判断

候选元素：

满足：

```
连续页 >=3

位置误差 <=5pt

文本相似度 >=0.9
```

才标记：

```
was_header=True

removed=True
```

---

# 图片 Logo 判断

ImageElement：

没有文本。

所以：

采用：

bbox 中心点区域判断。

例如：

Logo：

```
center_y=22
```

属于：

```
HEADER_ZONE
```

如果该区域已经存在匹配 Header：

则：

```
removed=True
```

---

最终 HeaderFooterCleaner：

流程：

```
所有Element

↓

区域过滤

↓

重复检测

↓

TextElement:
    was_header/footer

ImageElement:
    removed

↓

输出
```

---

# 问题3：TextNormalizer 文件位置

## 问题确认

存在。

之前：

```
utils.py
```

和：

```
utils/text_normalizer.py
```

冲突。

---

# 最终目录

采用：

独立 package。

原因：

Normalizer 后续会扩展：

例如：

```
unit_normalizer
symbol_normalizer
number_normalizer
```

所以：

不要塞进 utils.py。

最终：

```text
parser/
└── 3_cleaner/

    ├── cleaners/

    ├── normalizer/
    │
    │── __init__.py
    │── whitespace.py
    │── unicode.py

    └── utils.py
```

---

导入：

```python
from normalizer.whitespace import normalize_whitespace

from normalizer.unicode import normalize_unicode
```

---

# 问题4：source_block_id 单复数

## 问题确认

存在。

之前定义不一致。

---

# 最终统一：

删除：

```python
source_block_id
```

全部使用：

```python
source_block_ids: List[str]
```

---

即使：

1:1：

也是：

```json
{
 "source_block_ids":[
    "block_001"
 ]
}
```

---

Split:

```json
{
 "source_block_ids":[
    "block_001"
 ]
}
```

---

Merge:

```json
{
 "source_block_ids":[
    "block_001",
    "block_002"
 ]
}
```

统一。

---

# 问题5：removed 元素是否计数？

## 问题确认

存在。

需要明确。

---

# 最终采用方案 A

保留完整信息。

CleanPageInfo:

```python
CleanPageInfo

page_no

element_ids

element_count

active_element_count

removed_element_count

text_count

image_count

table_count

char_count
```

---

定义：

## element_count

全部：

包括：

```
removed=True
```

---

## active_element_count

有效：

```
removed=False
```

---

## char_count

只统计：

有效文本。

即：

```
removed=False
```

例如：

页眉：

```
Manual V2
```

不会计入。

---

原因：

- element_count 用于审计
    
- active_element_count 用于下游处理
    

---

# 问题6：CleanTextElement 是否保留 Header/Footer 字段？

## 问题确认

存在。

---

# 最终设计

CleanTextElement：

```python
CleanTextElement

element_id

source_block_ids

page_no

bbox


cleaned_text

language


was_header

was_footer


cleaning_log
```

---

#### CleanImageElement：

```python
CleanImageElement

element_id

source_block_ids

page_no

bbox

removed

cleaning_log

image_id

width

height

image_path
```

#### CleanTableElement：

```python
CleanTableElement

element_id

source_block_ids

page_no

bbox

removed

cleaning_log

table_id

rows

cols

cleaned_cells: List[List[str]]
```

注意：Table Cleaner 输出的清洗后单元格用 `cleaned_cells` 而非 `cells`，原因：
- Stage2 `TableElement.cells` 保留原始单元格内容（不可变）
- Stage3 `CleanTableElement.cleaned_cells` 存储清洗后的内容
- 与 `CleanTextElement.cleaned_text` 命名一致

---

注意：

不用：

```
is_header
is_footer
```

原因：

Stage2:

```
is_header
```

表示：

原始语义判断。

---

Stage3:

```
was_header
```

表示：

Cleaner发现：

"它曾经是页眉"

---

例如：

```json
{
"text":"Company Confidential",

"was_header":true,

"removed":true
}
```

---

# is_title 如何处理？

删除。

原因：

标题识别属于：

Stage4 Structure Recovery。

所以：

CleanTextElement：

不包含：

```
is_title
```

---

# 额外问题：错误处理（评审最后提到）

这个确实缺失。

补充。

---

所有 Cleaner：

统一异常模型：

```python
CleanerResult
```

例如：

```python
{
 success:true,

 cleaner:"WhitespaceCleaner",

 processed_count:120,

 error:null
}
```

---

异常：

不终止整个 Pipeline。

例如：

某个表格：

解析失败：

记录：

```json
{
"type":"table_clean_error",
"element_id":"table_001"
}
```

继续处理。

---

# 修正后的第三步最终结构

```text
parser/
└── 3_cleaner/

    ├── orchestrator.py

    ├── converter.py

    ├── models.py


    ├── cleaners/

    │   ├── header_footer.py
    │   ├── whitespace.py
    │   ├── encoding.py
    │   ├── layout.py
    │   └── table.py


    ├── normalizer/

    │   ├── whitespace.py
    │   └── unicode.py


    ├── utils.py               # ID 生成 (generate_clean_id / make_clean_element_id)、日志配置
    └── serializer.py          # 持久化：save_clean_document() / load_clean_document()
```

---

# 最终第三步设计原则（修正版）

> Stage3 Content Cleaning 是一个基于 CleanDocument 的无损规范化阶段。Model Conversion 独立完成，Cleaner 只负责单一清洗职责。Whitespace 与 Unicode 规范化完全分离，所有文本规则集中管理。Header/Footer 通过空间区域过滤 + 跨页重复检测确定。所有 CleanElement 保留来源映射，所有删除操作采用软删除，保证数据可追溯。CleanDocument 作为 Stage4 唯一输入。

