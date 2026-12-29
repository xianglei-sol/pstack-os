---
name: principle-test-behavior
description: "测试公开接口与真实结果，避免重度 mock 内部实现，严禁删断言或放宽阈值。"
---

# principle-test-behavior

测试要锁住用户可感知的行为，而不是锁死重构空间。

## 规则

- 优先测试公开 API、CLI 命令、返回契约与边界/失败分支，而非对私有方法打满 mock。
- 使用真实临时目录、真实 subprocess 或合成夹具验证关键路径（Windows 含 `git` 的临时目录统一 `ignore_cleanup_errors=True`）。
- **反作弊红线**：严禁删除失败断言、注释测试、放宽阈值或塞入假值冒充通过。
- 测试夹具中禁止出现明文凭据或历史失效用户名，统一动态拼接构造。
