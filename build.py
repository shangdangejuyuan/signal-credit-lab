"""Rebuild the standalone, offline GitHub Pages demo. No network is used."""
import json
from pathlib import Path

from radio.simulate import run as simulate
from credit.backtest import run as backtest

ROOT = Path(__file__).resolve().parent


def load(name):
    return (ROOT / "web" / name).read_text(encoding="utf-8")


def main():
    data = {"radio": simulate(), "credit": backtest()}
    payload = json.dumps(data, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
    page = (load("page.html")
            .replace("/*__CSS__*/", load("style.css"))
            .replace("/*__JS__*/", load("app.js"))
            .replace("__DATA__", payload.replace("<", "\\u003c")))
    output = ROOT / "docs" / "index.html"
    output.parent.mkdir(exist_ok=True)
    output.write_text(page, encoding="utf-8", newline="\n")
    print(f"Wrote {output.relative_to(ROOT)} ({output.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
