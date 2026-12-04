"""Eş zamanlı çalıştırmaya karşı korumalı migration — H8-01 / Issue #58.

Django'nun ``migrate`` komutu aynı veritabanında aynı anda iki kez çalıştırılırsa iki süreç de aynı
migration'ı uygulamaya çalışabilir (ör. ``relation already exists`` ile yarım kalan kurulum). Docker Compose'ta
migration ayrı, tek seferlik bir servistir; yine de servis birden fazla kez başlatılırsa, elle ``docker compose
run`` yapılırsa veya ölçeklenirse yarış oluşabilir. Bu komut:

1. PostgreSQL **oturum düzeyinde advisory lock** alır (``pg_try_advisory_lock``; kilit sahibinin bağlantısı
   koparsa kilidi PostgreSQL kendisi bırakır, kalıcı kilit kalmaz);
2. kilit başka süreçteyse ``--wait-timeout`` saniyeye kadar bekler; süre dolarsa hata koduyla çıkar;
3. kilidi tutarken ``migrate --noinput`` çalıştırır (zaten uygulanmış migration'lar yeniden uygulanmaz:
   tekrarlanan çalıştırma güvenlidir) ve ardından kilidi bırakır.

Kilit anahtarı sabittir; yalnızca bu komutu kullanan süreçler birbirini bekler.
"""
from __future__ import annotations

import time

from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import DEFAULT_DB_ALIAS, connections

#: Proje için sabit advisory lock anahtarı (64 bit işaretli tamsayı aralığında; "TKMIGRAT" ASCII baytları).
MIGRATION_LOCK_KEY = 0x544B_4D49_4752_4154


class Command(BaseCommand):
    help = "PostgreSQL advisory lock altında 'migrate' çalıştırır (eş zamanlı migration'ları sıraya sokar)."

    def add_arguments(self, parser):
        parser.add_argument("--database", default=DEFAULT_DB_ALIAS)
        parser.add_argument("--wait-timeout", type=float, default=300.0,
                            help="Kilit için en fazla bekleme süresi (sn). Varsayılan: 300.")
        parser.add_argument("--poll-interval", type=float, default=1.0, help="Kilit deneme aralığı (sn).")

    def handle(self, *args, **options):
        alias = options["database"]
        conn = connections[alias]
        if conn.vendor != "postgresql":
            raise CommandError(f"migrate_locked yalnızca PostgreSQL'de çalışır (yapılandırılan: {conn.vendor}).")
        timeout = max(0.0, options["wait_timeout"])
        interval = max(0.05, options["poll_interval"])
        verbosity = options["verbosity"]

        deadline = time.monotonic() + timeout
        waited = False
        while not self._try_lock(conn):
            if time.monotonic() >= deadline:
                raise CommandError(
                    f"Migration kilidi {timeout:g} sn içinde alınamadı; başka bir migration sürüyor olabilir.")
            if not waited and verbosity:
                self.stdout.write("Başka bir migration sürüyor; kilit bekleniyor...")
                waited = True
            time.sleep(interval)
        try:
            if verbosity:
                self.stdout.write("Migration kilidi alındı.")
            call_command("migrate", database=alias, interactive=False, verbosity=verbosity,
                         stdout=self.stdout, stderr=self.stderr)
        finally:
            self._unlock(conn)
            if verbosity:
                self.stdout.write("Migration kilidi bırakıldı.")

    @staticmethod
    def _try_lock(conn) -> bool:
        with conn.cursor() as cur:
            cur.execute("SELECT pg_try_advisory_lock(%s)", [MIGRATION_LOCK_KEY])
            return bool(cur.fetchone()[0])

    @staticmethod
    def _unlock(conn) -> None:
        with conn.cursor() as cur:
            cur.execute("SELECT pg_advisory_unlock(%s)", [MIGRATION_LOCK_KEY])
