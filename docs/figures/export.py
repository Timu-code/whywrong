"""구조 그림 원본(docs/figures/src/*.html)을 PNG(docs/figures/*.png)로 내보낸다.

    python docs/figures/export.py              # 전부
    python docs/figures/export.py pipeline     # 하나만

그림은 손으로 그린 SVG라 원자료에서 다시 계산할 것이 없다. 그래서 tools/reproduce.py에는 넣지 않았고,
원본 HTML을 고쳤을 때만 이 스크립트를 돌린다. Windows에 기본으로 깔린 Edge를 화면 없이 실행해 찍는다(2배 해상도).
"""
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
EDGE = Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe")
SCALE = 2
PAGE = ('<!DOCTYPE html><html><head><meta charset="utf-8"><style>html,body{{margin:0;overflow:hidden;'
        'background:#fbfcfe}}</style></head><body>{svg}</body></html>')


def export(html: Path) -> Path:
    svg = re.search(r"<svg\b.*?</svg>", html.read_text(encoding="utf-8"), re.S).group(0)
    w, h = map(int, re.search(r'viewBox="0 0 (\d+) (\d+)"', svg).groups())
    svg = svg.replace("<svg ", f'<svg width="{w}" height="{h}" ', 1)
    out = HERE / f"{html.stem}.png"
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        page, shot = Path(tmp) / "figure.html", Path(tmp) / "figure.png"
        page.write_text(PAGE.format(svg=svg), encoding="utf-8")
        # 출력을 파이프로 받으면 Edge 자식 프로세스가 파이프를 붙잡아 멈춘다. 그래서 버린다.
        subprocess.run([str(EDGE), "--headless=new", "--disable-gpu", "--no-sandbox", "--hide-scrollbars",
                        f"--user-data-dir={Path(tmp) / 'profile'}", f"--force-device-scale-factor={SCALE}",
                        f"--window-size={w},{h}", f"--screenshot={shot}", page.as_uri()],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=60)
        for _ in range(60):                    # Edge는 바로 끝나고 뒤에서 찍는다: 파일이 생길 때까지 기다린다
            if shot.exists() and shot.stat().st_size:
                break
            time.sleep(0.5)
        time.sleep(1)                          # 다 써질 시간
        if not shot.exists():
            sys.exit(f"Edge가 {html.name}을 찍지 못했다")
        out.write_bytes(shot.read_bytes())
    print("saved", out.relative_to(HERE.parent.parent))
    return out


if __name__ == "__main__":
    names = sys.argv[1:] or [p.stem for p in sorted((HERE / "src").glob("*.html"))]
    for name in names:
        export(HERE / "src" / f"{name}.html")
