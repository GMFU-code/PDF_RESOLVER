# Stage4 Structure Recovery 详细规划文档

版本：V3.0\
项目：PDF → RAG Knowledge Base Pipeline\
阶段：Stage4 Structure Recovery（文档结构恢复）

------------------------------------------------------------------------

# 一、为什么做（Why）

## 1.1 Stage4在整体Pipeline中的位置

整体流程：

PDF

↓

Stage0 DocumentInfo

↓

Stage2 Document Parser

↓

Stage3 Content Cleaning

↓

Stage4 Structure Recovery

↓

Stage5 Chunk

↓

Stage6 Metadata

↓

Embedding

↓

Vector DB

↓

RAG

------------------------------------------------------------------------

## 1.2 当前阶段存在的问题

Stage3 Content Cleaning之后，已经完成：

-   文本清洗
-   页眉页脚去除
-   编码统一
-   表格基础保留
-   图片基础保留

但是输出仍然是平铺结构：

CleanDocument：

-   TextElement
-   ImageElement
-   TableElement

缺少：

1.  标题关系
2.  章节层级
3.  内容归属
4.  图片和表格上下文
5.  文档语义结构

例如：

原始文档：

    1 公差基础

    公差定义...

    1.1 尺寸公差

    尺寸允许范围...

    图1 公差示意图

    表1 公差等级

如果没有Stage4：

    Text
    Text
    Text
    Image
    Table

RAG无法知道：

    表1属于1.1章节
    图片解释的是哪部分内容
    文本属于哪个知识主题

------------------------------------------------------------------------

## 1.3 Stage4目标

Stage4的目标：

将：

    CleanDocument

转换为：

    StructuredDocument

并生成：

    reconstructed_document.md

用于人工检查解析效果。

最终实现：

    理解PDF结构
    +
    恢复文档结构
    +
    生成可验证结果

------------------------------------------------------------------------

# 二、做什么（What）

Stage4包含以下功能模块。

------------------------------------------------------------------------

# 2.1 文档阅读顺序恢复

目标：

恢复PDF真实阅读顺序。

输入：

CleanElement列表

输出：

OrderedElement列表

处理：

-   页面排序
-   坐标排序
-   多栏布局处理

------------------------------------------------------------------------

# 2.2 标题识别 Heading Detection

目标：

识别：

-   一级标题
-   二级标题
-   三级标题

例如：

    1

    1.1

    1.1.1

生成：

HeadingElement。

------------------------------------------------------------------------

# 2.3 标题层级恢复

根据：

-   编号
-   字体
-   空间距离

判断：

    1
     |
     ├──1.1
     |
     └──1.2

形成章节树。

------------------------------------------------------------------------

# 2.4 内容归属

判断：

每个：

-   TextElement
-   ImageElement
-   TableElement

属于哪个章节。

例如：

    Section:

    1.1 公差


    Content:

    Text001

    Image001

    Table001

------------------------------------------------------------------------

# 2.5 图片关联

建立：

    Image
     |
    Caption
     |
    Section

图片通常位于 Caption 上方（中文技术文档惯例）：

```
图片
  ↓
图 1-1 公差示意图     ← Caption 在图片下方
```

规则：

- 找到 Image 元素
- 向后搜索最近的 CleanTextElement（距离 < 100px）
- 匹配 Caption 正则：

```
中文：^(图\s?\d+([-.]\d+)?)           → 图1、图1-1、图1.1
英文：^(Figure\s+\d+([-.]\d+)?|Fig\.?\s*\d+)  → Figure 1、Fig.1
```

- 匹配成功则建立 Relation（relation_type="image_caption"）

------------------------------------------------------------------------

# 2.6 表格关联

建立：

    Caption
     |
    Table
     |
    Section

表格通常位于 Caption 下方（中文技术文档惯例）：

```
表 1-1 公差等级          ← Caption 在表格上方
  ↓
[Table]
```

规则：

- 找到 Table 元素
- 向前搜索最近的 CleanTextElement
- 匹配 Caption 正则：

```
中文：^(表\s?\d+([-.]\d+)?)           → 表1、表1-1、表1.1
英文：^(Table\s+\d+([-.]\d+)?)        → Table 1、Table 1-1
```

- 匹配成功则建立 Relation（relation_type="table_caption"）

------------------------------------------------------------------------

# 2.7 StructuredDocument生成

输出机器使用的数据：

    structured_document.json

用于：

-   Chunk
-   Metadata
-   Embedding
-   RAG

------------------------------------------------------------------------

# 2.8 Markdown重建

生成：

    reconstructed_document.md

用于：

-   人工检查
-   调试
-   质量评估

不生成图片，避免存储膨胀。

------------------------------------------------------------------------

# 三、输入输出设计（Interface）

# 3.1 输入

输入文件：

    data/<doc_id>/clean_document.json

来源：

Stage3。

包含：

    CleanDocument

    ├── CleanTextElement

    ├── CleanImageElement

    └── CleanTableElement

------------------------------------------------------------------------

# 3.2 输出

Stage4输出：

    data/<doc_id>/

    ├── structured_document.json

    ├── reconstructed_document.md

    └── evaluation_report.json

------------------------------------------------------------------------

## structured_document.json

用途：

程序消费。

内容：

-   文档结构
-   章节树
-   元素关系

------------------------------------------------------------------------

## reconstructed_document.md

用途：

人工阅读。

展示：

-   标题
-   正文
-   表格
-   图片占位信息

例如：

    # 1 公差基础


    ## 1.1 尺寸公差


    文本内容


    [Image]

    id:image001

    caption:
    公差示意图

------------------------------------------------------------------------

## evaluation_report.json

用途：

质量评估。

包含：

-   标题识别准确率
-   内容完整率
-   表格完整率
-   图片关联率

------------------------------------------------------------------------

# 四、怎么处理（How）

# 4.1 总体流程

    CleanDocument

    ↓

    1. Element Filtering（预处理：过滤 <6pt 噪声 + 边角装饰文字）

    ↓

    2. Element Ordering（恢复阅读顺序）

    ↓

    3. Global Layout Statistics（计算全局基准字号、正文间距）

    ↓

    4. Heading Detection（评分模型：Font + Number + Spacing + Length + Position）

    ↓

    5. Heading Level Correction（编号优先 → 字体层级 → 上下文修正）

    ↓

    6. Section Tree Builder（Stack 算法建树）

    ↓

    7. Content Assignment（元素归属章节）

    ↓

    8. Image/Table Relation（图文/表文关联）

    ↓

    9. StructuredDocument 生成

    ↓

    10. Markdown Renderer

    ↓

    11. Evaluation

------------------------------------------------------------------------

# 4.2 Element Filtering（预处理）

标题检测前对元素进行过滤，消除噪声干扰。

## 过滤规则

### 规则 1：超小字号过滤

```
font_size < 6pt → 从标题分析中排除
```

原因：页码、装饰符号、OCR 噪声的字号通常极小。

处理方式：
- 元素仍保留在 `StructuredDocument.elements` 中
- 仅 HeadingDetector 跳过该元素
- Content Assignment 仍然将其分配给所属章节

### 规则 2：边角装饰文字过滤（新增）

```
x0 < page_width * 0.05  或  x0 > page_width * 0.95
```

原因：页眉页脚的装饰性文字、页码标记通常在页面边缘，不应参与全局基准字号统计。

处理方式：
- 不计入 `body_font_size` 统计
- 不影响 Content Assignment

## 说明

过滤后的剩余元素进入：

```
valid_elements → Element Ordering + Layout Statistics
```

---

# 4.3 Element Ordering

规则：

按照：

1.  page_no（升序）
2.  y0（bbox[1]，升序 → 从上到下）
3.  x0（bbox[0]，升序 → 从左到右）

排序。

说明：

- PyMuPDF 坐标原点为**页面左上角**，y0 越小越靠上。
- 排序可直接使用 `bbox[1]`（y0），无需翻转。
- 此步骤是 Heading Detection 的前置条件（SpacingScore 依赖排序结果）。

------------------------------------------------------------------------

# 4.4 Global Layout Statistics

在执行 Heading Detection 之前，先计算文档级全局统计信息。

## 统计范围

只统计 `valid_elements`（通过 Element Filtering 的元素）：

```
valid_text_elements = [
    e for e in elements
    if e.font_size >= 6
    and e.bbox[0] >= page_width * 0.05
    and e.bbox[0] <= page_width * 0.95  # 排除边角装饰文字
]
```

## body_font_size（正文基准字号）

```
font_sizes = [e.font_size for e in valid_text_elements]
body_font_size = mode(font_sizes)   # 取众数
```

例：9pt 出现最多 → body_font_size = 9

## avg_body_gap（正文基准间距）

```
gaps = []
for each consecutive pair (prev, curr) in sorted elements:
    gaps.append(curr.bbox[1] - prev.bbox[3])  # curr.y0 - prev.y1

avg_body_gap = median(gaps)  # 取中位数，避免标题大间距干扰
```

---

# 4.5 Heading Detection

采用评分模型：

    HeadingScore = FontScore + NumberScore + SpacingScore + LengthScore + PositionScore

总分范围：**0 ~ 10 分**

判定：

| 分数 | 结果 |
|------|------|
| >= 7 | **确定标题** |
| 5 ~ 7 | **候选标题**，需要 Level Correction 上下文判断 |
| < 5 | **正文** |

---

## 4.5.1 FontScore

采用**相对基准字号**（ratio）策略，而非绝对值。

### 公式

```
ratio = current_font_size / body_font_size
```

### 评分表

| ratio | 分数 |
|-------|------|
| < 1.2 | 0 |
| 1.2 ~ 1.4 | 1 |
| 1.4 ~ 1.8 | 2 |
| > 1.8 | 3 |

### 额外加分

```
is_bold == True  →  +1
```

最大值：**FontScore max = 4**

### 示例

正文 9pt，标题 `14pt Bold`：
```
14/9 = 1.55  →  2分
Bold         →  +1
FontScore    =  3
```

---

## 4.5.2 NumberScore

### 支持的编号格式

| 类型 | 匹配 | 正则 | 分数 |
|------|------|------|------|
| 一级章节 | `1 xxx`、`2 xxx` | `^\d+\s+` | +3 |
| 多级章节 | `1.1`、`1.1.1` | `^\d+(\.\d+)+` | +3 |
| 中文章节 | `第一章`、`第二节` | `^第[一二三四五六七八九十\d]+[章节条]` | +3 |
| 无编号 | — | — | 0 |

### 列表误判防护（新增）

问题：`1. xxx`、`2. xxx`、`3. xxx` 格式可能是列表项而非标题。

规则：

```
如果连续 >= 3 个元素同时满足：
  - NumberScore >= 3（匹配了 ^\d+\s+）
  - FontScore <= 1（字号接近正文）
  - gap < 1.5 * avg_body_gap（间距正常）

则：这 3 个元素的 NumberScore 全部降为 0
    判定为 ListItem，不参与标题竞争
```

---

## 4.5.3 SpacingScore

依赖 Element Ordering 完成（必须先排序后计算）。

### 垂直距离

```
gap_before = E.bbox[1] - Prev.bbox[3]    # E.y0 - Prev.y1
gap_after  = Next.bbox[1] - E.bbox[3]    # Next.y0 - E.y1
```

### 评分表

| gap 与 avg_body_gap 的比值 | 分数 |
|---------------------------|------|
| < 1.5 倍 | 0 |
| 1.5 ~ 3 倍 | 1 |
| > 3 倍 | 2 |

最大值：**SpacingScore max = 2**

---

## 4.5.4 LengthScore

标题通常较短。

| 长度 | 分数 |
|------|------|
| 0 字符 | 0 |
| 5 ~ 50 字符 | 1 |
| > 50 字符 | 0 |

最大值：**LengthScore max = 1**

---

## 4.5.5 PositionScore

### 页面顶部区域

如果元素位于页面上部，且未被标记为 Header：

```
E.bbox[1] < page_height * 0.15  →  +1
```

最大值：**PositionScore max = 1**

注意：段落前的大空白已在 SpacingScore 中计算，此处不重复计分。

---

## 4.5.6 无编号标题处理

对于 `目录`、`前言`、`附录`、`参考文献` 等无编号标题：

```
如果 NumberScore = 0，
但 FontScore >= 3（字号显著大于正文）
且 SpacingScore >= 1（上下有明显间距）
且 LengthScore >= 1（长度 5~50 字）
→ 判定为候选标题
```

示例：「目录」14pt Bold，正文 9pt：
```
FontScore=3, SpacingScore=1, LengthScore=1, NumberScore=0, PositionScore=0
Total=5 → 候选标题（进入 Level Correction）
```

---

# 4.6 Heading Level Correction

标题检测完成后，通过三层策略确定标题的层级（level 1 / 2 / 3）。

## 第一优先级：编号推断

解析标题文本中的编号，直接映射为层级：

| 编号格式 | 例 | level |
|----------|----|-------|
| `^\d+\s+`（一级章节） | `1 公差基础` | 1 |
| `^\d\.\d+\s`（二级章节） | `1.1 尺寸公差` | 2 |
| `^\d\.\d\.\d+\s`（三级章节） | `1.1.1 基本术语` | 3 |
| `第[一二三四五六七八九十\d]+章` | `第三章` | 1 |
| `第[一二三四五六七八九十\d]+节` | `第二节` | 2 |

## 第二优先级：字体层级（无编号标题使用）

对于无编号标题（NumberScore = 0），根据相对字号决定层级：

| font_size / body_font_size | 建议 level |
|---------------------------|-----------|
| ratio >= 1.8 | level 1（候选） |
| 1.4 ~ 1.8 | level 2（候选） |
| 1.2 ~ 1.4 | level 3（候选） |

## 第三优先级：上下文修正

### 规则 1：堆叠标题前缀匹配

当相邻两个标题连续出现时：

```
1.1 尺寸公差
1.1.1 基本术语
```

如果后一个标题的编号满足 `parent.number + "."` 前缀匹配：

```
1.1.1 的前缀 "1.1." 等于 1.1 + "."
→ 强制 1.1.1 的 level = 1.1.level + 1
```

### 规则 2：同页相邻标题层级递增

如果同页内出现：
```
2.1 标题    (level 2)
2.1.1 标题  (level 3)
```
且排序在 2.1.1 之后的元素字体回归正文大小，则 2.1.1 的 level 3 判定成立。

---

# 4.7 Section Tree Builder

采用Stack算法。

输入：

    1

    1.1

    1.1.1

    2

输出：

    1

    ├──1.1

    │
    └──1.1.1


    2

------------------------------------------------------------------------

# 4.8 Content Assignment

章节树构建完成后，将每个 CleanElement（Text/Image/Table）归属到对应章节。

## 规则

按照有序元素列表顺序遍历，维护一个「当前章节」栈：

```
current_section_stack = [root]
for each element in ordered_elements:
    if element is a heading:
        # 匹配到已有 Section，弹出子节点
        pop stack until parent matches
        push new section
        assign heading to section
    else:
        # 正文/图片/表格
        assign element to current_section (stack top)
        add element_id to section.content_ids
```

## 边界情况

- 第一个标题出现之前的元素 → 归属为 `__前言__` 伪章节（level=0）
- 超出已定义层级的元素 → 归入最近的父章节
- 被 HeaderFooterCleaner 标记为 removed 的元素 → 仍然分配章节（仅标记 removed=True，不下游生成 Markdown）

---

# 4.9 Relation Recovery（图片/表格关联）

按照澄清文档第 7、8 节的规则建立关联。

## 图片关联

从 Image 元素向后搜索最近的 CleanTextElement（距离 < 100px），匹配 Caption 正则：

```
中文：^(图\s?\d+([-.]\d+)?)
英文：^(Figure\s+\d+([-.]\d+)?|Fig\.?\s*\d+)
```

匹配成功 → `Relation(relation_type="image_caption")`

## 表格关联

从 Table 元素向前搜索最近的 CleanTextElement，匹配 Caption 正则：

```
中文：^(表\s?\d+([-.]\d+)?)
英文：^(Table\s+\d+([-.]\d+)?)
```

匹配成功 → `Relation(relation_type="table_caption")`

---

# 4.10 Markdown Renderer

从 StructuredDocument 生成 `reconstructed_document.md`。

规则：

标题：
```
level 1 → #
level 2 → ##
level 3 → ###
```

表格：转换为 Markdown Table 格式（`|` 分隔）。

图片：输出占位（便于人工检查时对照文件是否存在）：

```markdown
[Image] id: image001
       caption: 公差示意图
       page: 42
       path: data/<doc_id>/images/image001.png
```

------------------------------------------------------------------------

# 五、数据怎么表示（Data Model）

# 5.1 StructuredDocument

顶层容器，自包含 JSON（不依赖 clean_document.json）。

字段：

  字段          说明
  ------------- ----------
  document_id   文档ID
  title         文档标题
  elements      List[CleanElement] — 完整元素列表（全拷贝，非引用）
  headings      List[HeadingElement] — 标题索引
  sections      List[Section] — 章节树
  relations     List[Relation] — 图片/表格关联关系

------------------------------------------------------------------------

# 5.2 Section

字段：

  字段          说明
  ------------- ----------
  section_id    章节ID
  title         章节名称
  level         层级
  parent_id     父章节
  children      子章节
  content_ids   内容元素

------------------------------------------------------------------------

# 5.3 HeadingElement

字段：

  字段                说明
  ------------------- ----------
  heading_id          标题ID
  text                标题文本
  level               标题等级
  confidence          置信度
  source_element_id   来源元素
  page_no             页码

------------------------------------------------------------------------

# 5.4 Relation

字段：

  字段            说明
  --------------- ----------
  relation_id     关系ID
  source_id       源元素
  target_id       目标元素
  relation_type   关系类型
  confidence      置信度

------------------------------------------------------------------------

# 六、用什么工具（Tool）

  功能                 工具
  -------------------  ---------------------
  PDF解析              PyMuPDF
  文本匹配             Regex
  相似度计算           rapidfuzz
  数据模型             Dataclasses（无外部依赖）
  配置管理             YAML
  全局统计（mode/median）  statistics.mode, statistics.median
  Markdown生成         Python f-string 模板
  测试                 pytest
  文本评估             difflib

------------------------------------------------------------------------

# 七、如何验证（Evaluation）

评估采用**两阶段策略**。第一阶段自动评估，无需标注数据；第二阶段人工标注后计算精确指标。

---

## 第一阶段：自动评估（无标注）

### 7.1 文本完整率

```
Markdown 提取文本总量（字符数）
───────────────────────────────  × 100%
CleanDocument 有效文本总量（字符数）
```

目标：> 95%。反映内容在加工过程中是否大量丢失。

### 7.2 元素保留率

| 类型 | 公式 | 目标 |
|------|------|------|
| Text | output_text_count / input_text_count | > 98% |
| Image | output_image_count / input_image_count | > 95% |
| Table | output_table_count / input_table_count | > 98% |

注意：Image 输出为 `[Image]` 占位，计数即可。

### 7.3 标题一致性检查

无需 Ground Truth，检查：

- 每个 `HeadingElement.text` 是否在 `CleanDocument.cleaned_text` 中存在
- 标题顺序是否与原文一致（不允许跨章节交换）
- 无编号标题（目录/前言）是否被正确保留

---

## 第二阶段：人工标注评估（待建立 annotation.json）

### 7.4 标题识别评估

人工标记 `annotation.json`：

```json
{
  "element_id": "clean_001",
  "is_heading": true,
  "level": 2
}
```

基于标注计算：

```
Precision = 正确识别的标题数 / 模型识别的标题总数
Recall    = 正确识别的标题数 / 人工标注的标题总数
F1        = 2 × P × R / (P + R)
```

### 7.5 层级恢复评估

编号型标题可自动验证（如 `1.1` 一定等于 level 2）。

非编号型标题的层级需人工复核：

```
"目录" → 标注 level=1
预测 level=1 → 正确
预测 level=2 → 层级错误
```

指标：

```
Hierarchy Accuracy = 层级正确的标题数 / 标题总数
```

### 7.6 元素完整性

| 指标 | 公式 | 说明 |
|------|------|------|
| Text loss | 1 - (output_text / input_text) | 文本元素是否全部进入 Markdown |
| Image loss | 1 - (output_image / input_image) | 图片占位是否丢失 |
| Table loss | 1 - (output_table / input_table) | 表格是否全部转换 |

------------------------------------------------------------------------

# 八、工程目录设计

    parser/

    └──4_structure/


        ├── models.py

        ├── orchestrator.py


        ├── ordering/

        │   └── element_order.py


        ├── heading/

        │   ├── detector.py
        │   └── analyzer.py


        ├── hierarchy/

        │   └── tree_builder.py    # 章节树构建 + 内容归属


        ├── relation/

        │   ├── image_relation.py
        │   └── table_relation.py


        ├── renderer/

        │   └── markdown_renderer.py


        ├── evaluator/

        │   ├── content_eval.py
        │   └── structure_eval.py


        └── serializer.py

------------------------------------------------------------------------

# 4.11 Evaluation

按照第 七 节（两阶段评估策略）执行。

---

# 九、实现顺序

## Phase1

数据模型：

models.py

## Phase2

元素预处理 + 排序：

element_order.py（含 Element Filtering 和排序）

## Phase3

全局布局统计 + 标题检测：

heading/detector.py（含 FontScore/NumberScore/SpacingScore/LengthScore/PositionScore + 列表误判防护 + 无编号标题处理）

## Phase4

标题层级修正：

heading/analyzer.py（编号优先 → 字体层级 → 上下文修正）

## Phase5

章节树构建 + 内容归属：

hierarchy/tree_builder.py

## Phase6

图片/表格关联：

relation/image_relation.py

relation/table_relation.py

## Phase7

输出生成：

serializer.py（structured_document.json 序列化）

renderer/markdown_renderer.py（reconstructed_document.md）

## Phase8

评估：

evaluator/content_eval.py

evaluator/structure_eval.py

------------------------------------------------------------------------

# 十、Stage4完成标准

必须达到：

-   可以识别章节标题（含编号和无编号标题）
-   可以防止列表项误判为标题（≥3 连续降级规则）
-   可以恢复章节层级（编号优先 → 字体层级 → 上下文修正）
-   可以建立内容归属（元素→章节分配）
-   可以关联图片和表格（Caption 识别 + 方向规则）
-   可以生成结构化JSON（自包含，含 elements/headings/sections/relations）
-   可以生成Markdown重建文档（含图片占位 + 文件路径）
-   可以通过评估报告判断解析质量（文本完整率 + 元素保留率 + 标题一致性）

最终Stage4：

    CleanDocument

    ↓

    Structure Recovery

    ↓

    StructuredDocument

    +

    Markdown Reconstruction

    +

    Evaluation Report
