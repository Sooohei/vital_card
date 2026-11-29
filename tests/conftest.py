import os
import tempfile

# app を import する前に、テスト専用の SQLite を使うよう切り替える
_db_dir = tempfile.mkdtemp()
os.environ["DATABASE_URL"] = f"sqlite:///{_db_dir}/test.db"
os.environ.pop("BASIC_AUTH_USER", None)
os.environ.pop("BASIC_AUTH_PASSWORD", None)
os.environ.pop("VERCEL", None)
