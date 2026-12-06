"""Stokomak: same proverkanaceni.mk platform as Zito (no Cloudflare challenge)."""
import sys

import zito

if __name__ == "__main__":
    zito.main(*[int(v) for v in sys.argv[1:]], chain="stokomak", base="https://stokomak.proverkanaceni.mk/")
