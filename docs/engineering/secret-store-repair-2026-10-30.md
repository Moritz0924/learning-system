# Docker 密钥保存与模型测试修复记录

## 原因与目标

附件《登录鉴权架构重构.md》描述的 SecretStore 故障与实际问题一致。
旧配置路由固定使用 Windows 凭据管理器，Linux 容器返回不可用；模型信息 PUT 成功，
密钥 PUT 返回 503。测试接口随后返回 `runtime.credential_missing`，尚未调用模型服务商。
目标是让 Docker 下保存的用户密钥可持久化、可跨进程读取，并明确展示失败阶段。

## 修改文件与调用关系

- `backend/app/infrastructure/secrets.py`：复用 SecretCipher 与 EncryptedSecret，增加短会话数据库 CRUD 和配置 factory。
- `backend/app/routers/config.py`：保留 get_secret_store 注入入口，改为调用 factory；Worker 既有入口自动共用。
- `backend/app/main.py`：启动时校验 backend、主密钥和版本配置。
- `.env.example`、`docker-compose.yml`、`README.md`：配置及首次部署说明。
- `frontend/features/ai-config/ai-config-console.tsx`、`frontend/lib/i18n.mjs`：部分保存失败、列表刷新失败及缺少已保存密钥的提示。
- `tests/test_postgres_encrypted_secret_store.py`、`frontend/tests/ai-config-copy.test.mjs`：加密持久化、factory、用户隔离和错误提示回归。

## 数据流与 Contract

保存：页面 → 模型 PUT → 密钥 PUT → get_secret_store → build_secret_store →
PostgresEncryptedSecretStore.put → SecretCipher.encrypt → encrypted_secrets → UserSecretReference。

测试：页面 → 模型 test POST → RuntimeResolver → 用户作用域引用查询 → store.get →
SecretCipher.decrypt → LLMGatewayClient → provider HTTP。

put(secret_ref, value) 无返回值，提交加密载荷；get(secret_ref) 返回原始字符串；
delete(secret_ref) 删除载荷，不存在时可重复调用。每次操作创建和关闭独立 session，失败不会提交半次写入。
密文与引用仍沿用原有独立事务和补偿清理，本次不扩大到事务边界重构。

主密钥来自稳定的 SECRET_STORE_MASTER_KEY，必须是 Base64 编码的 32 字节值。
nonce 随机生成 12 字节，AAD 绑定 secret_ref；数据库只保存密文、nonce 和版本。
API 只返回状态和固定掩码，Worker 使用相同配置和数据库读取。

## Failure Modes 与影响范围

- 非法 backend、缺失/非法主密钥、非正数版本：factory 抛出不含配置值的错误，API 启动失败。
- 数据库不可用、密文被篡改、错误主密钥、AAD 不匹配、版本不符、记录缺失：统一 SecretStoreUnavailable，不返回内部异常。
- 引用或可读取密钥缺失：测试返回 runtime.credential_missing，前端明确提示先保存密钥。
- 模型信息成功而密钥写入失败：保留输入，提示部分保存；新建模型重试不会重复创建。
- 列表刷新失败：提示配置已保存并要求刷新页面，不误报密钥失败。
- API/Worker 共用的模型和 MCP 密钥接入均受此修复影响；登录、学习数据和 Tutor/RAG 行为未调整。

## 验证证据

- 修复前新持久化测试因缺少 PostgresEncryptedSecretStore 失败；前端缺密钥文案测试也先失败。
- SQLite 上存储、现有模型配置 API、Windows 兼容性及 RuntimeResolver 专项：67 passed。
- 真实 PostgreSQL 独立 schema：17 passed，涵盖真实密文 CRUD、错误密钥、篡改、AAD、版本、API 保存/测试与跨用户 404。
- 前端单元测试：27 passed；TypeScript 无错误；ESLint 无错误，保留原 learning-provider.tsx 的一项 Hook 警告。
- 真实浏览器 → 当前 Docker API → PostgreSQL → 独立 HTTP 诊断服务：保存显示固定密钥掩码，测试显示连接成功；数据库检查密文不包含诊断明文。
- 重启 backend 与 worker 后，两者均能读取之前保存的同一密钥。
- 重启后再次从浏览器运行诊断连接成功，截图保存在 output/playwright/secret-store-smoke.png。
- 浏览器拦截诊断密钥请求并返回 503，验证部分保存失败提示；随后解除拦截恢复真实请求。
- 诊断使用独立临时模型与非真实 provider key，不覆盖用户原有 DeepSeek 模型。
- 诊断模型已通过页面删除，数据库查询确认不存在，原 chat 的 URL 与模型名保持原值；诊断 HTTP 服务已停止。
- 全量后端回归：1389 passed，2 warnings，耗时 874.16 秒；完整输出在 .tmp/secret-store-full-tests.log。警告为 Starlette httpx 弃用提示和既有 MCP 模块入口 runpy 提示。

## 用户需要掌握的三个点

1. 主密钥必须独立保存并跨重启保持稳定；丢失后不能恢复旧密文，本次未实现轮换。
2. 页面输入的密钥须先保存，测试连接读取的是持久化配置。
3. 诊断服务通过证明应用保存/读取/调用链路恢复；真实 DeepSeek 密钥的认证、余额和模型权限仍需要重新保存后测试。

现有主密钥只在首次环境配置时生成并写入被忽略的根 .env；应用启动不会随机生成或替换主密钥。

## Review

已按相反假设复核：替换 secret_ref 后无法解密、错误主密钥和版本无法读取、其他用户不能写入或测试模型、
新 Store 和重启后仍能读取、API 不返回明文、密钥写入失败不会宣称完整保存。
保留原 Windows 实现和 get_secret_store 注入 seam，无新增迁移，无修改已有学习数据。
