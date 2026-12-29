"""Сборка статического сайта и архива приложения для CD."""
import shutil
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"
SITE = DIST / "site"

HTML = """<!doctype html>
<html lang="ru">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Parts Unlimited</title>
<style>
  body { font-family: system-ui, sans-serif; max-width: 760px; margin: 2rem auto; padding: 0 1rem; }
  label { display: block; margin-top: .8rem; }
  input { padding: .4rem; width: 100%; box-sizing: border-box; }
  button { margin-top: 1rem; padding: .5rem 1rem; cursor: pointer; }
  #result { margin-top: 1rem; font-weight: 600; }
  table { border-collapse: collapse; width: 100%; margin-top: 1.5rem; }
  td, th { border: 1px solid #ccc; padding: .3rem .5rem; text-align: left; }
  .muted { color: #666; font-size: .9rem; }
</style>
</head>
<body>
<h1>Parts Unlimited</h1>
<p>Сайт развёрнут конвейером CI/CD (GitHub Actions → GitHub Pages).
Это клиентская версия калькулятора; полноценная версия с сервером и SQLite —
<a href="http://217.144.184.107:18080/">http://217.144.184.107:18080/</a>.</p>
<form id="order-form">
  <label>Цены через запятую: <input id="prices" value="100, 200"></label>
  <label>Скидка, %: <input id="discount" type="number" min="0" max="100" value="10"></label>
  <button type="submit">Рассчитать</button>
</form>
<div id="result"></div>
<h2>История расчётов</h2>
<table>
  <thead><tr><th>#</th><th>Цены</th><th>Скидка, %</th><th>Итого</th></tr></thead>
  <tbody id="orders"></tbody>
</table>
<p class="muted">История хранится в localStorage браузера.</p>
<script>
const KEY = 'parts-unlimited-orders';
const money = n => Number(n).toFixed(2);
function orders() { try { return JSON.parse(localStorage.getItem(KEY) || '[]'); } catch (e) { return []; } }
function render() {
  document.getElementById('orders').innerHTML = orders().map(o =>
    `<tr><td>${o.id}</td><td>${o.prices.join(', ')}</td><td>${o.discount}</td><td>${money(o.total)}</td></tr>`).join('');
}
document.getElementById('order-form').addEventListener('submit', (ev) => {
  ev.preventDefault();
  const prices = document.getElementById('prices').value.split(',').map(s => parseFloat(s.trim())).filter(n => !isNaN(n));
  const discount = parseFloat(document.getElementById('discount').value || '0');
  if (!prices.length || discount < 0 || discount > 100) {
    document.getElementById('result').textContent = 'Ошибка: проверьте цены и скидку (0..100)';
    return;
  }
  const total = Math.round(prices.reduce((a, b) => a + b, 0) * (1 - discount / 100) * 100) / 100;
  const list = orders();
  list.unshift({ id: list.length + 1, prices, discount, total });
  localStorage.setItem(KEY, JSON.stringify(list.slice(0, 20)));
  document.getElementById('result').textContent = `Итого: ${money(total)}`;
  render();
});
render();
</script>
</body>
</html>
"""


def main():
    if DIST.exists():
        shutil.rmtree(DIST)
    SITE.mkdir(parents=True)
    (SITE / "index.html").write_text(HTML, encoding="utf-8")
    with zipfile.ZipFile(DIST / "app.zip", "w", zipfile.ZIP_DEFLATED) as zf:
        for p in sorted((ROOT / "src").rglob("*.py")):
            zf.write(p, p.relative_to(ROOT))
        for p in sorted((ROOT / "app").rglob("*.py")):
            zf.write(p, p.relative_to(ROOT))
    print("Built:", DIST / "app.zip", SITE / "index.html")


if __name__ == "__main__":
    main()
