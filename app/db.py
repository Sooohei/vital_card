import os
from collections.abc import Iterator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from sqlalchemy.pool import NullPool


class Base(DeclarativeBase):
    pass


def _database_url() -> str:
    url = os.environ.get("DATABASE_URL")
    if not url:
        if os.environ.get("VERCEL"):
            # Vercel のファイルシステムは書き込めず SQLite は使えないため、設定漏れとして止める
            raise RuntimeError("DATABASE_URL が未設定です。Vercel の環境変数に設定してください")
        url = "sqlite:///./local.db"
    # Supabase がくれる接続文字列を psycopg (v3) ドライバ用に読み替える
    if url.startswith("postgres://"):
        url = "postgresql://" + url.removeprefix("postgres://")
    if url.startswith("postgresql://"):
        url = "postgresql+psycopg://" + url.removeprefix("postgresql://")
    return url


def _make_engine():
    url = _database_url()
    if url.startswith("sqlite"):
        return create_engine(url, connect_args={"check_same_thread": False})
    # サーバーレスでは関数ごとに接続を張り直すため、プールは Supabase 側の pooler に任せる。
    # transaction モードの pooler はプリペアドステートメントに対応しないので無効化する。
    return create_engine(
        url, poolclass=NullPool, connect_args={"prepare_threshold": None}
    )


engine = _make_engine()
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)


def get_session() -> Iterator[Session]:
    with SessionLocal() as session:
        yield session
