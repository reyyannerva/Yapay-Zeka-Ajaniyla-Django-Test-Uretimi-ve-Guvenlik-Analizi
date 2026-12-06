"""POSTGRES_DB adlı veritabanını sıfırdan oluşturur (varsa siler). Yalnızca yerel deney koşucusu içindir."""
import os
import re

import psycopg

db = os.environ["POSTGRES_DB"]
if not re.fullmatch(r"tk_[a-z0-9_]{1,60}", db):
    raise SystemExit(f"beklenmeyen veritabanı adı: {db!r}")  # yalnızca deney veritabanları silinebilir
with psycopg.connect(host=os.environ["POSTGRES_HOST"], port=os.environ["POSTGRES_PORT"],
                     user=os.environ["POSTGRES_USER"], password=os.environ["POSTGRES_PASSWORD"],
                     dbname="postgres", autocommit=True) as conn:
    conn.execute(f"DROP DATABASE IF EXISTS {db} WITH (FORCE)")
    conn.execute(f"CREATE DATABASE {db}")
