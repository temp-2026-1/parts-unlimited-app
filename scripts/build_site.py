"""Сборка статического сайта и архива приложения для CD."""
import shutil
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"
SITE = DIST / "site"


def main():
    if DIST.exists():
        shutil.rmtree(DIST)
    SITE.mkdir(parents=True)
    html = """<!doctype html>
<html lang="ru">
<head><meta charset="utf-8"><title>Parts Unlimited</title></head>
<body>
<h1>Parts Unlimited</h1>
<p>Сайт развёрнут конвейером CI/CD (GitHub Actions).</p>
<p>Пример расчёта заказа: 100 + 200 со скидкой 10% = 270.0</p>
</body>
</html>
"""
    (SITE / "index.html").write_text(html, encoding="utf-8")
    with zipfile.ZipFile(DIST / "app.zip", "w", zipfile.ZIP_DEFLATED) as zf:
        for p in sorted((ROOT / "src").rglob("*.py")):
            zf.write(p, p.relative_to(ROOT))
    print("Built:", DIST / "app.zip", SITE / "index.html")


if __name__ == "__main__":
    main()
