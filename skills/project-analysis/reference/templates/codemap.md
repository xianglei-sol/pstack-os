# 模板：CodeMap_{Module}.md（分模块代码地图）

> project-analysis v7 模板库文件。写对应产出文档时**只读本文件**；占位符 `{...}` 按实际项目替换；由 `project_analysis.prompt.md` §5 索引。

> 模块级代码导航地图，提供高密度的代码定位与骨架信息。

**复杂模块**（复杂度为「复杂」的模块）：目录树须细化到**子包级**，每个子包有职责说明；须提供关键类/接口清单（建议 Top 20 或按链路重要性排序）及至少 1 条典型调用链路（文字版，必要时 Mermaid）。

---

<!-- DOC_META
prompt_version: v7
mode: {full | incremental | targeted}
source_commit: {git_short_hash}
source_timestamp: {ISO 8601}
last_updated: {ISO 8601}
update_scope: {full | module:{模块名}}
update_summary: "{描述}"
doc_type: codemap
-->

# {Module} Code Map

## 0. 模块概览 (Overview)
- **职责**: 一句话描述该模块在分层架构中的位置.
- **Semantic Tags**: `#HighConcurrency`, `#StateMachine`, `#CoreLink` (可选)
- **复杂度**: 复杂 | 中等 | 基础 | 辅助（可选）
- **Key Tech**: [仅列出该模块特有的、区别于项目公共技术栈的技术，如 `Disruptor`, `Protostuff+Zstd`]（可选）

## 1. 模块上下文 (Context: Infra & Deps)
| 类型 (Type) | 依赖对象/Key (Dependency) | 说明/表名/默认值 (Description) | 超时/重试/降级 | 是否核心链路 |
| :--- | :--- | :--- | :--- | :--- |
| **Integration** | `XxxService` (Dubbo/Http) | 说明 | 如 3s/重试2次/降级 | 是/否 |
| **Database** | `XxxRepository` | Table: `xxx` | - | 是/否 |
| **Config** | `xxx.key` | Default: `value` | - | - |

## 2. 核心类骨架 (Core Code Skeletons)
（复杂模块可先列「关键类清单」表：类名、路径、职责、是否热点路径，再贴骨架代码）
```java
// filepath: 实际路径/ClassName.java
@Service
public class SearchManager {
    @Resource
    private XxxService xxxService;

    public Response search(Request request) {
        // Validation... / Orchestration... / return response;
    }
}
```

## 3. 领域模型精简 (Key Domain Models)
```java
// filepath: 实际路径/BO.java
public class XxxBO {
    private String field1; // 说明
    private List<YyyBO> items;
}
```

## 4. 关键链路 (Critical Paths)
1. `Facade.method` -> `Manager.validate` -> ...
2. **Data Flow**: `Request` -> `Context` -> `Response`
（复杂模块须至少 1 条典型调用链路；若有协议/序列化约束在此或模块分析中标注）

> **交叉引用**：本模块参与的端到端业务链路的完整代码调用路径表，见 `PROJECT_OVERVIEW.md` §7 对应链路小节。此处仅列出模块内部的关键调用链路。

---

## Changelog

| 日期 | 更新模式 | 更新范围 | 变更摘要 |
|------|---------|---------|---------|
| {date} | {full/incremental} | {scope} | {summary} |
