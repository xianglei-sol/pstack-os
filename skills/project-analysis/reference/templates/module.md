# 模板：MODULE_{模块名}.md（模块深度分析）

> project-analysis v7 模板库文件。写对应产出文档时**只读本文件**；占位符 `{...}` 按实际项目替换；由 `project_analysis.prompt.md` §5 索引。

> 每个模块一份，内容自包含，不依赖外部文档即可独立阅读。结构由浅入深三级递进：浅层快速了解 → 中层架构理解 → 深层深度剖析。

---

<!-- DOC_META
prompt_version: v7
mode: {full | incremental | targeted}
source_commit: {git_short_hash}
source_timestamp: {ISO 8601}
last_updated: {ISO 8601}
update_scope: {full | module:{模块名}}
update_summary: "{描述}"
doc_type: module
-->

# {模块名} 模块分析报告

> **文档版本**: v1.0  
> **生成日期**: {日期}  
> **分析范围**: {分析范围描述}

---

## 目录

1. [模块概述](#1-模块概述)
2. [目录结构与包职责](#2-目录结构与包职责)
3. [系统/模块架构](#3-系统模块架构)
4. [核心类与接口说明](#4-核心类与接口说明)
5. [核心业务流程](#5-核心业务流程)
6. [核心数据模型](#6-核心数据模型)
7. [设计模式与关键技术点](#7-设计模式与关键技术点)
8. [接口设计](#8-接口设计)
9. [领域设计与数据结构](#9-领域设计与数据结构)
10. [配置说明](#10-配置说明)
11. [扩展点与注意事项](#11-扩展点与注意事项)
12. [代码优化建议](#12-代码优化建议)
13. [总结](#13-总结)

---

<!-- ==================== 浅层：快速了解 ==================== -->

## 1. 模块概述

### 1.1 核心职责
[简明描述模块在系统中承担的核心职责]

### 1.2 模块依赖关系与在项目中的位置
[用缩进树形结构展示当前模块的上下游依赖，每个依赖标注提供的能力]

```
{当前模块} (本模块)
  ├── {依赖模块A} ({能力说明})
  │   └── 提供 xxx 能力
  ├── {依赖模块B} ({能力说明})
  │   └── 提供 yyy 能力
  └── {依赖模块C} ({能力说明})
      └── 提供 zzz 能力
```

### 1.3 模块特点
- ✅ **特点1**：[说明]
- ✅ **特点2**：[说明]
- ✅ **特点3**：[说明]

## 2. 目录结构与包职责

### 2.1 核心包结构
[目录树 + 每行注释说明职责]

```
com.xxx.module/
├── controller/        # 入口层：REST API 接口
├── service/           # 业务服务层
│   ├── impl/          # 服务实现
│   └── ...
├── manager/           # 业务编排层
├── repository/        # 数据访问层
├── model/             # 数据模型
│   ├── dto/           # 数据传输对象
│   ├── vo/            # 视图对象
│   └── bo/            # 业务对象
├── config/            # 配置类
└── utils/             # 工具类
```

### 2.2 子包详解
[对每个核心子包展开说明：业务职责 + 关键文件列表]

#### {子包名1}（如 service）
**业务职责**：[详细说明该子包的业务职责]

**关键文件**：
- `XxxService.java`：[职责说明]
- `YyyService.java`：[职责说明]

#### {子包名2}（如 manager）
**业务职责**：[详细说明该子包的业务职责]

**关键文件**：
- `XxxManager.java`：[职责说明]
- `YyyManager.java`：[职责说明]

---

<!-- ==================== 中层：架构理解 ==================== -->

## 3. 系统/模块架构

### 3.1 分层架构图

```mermaid
graph TB
    subgraph EntryLayer [入口层]
        Controller[Controller/Facade]
    end
    subgraph BizLayer [业务层]
        Manager[Manager/Pipeline]
        Service[Service]
    end
    subgraph DataLayer [数据层]
        Repository[Repository/DAO]
        Integration[Integration Client]
    end
    Controller --> Manager
    Manager --> Service
    Service --> Repository
    Service --> Integration
```

## 4. 核心类与接口说明

### 4.1 核心符号表（Core Symbol Table）
[按职责分组，列出模块内所有核心类/接口。此表替代传统的"附录：核心类说明"。]

| 符号名 | 类型 | 文件路径 | 继承/实现 | 简要说明 |
| :--- | :--- | :--- | :--- | :--- |
| **{职责分组1，如 Manager 层}** | | | | |
| `XxxManager` | class | `manager/XxxManager.java` | extends `AbstractManager` | **核心入口**。`(Request) -> Response`。[职责说明] |
| `YyyManager` | class | `manager/YyyManager.java` | - | [职责说明] |
| **{职责分组2，如 Service 层}** | | | | |
| `XxxService` | interface | `service/XxxService.java` | - | [职责说明] |
| `XxxServiceImpl` | class | `service/impl/XxxServiceImpl.java` | implements `XxxService` | [职责说明] |
| **{职责分组3，如 数据/集成层}** | | | | |
| `XxxRepository` | interface | `repository/XxxRepository.java` | extends `BaseMapper` | [职责说明] |

### 4.2 核心类关系图
[按子模块分组展示类关系图，使用 Mermaid classDiagram]

```mermaid
classDiagram
    class XxxService {
        <<interface>>
        +process(Request) Response
    }
    class XxxServiceImpl {
        -XxxRepository repo
        +process(Request) Response
    }
    class XxxRepository {
        <<interface>>
        +findById(Long) Entity
    }
    XxxService <|.. XxxServiceImpl
    XxxServiceImpl --> XxxRepository
```

---

<!-- ==================== 深层：深度剖析 ==================== -->

## 5. 核心业务流程

### 5.1 主流程时序图

```mermaid
sequenceDiagram
    participant Client as 客户端
    participant Controller as Controller
    participant Manager as Manager
    participant Service as Service
    participant Repository as Repository
    
    Client->>Controller: request
    Controller->>Manager: process(request)
    Manager->>Service: execute(context)
    Service->>Repository: query(condition)
    Repository-->>Service: data
    Service-->>Manager: result
    Manager-->>Controller: response
    Controller-->>Client: response
```

### 5.2 主流程代码调用路径表

> 将上述时序图中的每一跳展开为精确的代码路径，便于开发者按表逐跳定位和调试。

| 序号 | 调用方 | 方法签名 | 被调方 | 方法签名 | 文件路径 | 备注 |
|------|--------|---------|--------|---------|---------|------|
| 1 | `Client` | - | `Controller::handle` | `handle(Request)` | `controller/XxxController.java` | 入口 |
| 2 | `Controller` | `handle()` | `Manager::process` | `process(Request)` | `manager/XxxManager.java` | 业务编排 |
| 3 | `Manager` | `process()` | `Service::execute` | `execute(Context)` | `service/XxxService.java` | 核心逻辑 |
| 4 | `Service` | `execute()` | `Repository::query` | `query(Condition)` | `repository/XxxRepository.java` | 数据访问 |

> **说明**：异步/并发节点用 `[async]` 标注，回调节点用 `[callback]` 标注，条件分支用 `[条件: xxx]` 标注。

### 5.3 关键子流程
[使用 Mermaid flowchart TD 描述关键子流程、决策树]

```mermaid
flowchart TD
    Start([开始]) --> Check{条件判断}
    Check -->|条件A| ProcessA[处理A]
    Check -->|条件B| ProcessB[处理B]
    ProcessA --> End([结束])
    ProcessB --> End
```

### 5.4 基础设施流程（如适用）
[描述数据加载、缓存刷新、索引构建等非业务但关键的基础设施流程]
- **数据加载流程**：[触发条件 -> 加载步骤 -> 索引构建 -> 级联刷新]
- **缓存刷新机制**：[刷新策略 -> 失效处理 -> 一致性保障]

## 6. 核心数据模型

### 6.1 领域对象类图

```mermaid
classDiagram
    class EntityA {
        +Long id
        +String name
        +List~EntityB~ items
    }
    class EntityB {
        +Long id
        +String type
    }
    EntityA --> EntityB
```

### 6.2 对象关系说明
[对核心领域对象逐一说明其职责、关键属性、与其他对象的关系]

## 7. 设计模式与关键技术点

### 7.1 设计模式

#### {模式名称，如策略模式}
- **应用类/场景**：[具体说明在哪些类中应用]
- **代码示例**：
```java
// filepath: 实际路径/XxxStrategy.java
// 策略模式示例代码骨架
```
- **优势**：[说明该模式带来的好处]

### 7.2 关键技术点

#### {技术点名称，如并发处理}
- **实现说明**：[详细说明技术实现方式]
- **代码示例**：
```java
// filepath: 实际路径/ConcurrentProcessor.java
// 关键技术实现代码骨架
```
- **性能数据**（如有）：[性能对比或基准数据]

## 8. 接口设计

### 8.1 REST API / RPC 接口
[接口路径、方法、功能说明、参数与响应]

| 接口路径/方法签名 | HTTP方法/RPC | 功能说明 | 参数 | 响应 |
|------------------|-------------|---------|------|------|

### 8.2 内部服务接口
[接口类、方法签名、功能说明、调用场景]

| 接口类 | 方法签名 | 功能说明 | 调用场景 |
|--------|---------|---------|---------|

## 9. 领域设计与数据结构
[领域模型设计、数据库表设计、实体类设计、DTO/VO 设计等。DDD 相关模块可包含：领域模型、领域服务、仓储设计]

## 10. 配置说明
[模块相关配置项、配置中心 key、默认值、使用点]

| 配置项 | 默认值 | 说明 | 使用位置 |
|--------|--------|------|---------|

## 11. 扩展点与注意事项
[扩展点、注意事项；若有协议/性能/日志脱敏约束在此标注]

- **扩展点**：[列出可扩展的接口或抽象类]
- **注意事项**：[列出开发/维护时需要注意的约束]

## 12. 代码优化建议
[按维度分类（架构、性能、代码质量、可测试性），每条建议使用四段式结构]

### 12.1 {维度}层面

#### 建议 N：{建议标题}

**当前问题**：[描述当前代码存在的问题]

**优化方案**：[描述优化的具体方案]

```java
// 优化代码示例
```

**优势**：
- ✅ [优势1]
- ✅ [优势2]

## 13. 总结

### 13.1 模块优势
[列出模块设计和实现上的优势]

### 13.2 改进空间
[列出可改进的方面]

### 13.3 技术亮点
[列出技术实现上的亮点]

### 13.4 业务价值
[说明模块对业务的价值贡献]

---

## Changelog

| 日期 | 更新模式 | 更新范围 | 变更摘要 |
|------|---------|---------|---------|
| {date} | {full/incremental} | {scope} | {summary} |
