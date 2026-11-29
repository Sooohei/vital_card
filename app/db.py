import os
from collections.abc import Iterator
from functools import cache

from sqlalchemy import Engine, create_engine, inspect, text
from sqlalchemy.orm import DeclarativeBase, Session
from sqlalchemy.pool import NullPool


class Base(DeclarativeBase):
    pass


class DatabaseConfigError(RuntimeError):
    pass


def _database_url() -> str:
    url = os.environ.get("DATABASE_URL")
    if not url:
        if os.environ.get("VERCEL"):
            # Vercel のファイルシステムは書き込めず SQLite は使えないため、設定漏れとして止める
            raise DatabaseConfigError(
                "DATABASE_URL が未設定です。Vercel の環境変数に設定して Redeploy してください"
            )
        url = "sqlite:///./local.db"
    # Supabase がくれる接続文字列を psycopg (v3) ドライバ用に読み替える
    if url.startswith("postgres://"):
        url = "postgresql://" + url.removeprefix("postgres://")
    if url.startswith("postgresql://"):
        url = "postgresql+psycopg://" + url.removeprefix("postgresql://")
    return url


@cache
def get_engine() -> Engine:
    """初めて DB が必要になったときに接続し、テーブルが無ければ作る。

    import 時に接続すると、DB の設定ミスでアプリ全体が起動できなくなるため遅らせている。
    """
    url = _database_url()
    if url.startswith("sqlite"):
        engine = create_engine(url, connect_args={"check_same_thread": False})
    else:
        # サーバーレスでは関数ごとに接続を張り直すため、プールは Supabase 側の pooler に任せる。
        # transaction モードの pooler はプリペアドステートメントに対応しないので無効化する。
        engine = create_engine(
            url, poolclass=NullPool, connect_args={"prepare_threshold": None}
        )
    # ハッカソン規模なのでマイグレーションツールは使わず、無ければ作る
    Base.metadata.create_all(engine)
    _add_missing_columns(engine)
    return engine


def _add_missing_columns(engine: Engine) -> None:
    """モデルに列を足したとき、既存テーブルにもその列を追加する。

    create_all は既存テーブルを変更しないため、最小限のマイグレーションとして列の追加だけ行う。
    列の削除や型変更には対応しない。
    """
    inspector = inspect(engine)
    with engine.begin() as conn:
        for table in Base.metadata.sorted_tables:
            if not inspector.has_table(table.name):
                continue  # 新しいテーブルは create_all に任せる
            existing = {c["name"] for c in inspector.get_columns(table.name)}
            for column in table.columns:
                if column.name in existing:
                    continue
                ddl = (
                    f"ALTER TABLE {table.name} ADD COLUMN {column.name} "
                    f"{column.type.compile(engine.dialect)}"
                )
                if column.server_default is not None:
                    ddl += f" DEFAULT {column.server_default.arg.text}"
                conn.execute(text(ddl))


def open_session() -> Session:
    return Session(get_engine(), expire_on_commit=False)


def get_session() -> Iterator[Session]:
    with open_session() as session:
        yield session
