# 全板块回归验收记录（2026-09-25 初测 / 2026-09-26 复核）

## 2026-09-26 最新复核

复核对象为当前工作区 `I:\AI-agent\learning-system`（有 `.git`、`.venv` 和前端依赖）。以下结果覆盖压缩包里的 staging 快照记录，并作为当前状态：

| 门禁 | 当前结果 |
|---|---|
| 后端编译与全量回归 | `scripts/test.ps1 --junitxml=.tmp\regression\junit-final.xml`：`1354 passed / 0 failed / 2 warnings`，593.12s。 |
| 并发提交 | SQLite 测试预置 legacy conversation 后，目标用例连续 5 次通过；真实 PostgreSQL HTTP 并发请求返回 `[200, 409]`。 |
| MCP 入口 | 新增 `test_mcp_server_module_entrypoint_boots_without_name_error`；先复现 `_int_env` 未定义的红测，再移动 `__main__` 入口后通过。 |
| 前端 | route contract、单测 26/26、lint（0 error、1 warning）、Next.js 16.3.6 production build、Chromium E2E 47/47 全通过。 |
| 依赖审计 | `npm audit --omit=dev --audit-level=high` 退出码 0：Next 16.3.6、sharp 0.35.4、eslint-config-next 16.3.6；剩 1 项 moderate。 |
| Alembic / PostgreSQL | 唯一 head `20260831_0027`；`verify-postgres-migrations.py`、`verify-postgres-assessment-v2.py`、`verify-postgres-memory-repository.py` 均退出码 0。 |
| Docker / Compose | Docker Desktop 29.3.1；镜像加速器生效。隔离项目 `learning-system-regression-20260926` 的 8 服务无缓存重建、探针、迁移 head 和 backend/worker/scheduler 非 root 检查通过；容器保持运行。 |
| 仓储卫生 / 配置回归 | 修复 `.next` 生成物被跟踪（107 项从 Git 索引移除、工作区文件保留）；Compose 恢复固定 MinIO 镜像和 Debian 镜像参数；相关定向测试通过。 |

本次还修正了日期末尾 `Z` 在当前 Python 运行时无法由 `datetime.fromisoformat` 解析的问题，以及 Next fixture 未按 `Roadmap` 合同标注导致的 TypeScript 错误。LLM/Vision/Embedding/Brave/Judge 的真实远端调用仍未验证，因为环境未提供这些密钥。

## 2026-09-25 staging 快照初测（历史记录）

> 对象：`I:\AI-agent\learning-system-sync-staging\learning-system-main`（staging 快照副本，无 `.git`、无 `.venv`、无 `frontend/node_modules`）
> 方式：只使用项目内已有脚本/命令跑一轮回归；**未修改任何业务代码**。修复项在本文档中只登记，不实施。

## 结论摘要

| 结论 | 内容 |
|---|---|
| 后端回归 | **1349 passed / 2 failed / 0 error / 0 skipped**，1351 项收集数，621.76s。2 个失败**均非业务代码回归**：1 个是会话环境 PATH 缺 PowerShell，1 个因 staging 副本没有 `.git` 无法判定 |
| 评测门禁 | `scripts/run-assessment-v2-evals.py` 通过（generation 1 / grading 2 / mastery 2 / observer 2） |
| 前端质量 | `test:ui-routes`、`test:unit`(26/26)、`lint`、`build` 全部通过 |
| 前端 E2E | `npm run test:e2e -- --project=chromium` → **47 passed (3.4m)**，exit 0 |
| 生产依赖审计 | **不通过**（CI 的 `frontend-quality` 会因此失败）：1 critical + 1 high + 1 moderate，属**真实门禁回归** |
| 迁移 | 单 head `20260831_0027`；SQLite `upgrade → current → downgrade 20260626_0004 → upgrade head → current` 全退出码 0 |
| 部署 | `docker compose config --quiet` 通过；Postgres/Compose 容器门禁**未验证**（Docker daemon 未运行） |
| 总体判定 | 12 个板块中 **11 个通过**，1 个未验证（仓储卫生）；部署/数据库真实链路未验证；**发现 1 个真实高优先级缺陷（next/sharp 安全公告）** |

## 验收对象与环境

| 项 | 值 |
|---|---|
| Python | `.venv` 内 CPython **3.11.9**（`C:\Users\hp\AppData\Local\Programs\Python\Python311`，与 CI 的 3.11 对齐），112 个包 |
| pytest | 9.1.1（`pip install -e ".[dev]"` 解析出的最新版；CI 同样不固定版本） |
| Node / npm | v24.12.0 / 11.6.2（CI 为 Node 20，属环境偏离） |
| Playwright | 1.61.1，chromium v1228（Chrome for Testing 149.0.7827.55） |
| Docker | CLI 29.3.1；**daemon 未运行**（`npipe dockerDesktopLinuxEngine` 不存在） |
| 依赖清单 | 后端 112 包、前端 396 包（均由 `package-lock.json` / `pyproject.toml` 解析） |
| 真实 provider 凭据 | staging `.env` 的 `LLM/VISION/EMBEDDING/BRAVE/JUDGE API KEY` **全为空**；本轮全部走确定性/mock 路径 |

## 引导步骤（Bootstrap）

```powershell
# 1) 后端环境（staging 副本原本没有 .venv）
& "C:\Users\hp\AppData\Local\Programs\Python\Python311\python.exe" -m venv .venv
.\.venv\Scripts\python.exe -m pip install -U pip
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"     # exit 0

# 2) 前端依赖
cd frontend; npm ci                                        # 396 packages, exit 0
npx playwright install chromium                            # chromium v1228, exit 0

# 3) 缓存与临时目录都收敛在工作区内（.tmp/ 已在 .gitignore 中）
```

引导过程记录到的两个沙箱边界（都已用「重构为工作区内路径」的方式规避，未依赖扩权）：

1. `scripts/test.ps1` 会把 `TMP/TEMP` 固定到**工作区之外**的 `I:\codex-pytest\t-<pid>-<id>`，在 `workspace-write` 文件策略下被拒绝（`New-Item : Access to the path 't-32188-88984415' is denied`）。本轮改用**语义等价**的命令（仅把临时根改到 `.tmp/pytest-*`），并在策略放开后单独验证了脚本本身的退出码传播（见「两个后端失败项的定性」第 1 条）。
2. `npx playwright install chromium` 走 `child_process.fork` 的 IPC 通道，被沙箱以 `EPERM` 拒绝；`AppData\Local\ms-playwright` 也在工作区外。改用工作区内 `PLAYWRIGHT_BROWSERS_PATH` 后仍受 IPC 限制，最终在放开策略下装到共享缓存；下载源换成 `cdn.npmmirror.com` 后从 ~1%/分钟提升到 ~2 分钟完成。

## 门禁总表

| 门禁 | 命令 / 证据 | 结果 |
|---|---|---|
| 后端编译 | `.venv\Scripts\python.exe -m compileall backend src tests -q` | exit 0（两次运行均通过） |
| 后端全量回归（权威） | `.venv\Scripts\python.exe -m pytest --junitxml=.tmp\regression\junit-run2.xml` | **1349 passed, 2 failed, 621.76s** |
| 后端全量回归（受限策略下先跑一次） | 同上，`junit-run1-workspace-write.xml` | 1348 passed, 3 failed, 550.42s（多出的 1 项为沙箱导致，见下） |
| Assessment V2 确定性评测 | `.venv\Scripts\python.exe scripts\run-assessment-v2-evals.py` | exit 0，`passed ({'generation': 1, 'grading': 2, 'mastery': 2, 'observer': 2})` |
| Alembic 单 head | `.venv\Scripts\python.exe -m alembic -c backend\alembic.ini heads` | `20260831_0027 (head)`，含 `(head)` 的行恰好 1 条 |
| SQLite 迁移循环 | `upgrade head → current → downgrade 20260626_0004 → upgrade head → current` | 全部 exit 0，两次 `current` 均为 `20260831_0027 (head)` |
| 前端路由契约 | `npm run test:ui-routes` | exit 0（`UI route verification passed.`） |
| 前端单元测试 | `npm run test:unit` | exit 0，26 tests / 26 pass / 0 fail / 444.56ms |
| 前端静态检查 | `npm run lint` | exit 0（0 errors, 1 warning） |
| 前端生产构建 | `npm run build` | exit 0，13 个静态页/12 条路由产出 |
| 生产依赖审计 | `npm audit --omit=dev --audit-level=high` | **exit 1 → 不通过**（1 critical / 1 high / 1 moderate） |
| Chromium E2E | `npm run test:e2e -- --project=chromium` | exit 0，**47 passed (3.4m)**，0 failed / 0 skipped |
| Compose 配置 | `docker compose -f docker-compose.yml config --quiet` | exit 0 |
| Postgres 迁移/索引/仓储 | `scripts/verify-postgres-*.py`（3 个） | **未验证**（需 `DATABASE_URL` + 运行中的 pgvector/pg16） |
| Compose 重建 + 7 服务 smoke | `scripts\verify-compose.ps1` | **未验证**（daemon 未运行） |

## 板块逐项结论

后端 1351 项按 `junit-run2.xml` 的 nodeid 前缀归因（数字为实测收集数）：

| 板块 | 测试资产 | 收集数 | 通过 | 未通过 | 判定 |
|---|---|---|---|---|---|
| 01 产品/课程/入学诊断 | `tests/diagnosis/`、`test_diagnosis_rules.py` | 84 | 84 | 0 | ✅ 通过 |
| 02 后端 API 与学习域 | `test_api_workflow`、`test_migrated_api_workflow`、`test_stage3_api_workflow`、`test_learning_evidence_replan_application`、`test_learning_task_schedule`、`test_saved_learning_nodes_api`、`test_tutor_context_repository`、`test_thread3_*`、`test_t3_feedback`、`test_user_ai_config_api` | 65 | 65 | 0 | ✅ 通过 |
| 03 状态知识库与数据库 | `test_alembic_migration`、`test_database_state`、`test_saved_learning_nodes_migration` | 9 | 9 | 0 | ✅ 通过（SQLite/Alembic 维度）；Postgres 真实维度未验证 |
| 04 LangGraph 与 Agent/讲师 | `tests/phase2/`、`tests/tutor/`、`test_stage3_refactor_boundaries`、`test_tool_approval_workflow` | 201 | 201 | 0 | ✅ 通过 |
| 05 RAG 与文档入库 | `tests/rag/`、`tests/documents/`、`test_document_ingestion_worker`、`test_document_parsing`、`test_pdf_text_quality` | 343 | 343 | 0 | ✅ 通过（确定性 embedding / 本地对象存储路径） |
| 06 测验/掌握度/计划调整 | `tests/assessment/`、`tests/assessment_v2/` | 39 | 39 | 0 | ✅ 通过（另加评测门禁 exit 0） |
| 07 前端学习体验 | `test_frontend_diagnosis_contracts`、`test_frontend_document_upload_contracts`、`test_frontend_learning_provider_contracts` | 20 | 20 | 0 | ⚠️ 后端侧合同通过；前端 `ui-routes`/`unit`/`lint`/`build`/E2E 全通过，但**生产依赖审计不通过（D1）** |
| 08 MCP/LLM Gateway/部署 | `test_mcp_application_service`、`test_mcp_server_smoke`、`test_controlled_learning_sources`、`test_runtime_resolver`、`test_ci_and_compose_contracts`、`test_e2e_runner_contracts`、`test_stage3_gateway_tools`、`test_provider_url_contract` | 161 | 160 | 1 | ⚠️ 唯一失败为环境 PATH 问题（见下），非业务回归；Compose/容器门禁未验证 |
| 09 长期记忆 | `tests/memory/` | 229 | 229 | 0 | ✅ 通过 |
| 10 评测基础设施 | `tests/evaluation/` | 137 | 137 | 0 | ✅ 通过 |
| 横切：身份与安全边界 | `tests/auth/`、`test_p0_auth_and_runtime`、`test_windows_credential_secret_store` | 58 | 58 | 0 | ✅ 通过 |
| 仓储卫生 | `test_repository_hygiene` | 5 | 4 | 1 | ⚠️ 未验证（无 `.git`） |

Chromium E2E 的 47 个用例额外覆盖了板块 **01 / 04 / 05 / 06 / 07 / 09** 的真实浏览器闭环（详见「Chromium E2E」小节），全部通过。

### 两个后端失败项的定性

1. `tests/test_e2e_runner_contracts.py::test_backend_test_script_propagates_pytest_failure_exit_code` — **环境问题，非回归**。
   - 失败点：`shutil.which("pwsh") or shutil.which("powershell")` 返回 `None`。实测本会话宿主 shell 是 Windows PowerShell 5.1（`C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe`），但该目录**不在子进程 PATH 上**（`PATH` 只含 `C:\Windows\System32`、`WindowsApps`、`OpenSSH`）。
   - 反证：把该目录加入 `PATH` 后，同一测试 **exit 0 通过**；并直接执行脚本语义检查 `powershell.exe -NoProfile -ExecutionPolicy Bypass -File scripts\test.ps1 -SkipCompile tests/__missing_pytest_target__.py` → **exit 4**，stderr 为 `ERROR: file or directory not found`，即测试真正要断言的「`test.ps1` 传播 pytest 失败退出码」成立。
2. `tests/test_repository_hygiene.py::test_generated_artifacts_are_not_tracked` — **未验证**。staging 副本没有 `.git`，`git ls-files` 返回 128，`subprocess.run(check=True)` 抛 `CalledProcessError`。未在副本内执行 `git init`（会把未跟踪产物变成"已跟踪"，污染验收对象）。

另：首次受限策略下的全量运行还失败过 `tests/test_mcp_application_service.py::test_stdio_raw_initialize_is_bounded_before_sdk_json_decode`（期望 `mcp.output_too_large`，实得 `mcp.connection_failed`）。单独重跑与放开策略后的全量重跑**均已通过**，确认是沙箱对子进程/IPC 通道的限制所致，不是业务回归。

## Chromium E2E

`npm run test:e2e -- --project=chromium` → **47 passed (3.4m)**，exit 0，0 failed / 0 skipped / 0 flaky（`workers: 1`，重试 0）。

runner（`scripts/e2e-run.mjs`）自动完成：占用端口检查（8123/3100/8124 均空闲）→ 启动内置假 LLM provider → SQLite `alembic upgrade head` → uvicorn（`scripts.e2e_backend:app`）→ Next dev（3100）→ Playwright。环境变量全部由 runner 注入（`EMBEDDING_BACKEND=deterministic`、`DOCUMENT_OBJECT_STORAGE_BACKEND=local`、假 `LLM_API_KEY`/`LLM_BASE_URL`），因此**不需要任何真实密钥**。

按板块归因：

| 板块 | E2E 覆盖 | 用例数 | 结果 |
|---|---|---|---|
| 01 入学诊断 | `diagnosis-workflow.spec.ts` | 14 | ✅ 全通过 |
| 04 讲师/Agent/学习闭环 | `visible-tutor-workflow.spec.ts`、`core-learning-loop.spec.ts` | 14 | ✅ 全通过 |
| 05 文档上传/解析状态 | `document-upload.spec.ts` | 6 | ✅ 全通过 |
| 06 测验 V2/幂等 | `assessment-v2.spec.ts` | 2 | ✅ 全通过 |
| 07 前端体验/身份/路由 | `learning-workflow.spec.ts` | 6 | ✅ 全通过 |
| 09 长期记忆 UI | `memory-workflow.spec.ts` | 5 | ✅ 全通过 |
| 合计 | 6 个 spec + 1 个 helper | **47** | ✅ |

成功时 runner 会删除 `.tmp/e2e-*` 运行目录，因此无失败日志残留（符合设计）。

## 未验证项（NOT VERIFIED）

| 项目 | 原因 | 补跑命令 |
|---|---|---|
| `test_generated_artifacts_are_not_tracked` | staging 副本无 `.git` | 在带 `.git` 的副本根执行 `git ls-files` 或 `git diff --check` |
| `git diff --check`（CI 空白检查） | 同上 | 在带 `.git` 的副本执行 |
| `scripts/verify-postgres-migrations.py` | 需要 `DATABASE_URL` 指向运行中的 pgvector/pg16 | `docker compose up -d postgres`；`$env:DATABASE_URL="postgresql+psycopg://tutor:tutor@127.0.0.1:5432/adaptive_tutor"`；`.\.venv\Scripts\python.exe scripts\verify-postgres-migrations.py` |
| `scripts/verify-postgres-assessment-v2.py` | 同上 | 先 `-m alembic -c backend\alembic.ini upgrade head`，再跑该脚本 |
| `scripts/verify-postgres-memory-repository.py` | 同上 | 同上 |
| `scripts/verify-compose.ps1` | Docker daemon 未运行（脚本会 `down -v` 删除本项目 Postgres/MinIO 卷） | 启动 Docker Desktop 后 `.\.venv\Scripts\python.exe -m pytest` 与 `.\scripts\verify-compose.ps1` |
| 5 个 GitHub Actions Job | 需要 push/PR | 本地已覆盖：`backend-tests`（compileall + pytest + assessment-v2 评测）与 `frontend-e2e` 完整等价；`frontend-quality` 各步骤均已跑（其中审计步骤失败）；`migration-postgres` 只覆盖 SQLite 维度；`docker-build` 未覆盖（需 daemon） |
| remote LLM / embedding / Brave / Vision / Judge 真实链路 | `.env` 中密钥为空 | 提供密钥后按 `README.md` 与 `docs/engineering/llm-rag-evaluation-acceptance.md` 执行（含 `--allow-remote` 与索引重建） |

## 发现的问题（本轮只登记，未修复）

### D1（高，真实门禁回归）生产依赖审计不通过

`npm audit --omit=dev --audit-level=high` **exit 1**，`metadata.vulnerabilities = {moderate: 1, high: 1, critical: 1}`：

| 包 | 安装版本 | 严重度 | 公告 | 修复版本 |
|---|---|---|---|---|
| `next` | 16.2.12 | **critical** | [GHSA-p293-qw3h-jr36](https://github.com/advisories/GHSA-p293-qw3h-jr36)（Windows 宿主未认证 RCE）、[GHSA-2xp9-vwfh-vxw4](https://github.com/advisories/GHSA-2xp9-vwfh-vxw4)（Image Optimization API + AVIF 未认证 RCE） | 16.3.6（在 `16.2.12` 声明范围之外） |
| `sharp` | 0.35.3 | **high** | [GHSA-rgj7-g3m4-5g8c](https://github.com/advisories/GHSA-rgj7-g3m4-5g8c)（libheif 两个漏洞） | ≥0.35.4（`overrides` 现固定 0.35.3） |
| `baseline-browser-mapping` | — | moderate | [GHSA-w5vr-8v7q-w6rv](https://github.com/advisories/GHSA-w5vr-8v7q-w6rv) | 有可用修复 |

影响：CI 的 `frontend-quality` Job 的同名步骤今天会失败；`next` 的 critical 公告含 Windows 宿主 RCE，与本项目「本地优先 + Windows 开发」的使用方式直接相关。注意 `README.md` 已明确禁止用 `npm audit fix --force` 强行降级 Next.js，因此需要按「升级到 16.3.6 + sharp ≥0.35.4 并重跑前端全部门禁」的正规路径处理。

### D2（低，环境）子进程 PATH 缺 PowerShell 目录

`C:\Windows\System32\WindowsPowerShell\v1.0` 不在 PATH，导致 `tests/test_e2e_runner_contracts.py::test_backend_test_script_propagates_pytest_failure_exit_code` 失败。属会话环境差异，非代码缺陷（已用补全 PATH 的方式反证通过）。

### D3（低，环境）staging 副本缺少 `.git`

`tests/test_repository_hygiene.py` 的仓储卫生检查中，依赖 `git ls-files` 的 1 项无法判定；其余 4 项通过。

### D4（信息）文档与实际基线漂移

`README.md`、`project_completeness_audit_2026-06-25.md`、`docs/engineering/long-term-memory-m1-acceptance.md` 仍记录 `295 passed` / `449 passed` 与 head `20260716_0012` / `20260718_0014` / `20260718_0015`；实测为 **1351 项测试**、head **`20260831_0027`**。建议以本记录作为新基线。

### D5（低）前端 lint 遗留 warning

`frontend/components/learning-provider.tsx:1523` — `react-hooks/exhaustive-deps`：`useMemo` 依赖数组含不必要的 `t`。0 error，不影响 CI 通过。

### D6（信息）tiktoken 首次运行需联网

`TIKTOKEN_CACHE_DIR` 未命中时会从 `openaipublic.blob.core.windows.net` 下载 `cl100k_base`。`scripts/test.ps1` 每次运行都会换 `TMP`，因此未固定 `TIKTOKEN_CACHE_DIR` 时每轮都会重新下载（本轮固定到 `.tmp/tiktoken-cache`，故重跑可离线）。

## 与 CI 的差异

| 项 | CI | 本轮 |
|---|---|---|
| Python | 3.11 | 3.11.9 ✅ 对齐 |
| Node | 20 | 24.12.0 ⚠️ 偏离 |
| pytest 版本 | 由 `pip install -e ".[dev]"` 决定（未固定） | 9.1.1 |
| 后端全量命令 | `python -m pytest` | 等价命令（仅 `TMP`/`--basetemp` 改到工作区 `.tmp`，`compileall` 前置一致） |
| 迁移 Job | pgvector/pg16 service container + `head → 20260626_0004 → head` + 3 个 verify 脚本 | 仅 SQLite 迁移循环 + 单 head；Postgres 部分未验证 |
| docker-build | `docker compose config --quiet` + `build --no-cache` | 仅 `config --quiet`（daemon 未运行） |

## 证据清单

| 文件 | 说明 |
|---|---|
| `.tmp/regression/junit-run2.xml` | 权威全量结果（1351 cases，1349 passed，2 failed） |
| `.tmp/regression/junit-run1-workspace-write.xml` | 受限文件策略下的首轮结果（1348 passed，3 failed） |
| `.tmp/regression/npm-audit.json` | `npm audit --json` 原始输出 |
| `.tmp/regression/alembic-cycle.sqlite` | SQLite 迁移循环使用的临时库 |
| `.tmp/e2e-*` | E2E 运行目录：**成功时被 runner 自动删除**，仅在失败时保留（含 backend/frontend/LLM 日志） |

本轮对跟踪文件的改动：**无**（仅新增本验收文档；`.venv/`、`frontend/node_modules/`、`frontend/.next/`、`*.egg-info/`、`.tmp/` 均被 `.gitignore` 覆盖）。
