---
title: "FAB业务本体设计"
source: "https://chatgpt.com/c/6b240a83-0b5c-83ee-87e9-069463e411bf"
author:
published:
created: 2026-12-18
description:
tags:
  - "clippings"
---
#### 你说：

根据fab芯片的生产，如果要为fab厂的业务创建本体，我们需要哪些本体，怎么安排本体的层级？

#### ChatGPT 说：

如果要为一家半导体 FAB（晶圆制造厂）建立完整的业务本体，我建议不要把整个 FAB 工厂建成一个庞大的本体，也不要简单按照生产工序建立一棵类树。

更合理的方式是：

**以 FAB 的业务领域为划分依据，建立一组相互关联的领域本体（Domain Ontologies），再通过一个核心业务本体统一各领域的业务对象、语义和关系。**

这样既能描述晶圆制造的完整业务，又能支持后续的 MES、EAP、设备管理、生产调度、质量管理、良率分析以及工业 AI Agent。

下面以一座典型的半导体晶圆制造厂为例，设计一套本体体系。

## 一、首先确定 FAB 本体的总体架构

FAB 的业务不是单纯的生产工艺，而是由生产、设备、工艺、物料、质量、人员、设施等多个领域共同构成的。

我建议将 FAB 本体分为三个层次：

**第一层：FAB 核心业务本体**

统一业务对象、标识、基础概念和核心业务关系

**第二层：FAB 领域本体**

生产本体

工艺本体

设备本体

物料本体

质量本体

良率本体

厂务设施本体

人员组织本体

计划调度本体

维护维修本体

**第三层：FAB 业务应用本体**

生产追溯、设备故障分析、工艺异常分析、良率分析、质量追溯、生产调度等

这里需要特别说明：

- 核心业务本体：解决不同业务系统对同一个业务对象的理解不一致的问题。
- 领域本体：描述不同业务领域中的实体、属性、关系和业务规则。
- 业务应用本体：面向具体业务场景，将多个领域的知识组织起来。

第三层不一定需要为每个应用都创建一套独立 OWL 本体，也可以通过领域本体组合、业务规则和查询视图实现。

## 二、FAB 应该建立哪些领域本体？

我建议第一版规划为 **10 个领域本体 + 1 个核心本体** 。

下面逐个分析。

## 1\. 核心业务本体（FAB Core Ontology）

基础必建

这是整个 FAB 本体体系的基础，其他领域本体都需要引用它。

它不负责描述某个具体工艺或设备，而是定义 FAB 中通用的业务概念。

建议的类层级：

纯文本

`FabCore │ ├── FabOrganization          工厂组织 │   ├── FabSite              工厂 │   ├── ProductionArea       生产区域 │   ├── ProductionLine       生产线 │   └── Department           部门 │ ├── FabResource              工厂资源 │   ├── Equipment            设备 │   ├── Material             物料 │   ├── Personnel            人员 │   └── Facility             厂务设施 │ ├── FabProduct               产品 │   ├── Wafer                晶圆 │   ├── WaferLot             晶圆批次 │   └── SemiconductorDevice  半导体器件 │ ├── FabProcess               业务过程 │   ├── ProductionProcess    生产过程 │   ├── ProcessOperation     工艺操作 │   └── MaintenanceProcess   维护过程 │ ├── FabEvent                 业务事件 │   ├── ProductionEvent      生产事件 │   ├── EquipmentEvent       设备事件 │   └── QualityEvent         质量事件 │ └── FabDocument              业务文档     ├── WorkOrder            工单     ├── ProcessDocument      工艺文件     └── EquipmentDocument    设备文档`

这里有几个设计重点：

- `Wafer` 和 `WaferLot` 是不同的业务对象，一个批次可以包含多个晶圆。
- `Equipment` 是通用设备概念，具体设备型号、设备类型和设备实例需要进一步区分。
- `WorkOrder` 是业务对象，不应简单地作为生产过程的子类。
- `FabEvent` 用来描述发生过的事情，例如设备报警、批次开始加工、工艺参数超限等。

核心本体要解决的是：不同领域使用同一套业务对象定义。

例如，生产本体、设备本体和质量本体都引用同一个 `Equipment`，而不是各自重新创建一个含义相似的设备类。

## 2\. 生产本体（Production Ontology）

基础必建

生产本体是 FAB 最核心的业务本体之一。

它描述晶圆从进入 FAB 到完成制造、离开 FAB 的全过程。

建议类层级：

纯文本

`Production │ ├── ProductionOrder         生产订单 │ ├── ProductionLot           生产批次 │   ├── WaferLot            晶圆批次 │   └── SplitLot            拆分批次 │ ├── Wafer                   晶圆 │ ├── ProductionRoute         生产路线 │   ├── ProcessFlow         工艺流程 │   └── RouteVersion        路线版本 │ ├── ProductionOperation     生产操作 │   ├── ProcessOperation    工艺操作 │   ├── ReworkOperation     返工操作 │   └── HoldOperation       暂停操作 │ ├── ProductionActivity      生产活动 │   ├── LotStart            批次开始 │   ├── LotMove              批次移动 │   ├── LotComplete          批次完成 │   └── LotHold              批次冻结 │ └── ProductionRecord        生产记录     ├── LotHistory          批次历史     ├── WaferHistory        晶圆历史     └── OperationRecord     工序执行记录`

需要重点理解几个对象：

| 对象 | 业务含义 |
| --- | --- |
| ProductionLot | 一个生产批次 |
| Wafer | 批次中的单片晶圆 |
| ProductionRoute | 晶圆需要经历的生产路线 |
| ProcessOperation | 路线中的一个具体工序操作 |
| ProductionActivity | 实际发生的一次生产活动 |
| OperationRecord | 一次工序执行的记录 |

例如：

某个晶圆批次 LOT001，按照生产路线完成光刻、刻蚀、薄膜沉积等操作。

它不是简单地按照一条直线生产，而可能经历返工、拆批、合批、暂停和重新加工。

因此，生产本体必须能够描述批次的动态流转和晶圆的生产履历。

## 3\. 工艺本体（Process Ontology）

基础必建

工艺本体描述 FAB 中的制造工艺知识。

需要注意：生产本体描述批次如何流转，工艺本体描述每个工序如何加工晶圆。

建议类层级：

纯文本

`Process │ ├── ManufacturingProcess       制造工艺 │   ├── FEOLProcess             前道工艺 │   │   ├── Oxidation           氧化 │   │   ├── Photolithography    光刻 │   │   ├── Etching             刻蚀 │   │   ├── ThinFilmDeposition  薄膜沉积 │   │   ├── IonImplantation     离子注入 │   │   └── CMP                 化学机械抛光 │   │ │   ├── MOLProcess              中段工艺 │   │ │   └── BEOLProcess             后道互连工艺 │ ├── ProcessStep                 工艺步骤 │ ├── ProcessRecipe               工艺配方 │   ├── RecipeVersion           配方版本 │   └── RecipeParameter         配方参数 │ ├── ProcessParameter            工艺参数 │   ├── Temperature             温度 │   ├── Pressure                压力 │   ├── GasFlow                 气体流量 │   ├── RFPower                 射频功率 │   └── ProcessTime             工艺时间 │ └── ProcessSpecification       工艺规范     ├── ProcessLimit            参数上下限     └── ProcessWindow           工艺窗口`

这里的 FEOL、MOL、BEOL 是制造工艺阶段的分类，不是所有 FAB 都必须采用完全相同的工艺步骤。

尤其要注意：

`ProcessRecipe` 和 `ProcessParameter` 不应混为一谈。

例如：

- Recipe：某次刻蚀使用的工艺配方。
- RecipeVersion：该配方的具体版本。
- ProcessParameter：刻蚀温度、压力、气体流量等参数。
- ProcessSpecification：这些参数允许的范围。

这部分本体将来可以用于工艺知识管理、配方管理、工艺异常分析。

## 4\. 设备本体（Equipment Ontology）

基础必建

设备本体描述 FAB 的生产设备及其内部结构、运行状态和设备数据。

建议类层级：

纯文本

`Equipment │ ├── ManufacturingEquipment    制造设备 │   ├── LithographyEquipment  光刻设备 │   ├── EtchEquipment         刻蚀设备 │   ├── DepositionEquipment   沉积设备 │   ├── CleaningEquipment    清洗设备 │   ├── CMPEquipment          CMP设备 │   └── MetrologyEquipment    量测设备 │ ├── EquipmentComponent       设备组件 │   ├── Chamber               工艺腔体 │   ├── WaferHandler           晶圆传输机构 │   ├── VacuumSystem           真空系统 │   ├── GasDeliverySystem      供气系统 │   └── RFSystem               射频系统 │ ├── EquipmentStatus          设备状态 │   ├── Idle                  空闲 │   ├── Running               运行 │   ├── Down                  停机 │   ├── Maintenance           维护 │   └── Engineering           工程状态 │ ├── EquipmentRun             设备运行记录 │ ├── EquipmentAlarm           设备报警 │ └── EquipmentParameter       设备运行参数     ├── Sensor                传感器     └── Measurement           测量值`

例如，一台光刻设备可能具有：

- 设备编号：EQ001
- 设备类型：LithographyEquipment
- 所属区域：LithographyArea
- 内部组件：WaferHandler、Chamber
- 运行记录：EquipmentRun
- 报警记录：EquipmentAlarm

需要特别注意：设备类型和设备实例不是一回事。

`LithographyEquipment` 是一个类，`EQ001` 是这个类的一个实例。

设备内部的 Chamber 也应该是独立的业务对象，而不是仅仅作为 Equipment 的一个字符串属性。

这样才能支持设备级、组件级和腔体级的故障分析。

## 5\. 物料本体（Material Ontology）

基础必建

FAB 不仅加工晶圆，还需要大量的原材料、工艺耗材和化学品。

建议类层级：

纯文本

`Material │ ├── WaferMaterial           晶圆材料 │   ├── SiliconWafer        硅晶圆 │   ├── SiliconCarbideWafer 碳化硅晶圆 │   └── SOIWafer             SOI晶圆 │ ├── ChemicalMaterial        化学材料 │   ├── Photoresist         光刻胶 │   ├── Developer           显影液 │   ├── EtchingChemical     刻蚀化学品 │   └── CleaningChemical    清洗化学品 │ ├── ProcessGas              工艺气体 │   ├── Nitrogen            氮气 │   ├── Argon               氩气 │   └── SpecialtyGas        特种气体 │ ├── TargetMaterial          靶材 │ ├── Carrier                 搬运载具 │   ├── FOUP                晶圆传送盒 │   └── FOSB                晶圆运输盒 │ └── MaterialBatch           物料批次`

物料本体除了描述物料种类，还应该描述：

- 物料批次与供应商。
- 物料有效期。
- 物料库存。
- 物料质量检验。
- 物料与生产批次的消耗关系。
- 物料与工艺配方的使用关系。

例如，某个生产批次使用了某一批次的光刻胶，最终出现缺陷，就可以通过物料追溯分析潜在原因。

## 6\. 质量本体（Quality Ontology）

基础必建

质量本体描述制造过程中的质量检验、缺陷、异常及质量判定。

建议类层级：

纯文本

`Quality │ ├── QualityInspection       质量检验 │   ├── IncomingInspection  来料检验 │   ├── ProcessInspection   过程检验 │   └── FinalInspection     最终检验 │ ├── Defect                  缺陷 │   ├── ParticleDefect      颗粒缺陷 │   ├── PatternDefect       图形缺陷 │   ├── FilmDefect          薄膜缺陷 │   └── ElectricalDefect    电性缺陷 │ ├── QualityMeasurement     质量测量 │ ├── QualityResult           质量结果 │ ├── QualityAbnormality      质量异常 │ └── QualityDisposition      质量处置     ├── Accept               接收     ├── Reject               拒收     ├── Hold                 暂停     └── Rework               返工`

例如：

某批次经过刻蚀工序后，检测发现颗粒缺陷超标。

质量本体应该能够表达：

- 哪个批次发生了异常？
- 哪些晶圆出现了缺陷？
- 缺陷属于什么类型？
- 缺陷出现在哪道工序之后？
- 检测结果是多少？
- 是否超过质量标准？
- 最终采取了什么处置措施？

## 7\. 良率本体（Yield Ontology）

重点建设

良率本体建议单独建立，而不是简单地把良率作为质量本体的一个属性。

原因是良率分析不仅需要质量数据，还需要生产、工艺、设备、物料等多个领域的数据。

建议类层级：

纯文本

`Yield │ ├── YieldRecord             良率记录 │ ├── YieldMetric             良率指标 │   ├── WaferYield           晶圆良率 │   ├── DieYield             Die良率 │   ├── ProcessYield         工序良率 │   └── FinalYield           最终良率 │ ├── YieldMeasurement        良率测量 │ ├── YieldLoss               良率损失 │ ├── YieldAbnormality        良率异常 │ ├── YieldAnalysis           良率分析 │ └── YieldFactor             良率影响因素     ├── EquipmentFactor     设备因素     ├── ProcessFactor       工艺因素     ├── MaterialFactor      物料因素     └── OperationFactor    操作因素`

这里需要区分：

- YieldRecord：某个批次或产品的良率记录。
- YieldMetric：良率指标的定义。
- YieldAbnormality：良率异常事件。
- YieldFactor：分析过程中识别出的潜在影响因素。

例如，LOT001 的最终良率下降，并不意味着一定是某台设备导致的。

需要结合生产履历、工艺参数、设备运行记录、维修工单、缺陷数据等进行关联分析。

这也是良率本体需要与其他领域本体紧密连接的原因。

## 8\. 维护维修本体（Maintenance Ontology）

建议类层级：

纯文本

`Maintenance │ ├── MaintenanceOrder       维修工单 │ ├── MaintenanceActivity    维护活动 │   ├── PreventiveMaintenance 预防性维护 │   ├── CorrectiveMaintenance 故障维修 │   └── PredictiveMaintenance 预测性维护 │ ├── EquipmentFailure       设备故障 │ ├── FailureMode            故障模式 │ ├── FailureCause           故障原因 │ ├── SparePart              备品备件 │ ├── MaintenancePlan        维护计划 │ └── MaintenanceRecord      维护记录`

它与设备本体、生产本体之间存在非常重要的关系。

例如：

设备 EQ001 出现故障，产生维修工单 WO001，维修完成后设备恢复运行。

随后可以分析：维修前后设备参数是否变化？相关生产批次的良率是否发生变化？

## 9\. 厂务设施本体（Facility Ontology）

FAB 是一个高度依赖厂务系统的制造环境。

建议类层级：

纯文本

`Facility │ ├── UtilitySystem          厂务系统 │   ├── PowerSystem        电力系统 │   ├── WaterSystem        水系统 │   ├── GasSystem          气体系统 │   ├── HVACSystem         空调系统 │   ├── VacuumSystem       真空系统 │   └── ExhaustSystem      排气系统 │ ├── Cleanroom              洁净室 │ ├── EnvironmentalParameter 环境参数 │   ├── Temperature        温度 │   ├── Humidity           湿度 │   ├── ParticleCount      颗粒浓度 │   └── Pressure           压差 │ └── FacilityAlarm          厂务报警`

例如，某个生产区域的环境温湿度异常，可能影响光刻工艺的稳定性。

这时就需要把环境数据与工艺数据、生产批次关联起来。

## 10\. 计划调度本体（Planning & Scheduling Ontology）

建议类层级：

纯文本

`PlanningScheduling │ ├── ProductionPlan         生产计划 │ ├── SchedulingPlan         调度计划 │ ├── ProductionPriority     生产优先级 │ ├── Capacity                产能 │ ├── ResourceAllocation     资源分配 │ ├── DispatchRule           派工规则 │ └── SchedulingConstraint   调度约束     ├── EquipmentConstraint     ├── ProcessConstraint     ├── MaterialConstraint     └── TimeConstraint`

它主要用于描述生产计划、设备资源、生产优先级和调度约束之间的关系。

未来可以支撑生产排程优化 Agent。

## 11\. 人员组织本体（Personnel & Organization Ontology）

建议类层级：

纯文本

`PersonnelOrganization │ ├── Organization           组织 │   ├── Department         部门 │   └── Team               班组 │ ├── Personnel              人员 │ ├── Role                   岗位角色 │ ├── Qualification          资质 │ ├── Shift                  班次 │ └── Responsibility         职责`

它可以用于描述：

- 谁负责某台设备？
- 谁执行了某次生产操作？
- 谁处理了某个设备故障？
- 某项维修操作是否由具备相应资质的人员完成？

## 三、这 11 个本体之间是什么关系？

这是整个架构最重要的地方。

**FAB 本体不是 11 棵互相独立的树，而是 11 个通过业务关系连接起来的知识模型。**

例如，我们以一条真实的制造业务链路来理解：

## FAB 生产与良率追溯业务关系

**Production Ontology**

生产批次 LOT001

执行生产路线 / undergoes

**Process Ontology**

光刻工序 / Etching 工序等

由设备执行 / performedBy

**Equipment Ontology**

设备 EQ001 / Chamber CH001

使用配方

**Process Recipe**

RECIPE001

关联维修记录

**Maintenance**

WO001

关联检测和质量结果

**Quality & Yield Ontology**

缺陷记录、良率记录、良率异常

**Yield Analysis**

分析设备、工艺、物料等潜在影响因素

上面是业务关系的简化示意。实际建模时，生产批次、工序执行记录、设备运行记录、配方版本和质量记录之间需要建立明确的关联，不能只用一条批次到设备的关系代替整个加工过程。

例如：

纯文本

`LOT001   └── hasOperationRecord → OP001         ├── executesProcess → P001         ├── performedBy → EQ001         ├── usesRecipe → RECIPE001         ├── hasEquipmentRun → RUN001         └── generates → QUALITY001`

这里的 `hasOperationRecord`、`executesProcess` 等是对象属性（Object Properties），而不是类的层级关系。

这一区别非常重要：

- 类层级回答：某个对象属于什么类型？
- 对象属性回答：两个业务对象之间有什么关系？
- 数据属性回答：某个对象具有什么具体数据？

例如：

纯文本

`Equipment   └── LithographyEquipment  EQ001   ├── rdf:type → LithographyEquipment   ├── equipmentCode → "EQ001"   └── belongsTo → LithographyArea`

这才是一个完整的本体表达方式。

## 四、本体的层级到底应该怎么组织？

前面列出了各个领域本体，但在真正使用 Protégé 建模时，还需要解决一个关键问题：

**到底是把 11 个本体放在一个 OWL 文件中，还是分别创建？类与类之间又应该如何组织？**

我建议采用模块化设计。

## 1\. 采用一个总本体 + 多个领域本体

建议建立如下项目结构：

纯文本

`FAB-Ontology/ │ ├── fab-core.owl │ ├── fab-production.owl │ ├── fab-process.owl │ ├── fab-equipment.owl │ ├── fab-material.owl │ ├── fab-quality.owl │ ├── fab-yield.owl │ ├── fab-maintenance.owl │ ├── fab-facility.owl │ ├── fab-planning.owl │ └── fab-organization.owl`

其中：

- `fab-core.owl`：统一基础业务概念。
- 其他 OWL 文件：各自负责一个领域。
- 各领域本体通过 Import 引入核心本体以及必要的其他领域本体。

这样做的好处是：

1. 各领域可以独立维护。
2. 不同团队可以分别负责不同领域。
3. 可以逐步增加新的领域。
4. 不会因为某个领域的修改而影响整个本体体系。

注意，领域之间存在引用关系，不代表必须全部互相 Import。应当尽量减少循环依赖。

## 2\. 整个 FAB 的顶层类应该如何设计？

我建议在 `fab-core.owl` 中建立一个统一的顶层分类：

纯文本

`owl:Thing │ └── FabEntity     │     ├── FabObject     │   ├── Resource     │   │   ├── Equipment     │   │   ├── Material     │   │   ├── Personnel     │   │   └── Facility     │   │     │   ├── Product     │   │   ├── Wafer     │   │   └── SemiconductorDevice     │   │     │   └── Organization     │       ├── FabSite     │       ├── ProductionArea     │       └── Department     │     ├── FabProcess     │   ├── ProductionProcess     │   ├── ProcessOperation     │   └── MaintenanceProcess     │     ├── FabRecord     │   ├── WorkOrder     │   ├── ProductionRecord     │   ├── QualityRecord     │   └── MaintenanceRecord     │     └── FabEvent         ├── ProductionEvent         ├── EquipmentEvent         └── QualityEvent`

这是一个建议性的分类框架，不是要求把所有业务对象都强行塞进这几个分支。

例如：

- 良率记录是记录，不是产品。
- 维修工单是记录或业务单据，不是设备。
- 生产活动是过程，不是生产批次。
- 设备报警是事件，不是设备的子类。

在实际建模时，优先保证业务语义正确，而不是追求树形结构整齐。

## 3\. 参考 ISA-95 和 SEMI 标准

这套设计并不是凭空创造的。

可以参考两个非常重要的行业标准体系：

**ISA-95（IEC 62264）**

主要用于制造企业与控制系统之间的业务信息模型，涉及生产、设备、人员、物料、制造运营管理等概念。特别适合用来梳理 FAB 的业务对象和管理层级。

ISA.org+1

**SEMI 标准**

专门面向半导体制造行业，涵盖：

- 设备自动化与通信
- 设备数据采集
- 晶圆和物料追溯
- 厂务设施
- 工艺材料
- 晶圆和基板规格

这些内容可以为 FAB 的设备、物料、设施和追溯本体提供专业术语及模型参考。

SEMI+1

我的建议是：

ISA-95 作为 FAB 业务本体的总体参考，SEMI 作为半导体制造专业领域的参考，再结合企业自身的业务规则进行扩展。

## 五、实际建设应该按照什么顺序？

虽然我们规划了 11 个本体，但不建议一开始就全部创建。

结合我们之前确定的设备工单与良率关联场景，以及你已经开始使用 Protégé 建模的进度，我建议分四期实施。

1. **第一期：建立 FAB 核心本体**

	优先实施

	建立：
	- FabEntity
	- Equipment
	- Wafer
	- ProductionLot
	- Process
	- WorkOrder
	- Recipe
	- YieldRecord

	目标：统一核心业务对象，建立基本关系。
2. **第二期：完善生产、工艺、设备、质量和良率本体**

	建立：
	- 生产路线及工序执行记录
	- 设备运行及设备组件
	- 工艺配方及参数
	- 缺陷及质量检测
	- 良率指标及良率异常

	目标：能够描述晶圆制造过程及其生产履历。
3. **第三期：扩展物料、维修、厂务和人员本体**

	建立：
	- 物料批次及消耗关系
	- 维修工单及故障模式
	- 厂务环境参数
	- 人员、岗位和资质

	目标：能够进行跨领域的关联追溯。
4. **第四期：建立计划调度及高级业务应用**

	建立：
	- 生产计划
	- 设备产能
	- 资源分配
	- 调度约束
	- 业务规则及决策模型

	目标：支持生产优化、智能调度和工业 Agent。

## 六、最终希望实现什么？

整个 FAB 本体体系建成后，可以形成这样的技术架构：

## FAB 工业知识平台

**业务应用层**

良率分析 Agent

设备故障 Agent

工艺优化 Agent

生产调度 Agent

**本体语义层（OWL）**

FAB Core + 10 个领域本体

类、属性、关系、约束、术语和语义定义

**关系知识图谱**

Neo4j

业务实体与多跳关系

**结构化数据**

PostgreSQL

生产记录、设备记录等

**数据接入与治理层**

MES / EAP / FDC / QMS / ERP / 设备数据 / 工艺数据

需要强调：OWL 本体负责定义语义，数据库负责存储业务数据，知识图谱负责表达实例及其关系。本体不应该直接替代数据库 Schema，也不意味着每个 OWL 类都必须生成一张数据库表。

## 七、我建议我们接下来怎么做？

我不建议马上在 Protégé 中把这 11 个本体全部创建出来。

更好的方式是先把 FAB 的核心业务模型设计完整，再逐步扩展。

我建议下一步先完成：

**《FAB 芯片制造核心业务对象及层级设计》**

重点解决三个问题：

1. FAB 中到底有哪些核心业务对象？例如 Equipment、Wafer、Lot、Process、Operation、Recipe、WorkOrder。
2. 每个业务对象下面应该有哪些子类？哪些应该是独立的类，而不是属性？
3. 这些对象之间应该建立哪些 Object Properties？例如 `hasWafer`、`undergoes`、`performedBy`、`usesRecipe`、`generatesYieldRecord`。

这一步完成后，我们就可以得到一份比较正式的 FAB 核心本体设计文档，然后再进入 Protégé 实际建模。

**我的核心建议：先把 FAB 的核心业务对象和业务关系建正确，再扩展各领域本体。不要先追求本体数量和类的数量。**

这决定了未来知识图谱能否真正支持跨系统查询和多跳业务推理。

你正在使用 ChatGPT 免费版。升级即可使用高级模型、更强的记忆功能，并生成更高质量的图像。

ChatGPT 可能会出错。请核查重要信息。