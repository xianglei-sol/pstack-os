# 模板：PROJECT_OVERVIEW.md（项目全景，含模块概要）

> project-analysis v7 模板库文件。写对应产出文档时**只读本文件**；占位符 `{...}` 按实际项目替换；由 `project_analysis.prompt.md` §5 索引。


---

<!-- DOC_META
prompt_version: v7
mode: {full | incremental | targeted}
source_commit: {git_short_hash}
source_timestamp: {ISO 8601}
last_updated: {ISO 8601}
update_scope: {full | overview}
update_summary: "{描述}"
doc_type: overview
-->

# 项目概览文档

## 1. 项目基本信息
- **项目名称**：[从 pom.xml 或配置中提取]
- **项目版本**：[版本号]
- **项目描述**：[简要说明项目用途和业务领域]
- **开发语言**：Java [版本]
- **构建工具**：Maven/Gradle [版本]

## 2. 技术栈
### 2.1 核心框架
- **应用框架**：Spring Boot [版本] / Spring Framework [版本]
- **Web 框架**：Spring MVC / Spring WebFlux
- **ORM 框架**：MyBatis / JPA/Hibernate / MyBatis-Plus
- **其他核心框架**：[列出]

### 2.2 中间件与工具
- **数据库**：MySQL/PostgreSQL/Oracle [从配置推断]
- **缓存**：Redis / Caffeine [从依赖推断]
- **消息队列**：RabbitMQ / Kafka / RocketMQ 等
- **其他中间件**：[列出]

### 2.3 工具库
- **工具类**：Hutool / Guava / Apache Commons 等
- **JSON 处理**：Jackson / Fastjson / Gson
- **日志框架**：Logback / Log4j2
- **其他工具**：[列出]

## 3. 技术路线
### 3.1 架构模式
- [MVC / DDD / 微服务 / 单体应用]
- [分层架构 / 六边形架构 / CQRS 等]

### 3.2 技术方案概述
- **数据访问方案**：[描述持久化策略]
- **缓存方案**：[缓存策略和使用场景]
- **安全方案**：[认证授权方案]
- **事务管理**：[事务处理方式]
- **异常处理**：[全局异常处理策略]
- **日志方案**：[日志记录和管理策略]
- **接口规范**：[RESTful / RPC / GraphQL 等]

## 4. 代码分层说明
### 4.1 总体分层结构
[分层示意图：controller / service / repository / domain / dto / common 等]

### 4.2 各层职责说明
- **Controller 层**：[职责说明]
- **Service 层**：[职责说明]
- **Repository/DAO 层**：[职责说明]
- **Domain/Entity 层**：[职责说明]
- **DTO/VO 层**：[职责说明]
- **Common/Util 层**：[职责说明]

## 5. 主要技术方案简述
[按方案列出：应用场景、技术选型、实现要点]

## 6. 模块关系与业务全景图
[使用 Mermaid graph 展示全部模块的依赖方向与业务上下游关系，一图看清模块间调用链路]

```mermaid
graph TB
    ModuleA[模块A] --> ModuleB[模块B]
    ModuleA --> ModuleC[模块C]
    ModuleB --> ModuleD[模块D]
    ModuleC --> ModuleD
```

[可附简短文字说明关键模块的上下游关系和协作方式]

## 7. 核心业务链路概览
[列出项目所有核心业务场景的端到端请求链路，按业务域分组。每条链路须包含：概要流程、**完整代码调用路径表**（逐跳的类名+方法名+文件路径）、可选 Mermaid 时序图。]

> **要求**：
> - 覆盖所有核心业务场景的主链路（不限于 1-3 条，按业务域分组列出）。
> - 每条链路必须提供「代码调用路径表」，精确到 `类名::方法名` + `文件路径`，使开发者可按表逐跳定位代码。
> - 跨模块链路须标注每一跳所属的模块名。
> - 链路中涉及的异步/并发/回调节点须用 `[async]` / `[callback]` 标注。

### 7.1 [链路名称，如：标准搜索链路]

**概要流程**：
```
入口(Facade/Controller) -> 业务编排(Manager/Pipeline) -> 核心计算(Service/Processor) -> 数据访问(Repository/Integration) -> 响应组装
```

**代码调用路径表**：

| 序号 | 调用方 | 方法签名 | 被调方 | 方法签名 | 文件路径 | 所属模块 | 备注 |
|------|--------|---------|--------|---------|---------|---------|------|
| 1 | `Client` | HTTP/RPC | `XxxFacadeImpl::method` | `method(Request)` | `facade-impl/.../XxxFacadeImpl.java` | facade-impl | 入口 |
| 2 | `XxxFacadeImpl` | `method()` | `XxxManager::process` | `process(Request)` | `biz/.../XxxManager.java` | biz | 业务编排 |
| 3 | `XxxManager` | `process()` | `YyyService::execute` | `execute(Context)` | `biz/.../YyyService.java` | biz | 核心逻辑 |
| 4 | `YyyService` | `execute()` | `ZzzRepository::query` | `query(Condition)` | `repository/.../ZzzRepository.java` | repository | 数据访问 |
| 5 | `YyyService` | `execute()` | `ExtClient::call` | `call(Param)` | `integration/.../ExtClient.java` | integration | 外部调用 [async] |

[可附 Mermaid sequenceDiagram 进一步可视化]

### 7.2 [链路名称，如：支付回调链路]
（同上格式，按实际业务链路逐条列出）

## 8. 模块概要
以下为各模块的精简概述，详细分析见各模块的 `MODULE_{模块名}.md`。

### 8.1 {模块名A}
- **职责**：[1-2 句描述模块在系统中的作用]
- **依赖关系**：
  ```
  {模块名A}
    ├── {依赖模块X} ({能力说明})
    ├── {依赖模块Y} ({能力说明})
    └── {依赖模块Z} ({能力说明})
  ```
- **核心功能**：
  - 功能1：[简述]
  - 功能2：[简述]
- **关键技术**：[1-2 行，如 Pipeline 模式、Dubbo RPC、Redis 缓存]

### 8.2 {模块名B}
（同上格式，按实际模块逐个列出）

## 9. 模块列表
| 模块名称 | 模块路径 | 功能描述 | 主要技术 | 复杂度 | 文档状态（可选） |
|---------|---------|---------|---------|--------|------------------|

## 10. 项目目录结构
[完整项目目录树，标注关键目录和文件]

## 11. 启动与部署
- **启动类**：[主启动类路径]
- **配置文件位置**：[配置文件路径]
- **端口配置**：[应用端口]
- **环境配置**：[dev/test/prod 说明]

## 12. 常用查询与问题定位速查

### 12.1 常用查询速查表
| 需求 | 关键词 | 定位位置 |
|------|--------|---------|

### 12.2 常见问题与定位导航
| 问题类型 | 涉及的类/文档节 | 代码路径或锚点 |
|----------|-----------------|----------------|
| 协议/DTO 修改 | facade-impl、client-spi 序列化 | 见 CodeMap_xxx §x |
| 核心业务链路 | biz pipeline/manager | 见 CODE_INDEX §3.1、CodeMap_Biz |
| 外部调用与集成 | integration、RPC/HTTP Client | 见第三方集成索引、CodeMap_Integration |
| 规则与静态数据 | repository | 见 CodeMap_Repository |
| 缓存 | common-cache、biz cache | 见 MODULE_CommonCache、配置索引 |

## 13. 设计模式应用索引
| 设计模式 | 应用位置 | 文件路径 |
|---------|---------|---------|

---

## Changelog

| 日期 | 更新模式 | 更新范围 | 变更摘要 |
|------|---------|---------|---------|
| {date} | {full/incremental} | {scope} | {summary} |
