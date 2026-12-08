from anyio import to_thread

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Column,
    DateTime,
    Index,
    Integer,
    String,
    UniqueConstraint,
    create_engine,
    event,
)
from sqlalchemy.orm import declarative_base, sessionmaker

from src.config import settings

Base = declarative_base()


class UserQuotaDB(Base):
    """Daily user quota row. Mirrors migrations 0001 + 0002 (BIGINT counters)."""
    __tablename__ = "user_quotas"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(String(64), nullable=False)
    date = Column(String(10), nullable=False)
    tokens_used = Column(BigInteger, nullable=False, default=0)
    token_limit = Column(BigInteger, nullable=False)

    __table_args__ = (
        UniqueConstraint("user_id", "date", name="uq_user_date"),
        CheckConstraint("tokens_used >= 0", name="ck_user_quotas_tokens_used_nonneg"),
        CheckConstraint("token_limit > 0", name="ck_user_quotas_token_limit_positive"),
    )


class TokenLedgerDB(Base):
    """Append-only token consumption events (AD-4)."""
    __tablename__ = "token_ledger"

    id = Column(String(36), primary_key=True)
    user_id = Column(String(64), nullable=False)
    subject_id = Column(String(64), nullable=False)
    prompt_tokens = Column(BigInteger, nullable=False)
    completion_tokens = Column(BigInteger, nullable=False)
    total_tokens = Column(BigInteger, nullable=False)
    timestamp = Column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        CheckConstraint("prompt_tokens >= 0", name="ck_token_ledger_prompt_nonneg"),
        CheckConstraint("completion_tokens >= 0", name="ck_token_ledger_completion_nonneg"),
        CheckConstraint(
            "total_tokens = prompt_tokens + completion_tokens", name="ck_token_ledger_total_sum"
        ),
        CheckConstraint("total_tokens > 0", name="ck_token_ledger_total_positive"),
        Index("ix_token_ledger_user_ts", "user_id", "timestamp"),
    )


def _connect_args(url: str) -> dict:
    # timeout: SQLite busy wait so concurrent writers queue instead of failing
    return {"check_same_thread": False, "timeout": 30} if url.startswith("sqlite") else {}


def build_engine(url: str):
    is_file_sqlite = url.startswith("sqlite") and ":memory:" not in url and url != "sqlite://"
    kwargs = {"pool_size": 25, "max_overflow": 50} if is_file_sqlite else {}
    eng = create_engine(url, connect_args=_connect_args(url), **kwargs)
    if is_file_sqlite:
        @event.listens_for(eng, "connect")
        def _set_sqlite_pragmas(dbapi_conn, _connection_record):
            cursor = dbapi_conn.cursor()
            cursor.execute("PRAGMA journal_mode=WAL")
            cursor.execute("PRAGMA synchronous=NORMAL")
            cursor.close()
    return eng


engine = build_engine(settings.DATABASE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


async def get_db():
    """Construct a request-scoped session without blocking the event loop.

    Session construction is lazy; all database operations run in synchronous route
    handlers. Closing can roll back a transaction, so it must run in a worker.
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        await to_thread.run_sync(db.close)
