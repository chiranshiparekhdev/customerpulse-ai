import os

# Forced (not setdefault) so tests never reach a real database or Redis, even when
# run inside Docker where real URLs are present. Must run before settings are read.
os.environ["DATABASE_URL"] = "postgresql+psycopg://test:test@localhost:1/test"
os.environ["REDIS_URL"] = "redis://localhost:1/0"
