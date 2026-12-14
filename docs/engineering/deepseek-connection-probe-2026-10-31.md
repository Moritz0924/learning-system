# DeepSeek 连接测试误报失败

## 现场证据

用户模型 chat 的密钥可从加密存储正常解析，密钥保存接口返回 200。
使用实际持久化配置重放旧连接探针，DeepSeek 返回 HTTP 200：

- finish_reason: length
- content 字符数: 0
- reasoning_content 字符数: 2
- completion_tokens: 1，其中 reasoning_tokens: 1
- Gateway 错误码: provider_response_incomplete

旧探针同时使用 max_output_tokens=1 和 DeepSeek thinking=enabled。
单个 token 用于思考，未产生正式回答，Gateway 正确拒绝不完整响应。
模型测试错误码映射又将其折叠为 provider_failed，因此界面丢失了真正原因。
此前独立诊断 HTTP 服务未模拟这项 DeepSeek 行为，未发现该兼容性问题。

## 修改与链路

- config_service.run_model_test：chat 探针使用 32 token。
- LLMGatewayClient：仅非流式 model_test 角色关闭 DeepSeek thinking，不设置 reasoning_effort；普通教学请求继续保持思考配置。不强制聊天模型支持 JSON。
- _model_test_provider_code：保留 provider_response_incomplete。
- config_service 记录失败模型 ID、能力及安全错误码，不记录 API key、请求正文或服务商原始响应。
- 前端明确翻译不完整响应错误。

修改文件为 backend/app/application/config_service.py、backend/app/services/llm_gateway.py、frontend/lib/i18n.mjs，以及两处回归测试。
未修改密钥存储、登录、教学提示词和已有学习数据。

## 验证

- 新测试先复现 200/length/空正文导致探针失败，以及不完整响应错误码被丢失。
- 修复后模型配置 API、RuntimeResolver、Gateway 和新增探针回归合计 75 passed。
- 前端单元测试 28 passed。
- 使用源码与真实 PostgreSQL 中已保存的用户密钥请求真实 DeepSeek：success，code=None。
- 部署未完成：镜像导出时快照提交发生 input/output error；现场 C 盘 Free=0，Docker 随后返回 unable to start。源码使用真实密钥调用 DeepSeek 已成功，但运行容器 HTTP 接口尚未完成更新验证。
- 尝试清理可重新下载的 npm _npx 缓存（约 410 MB）被自动策略拒绝，没有执行该清理；需释放 C 盘空间后恢复 Docker 并重新部署。
- 本次未重新运行全量后端测试；上次存储修复的 1389 项全绿不作为本次修改的全量验证结果。

## Review

回归覆盖了开启思考或不足两 token 会返回截断的服务商行为；保留 Gateway 拒绝空或截断回答的校验。
既有 Flash/Pro 教学思考测试通过，普通调用不受 model_test 分支影响。
失败日志只含受控字段，错误文案不回显远端原始内容。

## 2026-11-17 部署复验

C 盘可用空间恢复到约 39 GB 后，重新启动 Docker Desktop 并执行 Compose 构建与部署，退出码 0。
backend、worker、scheduler、mcp 及数据库等依赖均处于运行状态；前端 /ai-config 返回 HTTP 200，后端 readiness 返回 200 ready。
通过已认证的真实 HTTP POST /api/config/models/{id}/test，使用用户 chat 配置及已保存密钥调用 DeepSeek，返回 HTTP 200、status=success、code=null。
测试创建的登录会话已登出，用户既有模型配置及密钥保持原值。本次没有重复运行上次已经通过的单元测试。
