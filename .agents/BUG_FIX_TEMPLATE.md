# Learning System — Bug Fix Task Template

> 用于所有真实 Bug、回归问题、测试遗漏、环境差异问题。
>
> 核心原则：
>
> **Reproduce → Locate → Explain → Test → Fix → Re-test**

即：

```text
先复现
↓
再定位
↓
解释根因
↓
补回归测试
↓
最小修复
↓
重新验证真实场景
```

禁止：

```text
看到报错
↓
猜原因
↓
改代码
↓
pytest 通过
↓
宣布修复
```

---

# 1. Bug Title

```text
填写 Bug 名称
```

推荐格式：

```text
[模块] 用户行为 + 实际错误
```

例如：

```text
[Config] Docker 环境下保存模型 API Key 返回 503
```

---

# 2. Bug Description

描述实际发生了什么。

不要先写解决方案。

格式：

```text
When:
在什么情况下？

Expected:
本应该发生什么？

Actual:
实际上发生了什么？
```

填写：

```text
When:

Expected:

Actual:
```

---

# 3. User Impact

这个 Bug 对用户有什么影响？

```text
填写：
```

例如：

```text
用户无法完成模型配置，
因此 Tutor 无法调用用户指定模型。
```

---

# 4. Severity

Bug 严重程度：

```text
P0 / P1 / P2 / P3
```

建议：

```text
P0
系统不可用 / 数据安全 / 严重数据损坏

P1
核心功能不可用

P2
部分功能异常，有替代路径

P3
低风险 UI / 非核心问题
```

填写：

```text
Severity:

Reason:
```

---

# 5. Environment

必须记录 Bug 出现的真实环境。

## Runtime

```text
Local / Docker / CI / Production-like / Other
```

## OS

```text
Windows / Linux / macOS
```

## Relevant Services

```text
Frontend:
Backend:
PostgreSQL:
Redis:
Qdrant:
LLM Provider:
Other:
```

---

# 6. Reproduction Steps

必须能够稳定复现。

```text
1.
2.
3.
4.
```

例如：

```text
1. docker compose up
2. 登录测试用户
3. 打开模型配置
4. 输入 DeepSeek API Key
5. 点击保存
6. API 返回 503
```

---

# 7. Reproduction Result

```text
REPRODUCED / NOT REPRODUCED / INTERMITTENT
```

填写：

```text
Result:

Frequency:
例如 100% / 3 of 10
```

如果无法复现：

> 不允许直接修改代码。

首先继续收集证据。

---

# 8. Evidence

记录实际证据。

## Error Response

```text
status:

body:
```

## Logs

```text
填写关键日志：
```

## Stack Trace

```text
填写：
```

## Database State

```text
填写：
```

## Runtime State

```text
填写：
```

禁止只根据：

```text
“看起来可能是……”
```

认定根因。

---

# 9. Current Call Chain

先画 Bug 所在调用链。

例如：

```text
Frontend Save Button
↓
PUT /api/config/models/{model_id}/secret
↓
put_model_secret
↓
get_secret_store
↓
WindowsCredentialManagerSecretStore
↓
SecretStoreUnavailable
↓
store = None
↓
HTTP 503
```

填写：

```text
```

---

# 10. Failure Point

Bug 第一次出现错误状态的位置：

```text
填写：
```

注意区分：

```text
Symptom
症状出现的位置

Root Cause
真正产生错误的位置
```

例如：

```text
Symptom:
PUT API 返回 503

Root Cause:
Docker Linux Container 无法访问 Windows Credential Manager
```

---

# 11. Root Cause

必须明确回答：

> 为什么这个 Bug 会发生？

填写：

```text
Root Cause:
```

---

# 12. Five Whys

对于中高风险 Bug，至少做一次简化版 Five Whys。

例如：

```text
Why 1:
为什么 API 返回 503？

因为 SecretStore 为 None。

Why 2:
为什么 SecretStore 为 None？

因为 WindowsCredentialManagerSecretStore 初始化失败。

Why 3:
为什么初始化失败？

因为 Backend 运行在 Linux Docker Container 中。

Why 4:
为什么 Linux Container 还依赖 Windows Credential Manager？

因为 SecretStore 设计基于宿主机能力。

Why 5:
为什么测试没发现？

因为测试 Mock 了 SecretStore，没有验证真实运行环境。
```

填写：

```text
Why 1:

Why 2:

Why 3:

Why 4:

Why 5:
```

---

# 13. Why Existing Tests Missed It

这是 Bug Fix 必填项。

必须回答：

> 为什么已有测试全部通过，但 Bug 仍然存在？

可能原因：

```text
- Mock 掉了真实依赖
- 测试环境与运行环境不同
- 只测试函数，没有测试调用链
- 只验证返回值，没有验证持久化
- 没有 Restart Test
- 没有真实数据库
- 没有 E2E
- Assertion 太弱
- 测试覆盖了代码，但没覆盖业务行为
```

填写：

```text
Existing test gap:
```

---

# 14. Regression Test First

原则：

> 能复现的 Bug，应优先留下一个失败测试，再修代码。

测试名称：

```text
test_<real_behavior>
```

例如：

```text
test_api_key_can_be_persisted_without_windows_credential_manager
```

或：

```text
test_model_secret_remains_configured_after_backend_restart
```

填写：

```text
Regression Test Name:

Before Fix:
PASS / FAIL

Expected Before Fix:
FAIL
```

如果 Bug 无法自动化复现：

说明原因：

```text
```

---

# 15. Test Oracle

明确测试正确性的依据：

```text
Requirement / Acceptance Criteria / User Behavior
```

禁止：

```text
根据当前 implementation 判断正确结果
```

填写：

```text
Correct behavior is defined by:
```

---

# 16. Fix Scope

此次允许修改：

```text
-
-
-
```

---

# 17. Non-goals

此次明确不做：

```text
1.
2.
3.
```

例如：

```text
不引入 Vault
不增加 Secret Rotation
不重构整个 Config 模块
不替换 Auth 系统
```

---

# 18. Proposed Minimal Fix

只写解决当前根因所需的最小方案。

```text
填写：
```

---

# 19. Alternative Solutions

如果存在多个方案：

## Option A

```text
```

优点：

```text
```

缺点：

```text
```

## Option B

```text
```

优点：

```text
```

缺点：

```text
```

---

# 20. Selected Solution

```text
选择：
```

原因：

```text
为什么这是满足当前需求的最简单方案？
```

---

# 21. Over-engineering Check

在 Coding 前检查：

- [ ] 是否新增了当前不需要的抽象？
- [ ] 是否新增了未来功能？
- [ ] 是否顺手重构无关模块？
- [ ] 是否引入新的 Infrastructure？
- [ ] 是否为了一个实现创建多个 Interface？
- [ ] 是否可以直接修改现有模块解决？

如果任何一项为 Yes：

```text
说明为什么必要：
```

---

# 22. Change Budget

默认：

```text
核心修改文件 ≤ 5

新增主要抽象 ≤ 1

新增 Service ≤ 1

新增数据库实体 ≤ 1
```

实际：

```text
Files changed:

New abstractions:

New services:

New entities:
```

超出时必须解释：

```text
```

---

# 23. Coding Rules

AI 修复 Bug 时禁止：

```text
- 顺手格式化整个仓库
- 修改无关模块
- 大规模重命名
- 替换整个技术方案
- 删除测试来让 CI 变绿
- 弱化 Assertion
- Catch Exception 后静默忽略
- 用 fallback 掩盖根因
```

尤其禁止：

```python
try:
    ...
except Exception:
    pass
```

仅仅为了“测试通过”。

---

# 24. Failure Path Review

修复后重新检查：

```text
正常情况
↓
异常情况
↓
恢复情况
```

至少考虑相关项：

- [ ] Invalid Input
- [ ] Missing Data
- [ ] Unauthorized
- [ ] Forbidden
- [ ] Database Failure
- [ ] Redis Failure
- [ ] Qdrant Failure
- [ ] LLM Failure
- [ ] Timeout
- [ ] Service Restart
- [ ] Duplicate Request
- [ ] Concurrent Request

---

# 25. Persistence Check

如果 Bug 涉及数据：

必须验证：

```text
写入
↓
读取
↓
服务重启
↓
再次读取
```

结果：

```text
PASS / FAIL / NOT APPLICABLE
```

---

# 26. User Isolation Check

涉及用户数据必须验证：

```text
User A
≠
User B
```

测试：

```text
A 写入
↓
B 尝试读取
↓
必须失败
```

结果：

```text
PASS / FAIL / NOT APPLICABLE
```

---

# 27. State Transition Check

涉及 LangGraph / Planner / Observer / Memory 时：

```text
Before State
↓
Failing Node
↓
Expected State
↓
Actual State
```

填写：

```text
```

并检查：

- [ ] task_id
- [ ] user_id
- [ ] state owner
- [ ] persistence
- [ ] restore path

---

# 28. Automated Verification

## Regression Test

```text
Command:

Result:
```

## Unit Tests

```text
Command:

Result:
```

## Integration Tests

```text
Command:

Result:
```

## Full Test Suite

```text
Command:

Result:
```

## Lint

```text
Command:

Result:
```

## Type Check

```text
Command:

Result:
```

---

# 29. E2E Reproduction Flow

必须重新执行最初失败的真实路径。

```text
原始 Bug 路径：

User
↓
...
↓
Bug
```

修复后：

```text
User
↓
...
↓
Expected Result
```

结果：

```text
PASS / FAIL / NOT RUN
```

---

# 30. Restart Test

如果 Bug 与：

```text
Persistence
Session
Cache
State
Secret
```

相关，则执行：

```text
操作
↓
确认结果
↓
Restart Service / Container
↓
重新进入
↓
再次确认
```

结果：

```text
PASS / FAIL / NOT RUN
```

---

# 31. Original Bug Verification

必须回答：

> 原来的复现步骤现在还能触发 Bug 吗？

```text
YES / NO / NOT VERIFIED
```

正确修复结果：

```text
NO
```

---

# 32. Regression Safety

检查修复有没有破坏其他路径。

相关模块：

```text
-
-
-
```

相关测试：

```text
-
-
-
```

结果：

```text
PASS / FAIL / NOT RUN
```

---

# 33. Adversarial Review

修复完成后，AI 必须假设：

> 当前 Fix 仍然是错的。

重新尝试寻找：

```text
1. 有没有只修 Symptoms 没修 Root Cause？

2. 有没有环境差异仍然存在？

3. 有没有换一种输入就再次失败？

4. 有没有 Restart 后失败？

5. 有没有 User Isolation 问题？

6. 有没有事务半成功？

7. 有没有测试 Mock 掉核心依赖？
```

发现问题：

```text
填写：
```

---

# 34. Fake Fix Check

禁止以下“假修复”：

```text
异常被 catch，所以不报错了

返回 200，但数据没保存

测试通过，但真实服务没启动

Mock 成功，但真实依赖仍失败

UI 显示成功，但 Backend 失败

增加 fallback，实际问题仍存在

删掉失败测试

把 Assertion 改弱
```

确认：

- [ ] 没有 Fake Fix

---

# 35. Human Review

人工必须理解：

- [ ] Bug 为什么出现
- [ ] 为什么原测试没发现
- [ ] 根因在哪一层
- [ ] Fix 改了什么
- [ ] 为什么这是最小方案
- [ ] Regression Test 在防什么
- [ ] 有没有未验证风险

---

# 36. Definition of Fixed

Bug 只有同时满足以下条件，才可以标记 Fixed：

```text
□ Bug 可以稳定复现或已有足够证据

□ Root Cause 已确定

□ Existing Test Gap 已解释

□ Regression Test 已建立

□ Regression Test 修复前失败

□ 修复范围最小

□ 修复后 Regression Test 通过

□ 必要 Integration Tests 通过

□ 原始真实场景重新执行通过

□ 必要 Restart Test 通过

□ 未破坏相关旧功能

□ 未引入明显安全问题
```

---

# 37. AI Completion Report

AI 最终必须输出：

## Bug

```text
发生了什么？
```

## Root Cause

```text
真正根因是什么？
```

## Why Tests Missed It

```text
为什么以前测试没发现？
```

## Fix

```text
具体怎么修？
```

## Regression Test

```text
新增了什么防复发测试？
```

## Verification

```text
Unit:
PASS / FAIL / NOT RUN

Integration:
PASS / FAIL / NOT RUN

Full Suite:
PASS / FAIL / NOT RUN

E2E:
PASS / FAIL / NOT RUN

Restart:
PASS / FAIL / NOT RUN

Manual:
PASS / FAIL / NOT RUN
```

## Remaining Risks

```text
仍未排除什么？
```

## Not Verified

```text
什么没有实际验证？
```

---

# 38. Final Bug Fix Gate

宣布：

```text
BUG FIXED
```

之前必须回答：

## REPRODUCE

原 Bug 是怎么产生的？

```text
```

## ROOT CAUSE

为什么产生？

```text
```

## TEST GAP

为什么原测试没抓住？

```text
```

## FIX

到底修改了什么？

```text
```

## EVIDENCE

有什么证据证明真实 Bug 消失了？

```text
```

如果最后一个答案只有：

```text
All tests passed.
```

仍然不能证明 Bug 已修复。

真正需要的是：

```text
Regression Test
+
Integration Evidence
+
Original Scenario Re-test
```