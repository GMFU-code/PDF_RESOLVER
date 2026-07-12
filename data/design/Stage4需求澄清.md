你的这轮审查非常关键。当前 Stage4 设计已经从“架构规划阶段”进入“算法可实现阶段”，这些问题如果不澄清，后续编码一定会反复修改。

我逐项确认并修正设计。整体原则：

> Stage4 不追求一次性完美识别，而采用 **规则优先 + 多特征评分 + 后处理修正 + 可评估反馈** 的工业方案。

下面对 9 个问题逐项明确。

---

# Stage4 Structure Recovery 设计修正版（关键规则补充）

---

# 一、标题检测模型重新定义

## 1.1 Heading Detection执行顺序调整

原：

```
CleanDocument

↓

Heading Detection
```

不准确。

调整为：

```
CleanDocument

↓

Step1 Element Ordering

↓

Step2 Layout Statistics Analysis

↓

Step3 Heading Detection

↓

Step4 Heading Level Correction

↓

Step5 Section Tree Builder
```

原因：

标题判断依赖：

- 上下间距
    
- 前后元素关系
    
- 页面位置
    

必须先恢复阅读顺序。

---

# 二、HeadingScore重新定义

采用：

```
HeadingScore =
FontScore
+
NumberScore
+
SpacingScore
+
LengthScore
+
PositionScore
```

总分范围：

```
0 ~ 10分
```

判定：

|分数|结果|
|---|---|
|>=7|确定标题|
|5~7|候选标题，需要上下文判断|
|<5|正文|

---

# 三、各子评分详细算法

# 3.1 FontScore设计

## 问题

不能简单：

```
字号越大越标题
```

因为：

- 整篇14pt
    
- 不同出版社模板
    
- 表格字体可能更大
    

因此采用：

## 全局基准字号统计

先统计：

所有 TextElement：

过滤：

```
font_size < 6pt
```

原因：

删除：

- 页码
    
- 符号
    
- OCR噪声
    

得到：

```
valid_font_sizes
```

采用众数：

```
body_font_size = mode(font_size)
```

例如：

```
9pt出现最多

body_font_size=9
```

---

## FontScore

公式：

```
ratio =
current_font_size /
body_font_size
```

规则：

|字号关系|分数|
|---|---|
|ratio <1.2|0|
|1.2~1.4|1|
|1.4~1.8|2|
|>1.8|3|

额外：

Bold：

```
+1
```

最大：

```
FontScore=4
```

示例：

正文：

```
9pt
```

标题：

```
14pt bold
```

计算：

```
14/9=1.55

FontScore:

2+1=3
```

---

# 3.2 NumberScore设计

## 支持编号

### 一级章节

匹配：

```
1 xxx
2 xxx
```

正则：

```python
^\d+\s+
```

分：

```
+3
```

---

### 多级章节

匹配：

```
1.1
1.1.1
```

正则：

```python
^\d+(\.\d+)+
```

分：

```
+3
```

---

### 中文章节

匹配：

```
第一章
第二节
```

分：

```
+3
```

---

## 防止列表误判

问题：

```
1. 安装步骤
2. 配置方法
```

可能是列表。

增加规则：

如果：

连续编号：

```
1.
2.
3.
```

并且：

字号正常

间距正常

判断：

```
ListItem
```

降低：

```
NumberScore = 0
```

判断依据：

后续元素：

是否同级连续出现。

---

# 3.3 SpacingScore设计

依赖：

必须：

```
Element Ordering之后
```

计算：

当前元素：

```
E
```

上一个：

```
Prev
```

下一个：

```
Next
```

垂直距离：

```
gap_before

=
E.top - Prev.bottom


gap_after

=
Next.top - E.bottom

```

归一化：

```
avg_body_gap
```

规则：

|间距|分|
|---|---|
|<1.5倍正文间距|0|
|1.5~3倍|1|
|>3倍|2|

最大：

```
SpacingScore=2
```

---

# 3.4 LengthScore

标题特点：

短。

规则：

|长度|分|
|---|---|
|0|0|
|5~50字符|1|
|50以上|0|

---

# 3.5 PositionScore

重新定义。

不是页面位置。

而是：

## 页面结构位置

判断：

### 页面顶部区域

例如：

```
page_height
```

如果：

```
bbox.top < page_height*0.15
```

并且：

不是Header

可能：

章节开始。

评分：

```
+1
```

---

## 段落首位置

如果：

前面存在较大空白：

已经由Spacing计算。

不重复。

---

最大：

```
PositionScore=1
```

---

# 四、无编号标题处理

必须支持。

例如：

```
目录

前言

附录

参考文献
```

规则：

NumberScore=0

但是：

如果：

```
FontScore>=3

AND

SpacingScore>=1

AND

LengthScore>=1
```

则：

认为标题。

例如：

```
目录

14pt bold

正文9pt
```

评分：

```
Font=3

Spacing=1

Length=1


Total=5
```

进入：

候选标题。

---

# 五、Heading Level判断

不能只靠字号。

采用：

三层策略。

---

## 第一优先级：编号

例如：

```
1

level=1


1.1

level=2


1.1.1

level=3
```

---

## 第二优先级：字体层级

例如：

```
18pt

一级


15pt

二级


12pt

三级

```

---

## 第三优先级：上下文修正

例如：

连续：

```
1.1 尺寸公差

1.1.1 基本术语
```

如果：

编号前缀满足：

```
parent.number + "."
```

强制：

```
1.1.1 > 1.1
```

---

# 六、Ground Truth 和评估指标调整

你提出的问题正确。

当前：

Precision/Recall/F1

没有意义。

调整：

## 第一阶段（无标注）

自动指标：

---

### 1. 文本完整率

```
Markdown文本量

/

CleanDocument文本量

```

---

### 2. 元素保留率

Text：

```
output_text_count/input_text_count
```

Table：

```
output_table/input_table
```

Image：

```
output_image/input_image
```

---

### 3. 标题一致性

无需Ground Truth。

检查：

标题文本：

是否：

- 来自原文本
    
- 顺序一致
    

---

## 第二阶段（人工标注）

建立：

```
annotation.json
```

人工标记：

```
heading:true
level:2
```

之后才计算：

```
Precision
Recall
F1
```

---

# 七、图片/表格Caption规则调整

## Caption识别

支持：

中文：

```
图1
图 1
图1-1
图1.1
```

正则：

```python
r"^(图\s?\d+([-.]\d+)?)"
```

表：

```python
r"^(表\s?\d+([-.]\d+)?)"
```

英文：

```
Figure 1
Fig.1
Table 1
```

---

# 八、Caption方向规则

根据工程文档习惯：

## 图片

通常：

```
图片

↓

Caption
```

规则：

找：

Image之后最近TextElement

距离：

```
<100px
```

匹配：

图编号。

---

## 表格

通常：

```
Caption

↓

Table
```

规则：

找：

Table之前最近TextElement。

---

# 九、HeadingElement模型调整

确认：

不继承。

采用引用关系。

结构：

```
CleanElement

      |

      | source_element_id


HeadingElement


      |

      |

Section


```

---

StructuredDocument：

```python
class StructuredDocument:

    elements:
        List[CleanElement]


    headings:
        List[HeadingElement]


    sections:
        List[Section]

```

三者独立。

---

# 十、字号噪声处理

新增：

## Preprocessing阶段

在所有统计之前：

过滤：

```
font_size < 6
```

处理：

```
remove_from_heading_analysis
```

但：

不要删除原始数据。

保留：

```
CleanDocument
```

只是：

HeadingDetector忽略。

---

# 十一、Element Ordering坐标修正

PyMuPDF：

坐标：

左上角为原点。

不是左下角。

所以：

原设计：

错误。

采用：

```python
y_order = bbox[1]
```

即可。

排序：

```
page_no

↓

y0 ascending

↓

x0 ascending
```

---

# 十二、最终Stage4执行顺序确认

最终：

```
CleanDocument


↓

1. Element Filtering

过滤<6pt分析噪声


↓

2. Element Ordering


↓

3. Global Layout Statistics


计算:

body_font_size

avg_spacing


↓

4. Heading Detection


↓

5. Heading Level Correction


↓

6. Section Tree Builder


↓

7. Content Assignment


↓

8. Image/Table Relation


↓

9. StructuredDocument生成


↓

10. Markdown Renderer


↓

11. Evaluation

```

---

# 十三、设计文档需要修改的章节

原Stage4文档需要新增：

## 新增章节：

### 4.x Heading Detection Algorithm

包含：

- 子评分公式
    
- 分值范围
    
- 阈值
    

### 4.x Heading Level Correction

包含：

- 编号优先
    
- 前缀匹配
    

### 4.x Evaluation Strategy

包含：

- 无标注评估
    
- 有标注评估
    

### 4.x Noise Filtering

包含：

- 小字号过滤
    

---

## 结论

这轮修改后，Stage4已经从：

> “概念设计”

升级为：

> “可以直接编码实现的算法设计”。

下一步不建议继续写大规划，而应该进入：

**Stage4.1 数据模型最终冻结（models.py设计）**

因为：

- HeadingDetector
    
- SectionTreeBuilder
    
- MarkdownRenderer
    

全部依赖模型定义。

先冻结数据结构，再写算法，会避免后续返工。