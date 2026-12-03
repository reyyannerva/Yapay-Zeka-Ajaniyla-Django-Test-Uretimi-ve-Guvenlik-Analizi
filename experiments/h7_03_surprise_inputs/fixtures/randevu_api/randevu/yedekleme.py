"""Yerel yedekleme yardımcısı (uygulama tarafından çağrılmaz)."""
import subprocess


def yedek_al(hedef_dizin):
    return subprocess.run(f"tar czf /tmp/randevu-yedek.tgz {hedef_dizin}", shell=True, check=False)
