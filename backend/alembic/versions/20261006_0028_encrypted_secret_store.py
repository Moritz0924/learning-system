"""create encrypted secret store

Revision ID: 20261006_0028
Revises: 20260831_0027
"""

import sqlalchemy as sa
from alembic import op


revision = "20261006_0028"
down_revision = "20260831_0027"
branch_labels = None
depends_on = None


def upgrade() -> None:    ##创建
    op.create_table(
        "encrypted_secrets",
        sa.Column("secret_ref", sa.String(255), primary_key=True, nullable=False),#密钥引用（主键）
        sa.Column("ciphertext", sa.LargeBinary(), nullable=False),#加密的密文
        sa.Column("nonce", sa.LargeBinary(), nullable=False),#随机数
        sa.Column("key_version", sa.Integer(), nullable=False, server_default="1"),#主密钥版本号
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),#创建时间
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),#更新时间
    )


def downgrade() -> None:  ##删除
    connection = op.get_bind()#连接数据库
    if connection.dialect.name == "postgresql":
        connection.execute(sa.text("LOCK TABLE encrypted_secrets IN ACCESS EXCLUSIVE MODE"))#强锁
    if connection.execute(sa.text("SELECT 1 FROM encrypted_secrets LIMIT 1")).first() is not None:#检查表中是否有数据
        raise RuntimeError("Cannot downgrade: encrypted_secrets contains data")#有数据则拒绝回退
    op.drop_table("encrypted_secrets")#删除
