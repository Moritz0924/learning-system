"""Frozen v1 vocabulary from the five learning_qa_v1 Markdown sources.

Chinese phrases come from document/section titles. ASCII entries are technical
names appearing in the text. Changes to this vocabulary require a new version.
"""

TEACHING_TERMS = (
    # database_transactions.md
    "数据库事务", "事务", "隔离级别", "乐观锁", "悲观锁", "事务管理", "分布式事务",
    "transaction", "acid", "atomicity", "consistency", "isolation", "durability",
    "read uncommitted", "read committed", "repeatable read", "serializable",
    "sql", "sqlalchemy", "with_for_update", "session", "commit", "rollback",
    "savepoint", "begin_nested", "autoflush", "2pc",
    # fastapi_basics.md
    "路由", "端点", "依赖注入", "异步支持", "模型验证",
    "fastapi", "python", "restful", "api", "starlette", "pydantic", "openapi",
    "app.get", "app.post", "http", "depends", "async", "await", "i/o", "cpu",
    "run_in_executor", "validationerror",
    # langgraph_state.md
    "状态管理", "状态对象", "线程恢复", "条件路由", "不可序列化对象",
    "langgraph", "agent", "typeddict", "checkpointer", "postgresql", "thread_id",
    "checkpoint", "http client", "state", "context",
    # rag_basics.md
    "检索阶段", "向量检索", "关键词搜索", "证据引用", "幻觉控制", "切分策略",
    "rag", "retrieval-augmented generation", "retriever", "hallucination", "chunk",
    # statistics_basics.md
    "统计学", "描述性统计", "概率分布", "假设检验", "置信区间", "相关", "因果",
    "mean", "median", "mode", "variance", "standard deviation", "h0", "h1",
)
