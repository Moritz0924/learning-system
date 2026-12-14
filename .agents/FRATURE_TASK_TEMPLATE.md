# Learning System — Feature Task Template

> 每一个需要 Codex 实现的 Feature / Bug Fix，建议先填写此模板，再交给 AI。

---

# 1. Task

## Title

```text
填写任务名称
```

---

# 2. Problem

当前真实问题是什么？

不要写解决方案。

错误：

```text
重构 SecretStore
```

正确：

```text
Docker 环境中用户保存 API Key 时返回 503，
导致模型配置无法持久化。
```

填写：

```text
```

---

# 3. User Impact

这个问题对用户造成什么影响？

```text
填写：
```

---

# 4. Expected Behavior

功能正确时，完整行为是什么？

```text
用户操作
↓
系统处理
↓
数据变化
↓
返回结果
```

填写：

```text
```

---

# 5. Acceptance Criteria

### AC-1

```text
```

### AC-2

```text
```

### AC-3

```text
```

### AC-4

```text
```

---

# 6. Non-goals

本次明确不做：

```text
1.

2.

3.
```

AI 不允许自行突破此边界。

---

# 7. Current Architecture

当前调用链：

```text
Frontend
↓
API
↓
Service
↓
Repository
↓
Infrastructure
```

替换为真实链路：

```text
```

---

# 8. Current State Flow

如果涉及 LangGraph / Memory / Planner / Observer：

```text
Old State
↓
Current Node
↓
New State
```

填写：

```text
```

---

# 9. Suspected Root Cause

如果已有判断：

```text
填写：
```

如果未知：

```text
UNKNOWN — AI must investigate before coding.
```

---

# 10. Investigation Requirements

AI Coding Agent 在修改代码前必须：

```text
1. 找到真实调用链
2. 找到 Root Cause
3. 找出相关文件
4. 判断数据 Source of Truth
5. 检查是否存在环境差异
6. 检查当前测试为什么没发现问题
```

---

# 11. Before Coding Output

AI 开始 Coding 前必须先输出：

## Root Cause

```text
```

## Current Flow

```text
```

## Impacted Files

```text
```

## Proposed Change

```text
```

## Alternative Options

如果存在：

```text
Option A:

Option B:
```

## Selected Minimal Solution

```text
```

## Test Plan

```text
```

---

# 12. Engineering Constraints

必须遵守：

```text
- 优先最小修改
- 不进行无关重构
- 不新增未要求功能
- 不为未来需求过度抽象
- 优先复用现有模块
- 不修改无关公共 API
- 不改变现有行为，除非 Requirement 明确要求
```

---

# 13. Complexity Budget

本任务默认预算：

```text
核心修改文件 ≤ 5

新增主要抽象 ≤ 1

新增 Service ≤ 1

新增数据库实体 ≤ 1
```

如果超过：

AI 必须解释：

```text
为什么无法使用更简单方案。
```

---

# 14. Files Allowed To Modify

已知可修改：

```text
-
-
-
```

---

# 15. Files Prefer Not To Modify

```text
-
-
-
```

如 AI 认为必须修改：

先说明原因。

---

# 16. Database Requirements

如适用：

```text
Source of Truth:

Transaction Boundary:

Persistence Requirement:

Migration Required:
YES / NO
```

---

# 17. State Requirements

如适用：

```text
State Owner:

State Reader:

State Writer:

Persistence Layer:

Restore Path:
```

必须确认：

```text
task_id 是否贯穿？

user_id 是否贯穿？
```

---

# 18. Security Requirements

如果涉及：

```text
Auth
Secret
API Key
Token
User Data
```

必须验证：

```text
- 用户隔离
- 权限验证
- 数据不明文泄漏
- 日志不泄漏
- API Response 不泄漏
```

---

# 19. Test Requirements

## Unit Test

必须覆盖：

```text
-
-
```

---

## Integration Test

真实依赖：

```text
-
-
```

禁止 Mock：

```text
-
-
```

---

## Regression Test

如果是 Bug：

必须增加能够复现旧 Bug 的测试。

```text
Test Name:

Expected:
```

---

# 20. Adversarial Test

AI 完成实现后：

不要参考已有测试结论。

根据 Requirement 重新思考：

```text
如何证明当前实现可能是错的？
```

至少尝试：

```text
1.
2.
3.
```

---

# 21. E2E Flow

必须验证的真实用户链路：

```text
User
↓
Frontend
↓
API
↓
Service
↓
Persistence / RAG / LLM
↓
Frontend
```

具体：

```text
```

---

# 22. Restart / Persistence Check

如果涉及持久化：

```text
操作
↓
保存
↓
重启相关服务
↓
重新读取
↓
结果仍正确
```

要求：

```text
YES / NO / NOT APPLICABLE
```

---

# 23. Manual Verification

人工需要最终确认：

```text
1.
2.
3.
```

---

# 24. Definition of Done

只有满足以下条件任务才算完成：

```text
□ Root Cause 已确认

□ 修改范围合理

□ Acceptance Criteria 全部满足

□ Non-goals 未突破

□ Unit Test 通过

□ Integration Test 通过

□ Bug 有 Regression Test

□ 必要 E2E 通过

□ 高风险代码完成 Review

□ 无明显安全问题

□ 核心代码可以解释
```

---

# 25. AI Completion Report

Coding Agent 最终输出必须包含：

## Changed

```text
实际修改内容
```

## Why

```text
为什么这样修改
```

## Files

```text
修改文件
```

## Tests Run

```text
执行过哪些测试
```

## Verification Status

```text
Unit:
PASS / FAIL / NOT RUN

Integration:
PASS / FAIL / NOT RUN

E2E:
PASS / FAIL / NOT RUN

Manual:
PASS / FAIL / NOT RUN
```

## Remaining Risks

```text
仍然存在的风险
```

## Not Verified

```text
没有验证的内容
```

禁止将：

```text
NOT RUN
```

描述为：

```text
PASS
```

---

# 26. Final Question

在宣布任务完成前，AI 必须重新回答：

```text
WHY
为什么修改？

HOW
修改了哪条调用链？

EVIDENCE
有什么证据证明它真的正确？
```

如果 Evidence 仅仅是：

```text
代码看起来正确
```

则任务尚未完成。