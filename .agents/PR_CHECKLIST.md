# Learning System — Pull Request Checklist

## PR 基本信息

### Problem

本 PR 解决的问题：

```text
填写：
```

### Root Cause

已确认的根因：

```text
填写：
```

### Expected Behavior

修改完成后的预期行为：

```text
填写：
```

---

# Acceptance Criteria

- [ ] AC-1：
- [ ] AC-2：
- [ ] AC-3：

---

# Non-goals

本 PR 明确不处理：

```text
1.
2.
3.
```

---

# Architecture

## 修改前

```text
A
↓
B
↓
C
```

## 修改后

```text
A
↓
B
↓
X
↓
C
```

---

# Impacted Modules

本次涉及：

- [ ] Frontend
- [ ] API Router
- [ ] Service
- [ ] Repository
- [ ] PostgreSQL
- [ ] Redis
- [ ] Qdrant
- [ ] RAG
- [ ] LangGraph
- [ ] Planner
- [ ] Observer
- [ ] Memory
- [ ] Authentication
- [ ] Authorization
- [ ] Secret / Encryption
- [ ] Streaming
- [ ] Docker / Infrastructure
- [ ] Other:

---

# Scope Control

- [ ] 修改只解决当前问题
- [ ] 没有无关重构
- [ ] 没有增加未要求功能
- [ ] 没有为了未来需求提前设计
- [ ] 没有无意义抽象
- [ ] 修改文件数量合理

如果新增抽象，请说明原因：

```text
填写：
```

---

# State Review

如果涉及状态：

### Source of Truth

```text
填写：
```

### State Transition

```text
Before State
↓
Node / Service
↓
After State
```

检查：

- [ ] 明确谁创建状态
- [ ] 明确谁修改状态
- [ ] 明确谁读取状态
- [ ] 明确谁持久化状态
- [ ] 明确如何恢复状态
- [ ] task_id 正确贯穿
- [ ] user_id 正确贯穿

---

# Database / Persistence

如涉及数据库：

- [ ] 数据模型正确
- [ ] Migration 已检查
- [ ] Transaction 边界明确
- [ ] 失败不会留下明显半完成状态
- [ ] 服务重启后数据仍存在
- [ ] 用户数据隔离正确

---

# Security

如涉及认证 / Secret：

- [ ] 不存储明文 Secret
- [ ] 日志不输出 Secret
- [ ] Response 不泄漏 Secret
- [ ] Authorization 已验证
- [ ] User A 无法访问 User B 数据
- [ ] 错误场景不会绕过权限

---

# Tests

## Unit Tests

- [ ] 已补充必要 Unit Tests
- [ ] 测试验证业务行为而非内部实现

测试：

```text
列出：
```

---

## Integration Tests

- [ ] 已补充必要 Integration Tests
- [ ] 核心依赖未被不合理 Mock

真实参与测试的组件：

```text
填写：
```

---

## Regression Tests

如果这是 Bug 修复：

- [ ] 已增加 Regression Test

Bug 对应测试：

```text
填写：
```

---

# Fake Green Check

确认没有出现：

- [ ] 只测试 HTTP Status
- [ ] Mock 掉本次真正修改的核心模块
- [ ] 只测试 Happy Path
- [ ] 测试根据 Implementation 编写
- [ ] 没有检查数据库最终状态
- [ ] 没有检查持久化结果
- [ ] 没有检查权限边界
- [ ] 没有检查重启后行为

---

# Failure Path

本 PR 已考虑：

- [ ] Invalid Input
- [ ] Missing Data
- [ ] Unauthorized
- [ ] Forbidden
- [ ] Database Failure
- [ ] External API Failure
- [ ] LLM Failure
- [ ] Timeout
- [ ] Duplicate Request
- [ ] Restart
- [ ] Concurrency

不适用项可忽略。

---

# Automated Verification

### Unit

```text
command:
result:
```

### Integration

```text
command:
result:
```

### Full Test Suite

```text
command:
result:
```

### Lint

```text
command:
result:
```

### Type Check

```text
command:
result:
```

---

# E2E Verification

## User Flow

```text
用户入口
↓
...
↓
最终结果
```

验证结果：

```text
PASS / FAIL / NOT RUN
```

---

# Manual Verification

人工实际执行：

```text
填写：
```

结果：

```text
PASS / FAIL / NOT RUN
```

---

# Risk Level

本 PR 风险：

```text
LOW / MEDIUM / HIGH
```

原因：

```text
填写：
```

---

# AI Review

AI Review 已检查：

- [ ] Hidden Side Effect
- [ ] Over-engineering
- [ ] Unnecessary Abstraction
- [ ] State Duplication
- [ ] Missing Failure Path
- [ ] Security
- [ ] Mock Abuse
- [ ] Transaction Risk
- [ ] Persistence Risk
- [ ] User Isolation

---

# Human Review

我能够解释：

- [ ] 为什么要改
- [ ] 当前调用链
- [ ] 修改后的调用链
- [ ] 主要数据流
- [ ] 核心状态变化
- [ ] 主要失败场景
- [ ] 为什么没有采用更复杂方案

---

# Merge Gate

只有以下全部满足才能 Merge：

- [ ] Requirement 满足
- [ ] Acceptance Criteria 满足
- [ ] Non-goals 未突破
- [ ] 核心代码可解释
- [ ] 测试不是 Fake Green
- [ ] 必要 Integration Test 通过
- [ ] 高风险功能完成 E2E
- [ ] 无已知阻断级 Bug
- [ ] 无明显安全风险

---

# Final Evidence

## WHY

为什么这个修改是必要的？

```text
填写：
```

## HOW

系统调用链发生了什么变化？

```text
填写：
```

## EVIDENCE

什么证据证明修改有效？

```text
填写：
```