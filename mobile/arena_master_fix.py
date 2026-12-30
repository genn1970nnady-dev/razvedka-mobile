import sqlite3, json, os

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

# 1. Загружаем и ИСПРАВЛЯЕМ данные
sources = []
for r in conn.execute("SELECT * FROM sources").fetchall():
    d = dict(r)
    d['b2b'] = as_array(d.get('b2b'))
    sources.append(d)

products = []
for r in conn.execute("SELECT * FROM products").fetchall():
    d = dict(r)
    d['b2b'] = as_array(d.get('b2b'))
    products.append(d)

signals = [dict(r) for r in conn.execute("SELECT * FROM signals").fetchall()]

with open(src_html, 'r', encoding='utf-8') as f:
    html = f.read()

# 2. Вшиваем базу в SNAPSHOT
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

# 3. Однократный сброс кэша (как просила Arena)
reset_script = """
<script>
(function () {
  var marker = "rz_seed_reset_2026_11_v1";
  try {
    if (!localStorage.getItem(marker)) {
      localStorage.removeItem("rz_db_v2");
      localStorage.setItem(marker, "done");
    }
  } catch (e) {}
})();
</script>
"""
if 'rz_seed_reset_2026_11_v1' not in html:
    html = html.replace('<head>', f'<head>\n{reset_script}')

# 4. Внедряем applyPriceUpdate (после reloadAll)
apply_update_js = """
window.RZ = window.RZ || {};
window.RZ.applyPriceUpdate = function (update) {
  var S = window.RZ.store;
  var db = S.open();
  if (!update || !Number.isInteger(update.productId) || typeof update.price !== "number" || update.price <= 0) {
    return { ok: false, error: "Некорректные данные" };
  }
  var product = db.products.find(function (p) { return p.id === update.productId; });
  if (!product) return { ok: false, error: "Товар не найден" };
  
  if (update.sourceId != null && product.source_id !== update.sourceId) {
    return { ok: false, error: "Источник не совпадает" };
  }
  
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
    reloadAll(); // Безопасная перерисовка интерфейса
    return { ok: true, changed: changed };
  }
  return { ok: false, error: "Не удалось сохранить" };
};
"""
# Ищем reloadAll и вставляем после него
if 'window.RZ.applyPriceUpdate' not in html:
    # Примитивный поиск конца функции reloadAll (поиск следующей функции)
    import re
    match = re.search(r'(function reloadAll\(\)[\s\S]*?\n\})', html)
    if match:
        html = html.replace(match.group(1), match.group(1) + "\n" + apply_update_js)

with open(out_html, 'w', encoding='utf-8') as f:
    f.write(html)
print("УСПЕХ! HTML исправлен: данные загружены, кэш сброшен, applyPriceUpdate внедрен.")
