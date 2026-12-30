import sqlite3, json, os, re

db_path = os.path.expanduser('~/razvedka-src/data/razvedka.db')
src_html = os.path.expanduser('~/razvedka-src/mobile/preview-offline.html')
out_html = os.path.expanduser('~/razvedka-mobile/mobile/assets/index.html')

conn = sqlite3.connect(db_path)
conn.row_factory = sqlite3.Row

def as_array(val):
    if not val: return []
    if isinstance(val, list): return val
    try: return json.loads(val)
    except: return []

sources, products, signals = [], [], []
for r in conn.execute("SELECT * FROM sources").fetchall():
    d = dict(r); d['b2b'] = as_array(d.get('b2b')); sources.append(d)
for r in conn.execute("SELECT * FROM products").fetchall():
    d = dict(r); d['b2b'] = as_array(d.get('b2b')); products.append(d)
for r in conn.execute("SELECT * FROM signals").fetchall():
    signals.append(dict(r))

with open(src_html, 'r', encoding='utf-8') as f:
    html = f.read()

# 1. Вшиваем базу в SNAPSHOT
start_marker = "window.__SNAPSHOT__ = "
start_idx = html.find(start_marker)
if start_idx != -1:
    start_idx += len(start_marker)
    decoder = json.JSONDecoder()
    snapshot_data, end_idx = decoder.raw_decode(html[start_idx:])
    snapshot_data['sources'] = sources
    snapshot_data['products'] = products
    snapshot_data['signals'] = signals
    new_json = json.dumps(snapshot_data, ensure_ascii=False)
    html = html[:start_idx] + new_json + html[start_idx+end_idx:]

# 2. Внедряем функцию обновления ТОЛЬКО таблицы (по совету Arena)
# Ищем функцию renderProducts и вставляем наш метод сразу после неё
inject_js = """
window.RZ = window.RZ || {};
window.RZ.refreshProductsLocal = function () {
  if (!window.RZ.api || typeof window.RZ.api.productsPayload !== "function") {
    throw new Error("Локальный API товаров не загружен");
  }
  var payload = window.RZ.api.productsPayload({ sort: "name", limit: 400 });
  state.items = payload.items;
  renderProducts();
  return { ok: true, total: payload.total };
};

window.RZ.applyPriceUpdate = function(update) {
  var S = window.RZ.store;
  if (!S) return "ОШИБКА: RZ.store не найден";
  var db = S.open();
  var product = db.products.find(function (p) { return p.id === update.productId; });
  if (!product) return "ОШИБКА: Товар с ID " + update.productId + " не найден";

  var now = S.nowIso();
  var changed = product.price !== update.price;
  product.last_seen = now;
  if (changed) {
    product.price_prev = product.price > 0 ? product.price : null;
    product.price = update.price;
    product.updated_at = now;
    db.history.push({ product_id: product.id, price: update.price, at: now });
  }
  
  if (S.save()) {
    if (window.RZ.refreshProductsLocal) {
        window.RZ.refreshProductsLocal();
    }
    return "УСПЕХ! Цена обновлена.";
  }
  return "ОШИБКА: Не удалось сохранить базу";
};
"""

# Ищем конец функции renderProducts (сложный паттерн, используем безопасную вставку перед закрывающим скриптом UI)
# В оригинальном файле UI-скрипт заканчивается на определенной строке.
# Вставим наш код прямо перед последним </script>
if 'window.RZ.refreshProductsLocal' not in html:
    # Найдем последний блок <script> и вставим в него
    parts = html.split('</script>')
    if len(parts) > 2:
        # Вставляем в предпоследний блок (основной UI скрипт)
        parts[-2] = parts[-2] + "\n" + inject_js
        html = '</script>'.join(parts)

# 3. Фикс меню
menu_fix = """
<script>
window.addEventListener('load', function() {
    setTimeout(function() {
        var burger = document.querySelector('.hamburger') || document.querySelector('#burger');
        var side = document.querySelector('.side') || document.querySelector('#side');
        if (burger && side) {
            burger.onclick = function(e) { e.preventDefault(); e.stopPropagation(); side.classList.toggle('open'); };
        }
    }, 500);
});
</script>
"""
if 'side.classList.toggle' not in html:
    html = html.replace('</body>', f'{menu_fix}\n</body>')

with open(out_html, 'w', encoding='utf-8') as f:
    f.write(html)
print("УСПЕХ! HTML собран по умной схеме Arena.")
