"""Resolve the SSH target only when an emulator or archive job needs it."""
import json
import os
from pathlib import Path
import re


CONFIG = Path(__file__).resolve().parents[1] / 'settings' / 'review.local.json'


def ssh_host(override=None):
    host = override or os.environ.get('ENGRENAGENS_SSH')
    if not host and CONFIG.is_file():
        host = json.loads(CONFIG.read_text(encoding='utf-8-sig')).get('ssh')
    if not host:
        raise SystemExit('Set ENGRENAGENS_SSH or the ssh field in settings/review.local.json.')
    if not re.fullmatch(r'(?:[\w.][\w.-]*@)?[\w][\w.-]*', host):
        raise SystemExit('Use an SSH alias or user@host for the review server.')
    return host


if __name__ == '__main__':
    print(ssh_host())
