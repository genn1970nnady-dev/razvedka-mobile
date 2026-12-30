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

# 2. Исправляем логику заполнения базы (как просила Arena)
html = html.replace('snap.sources.sources', 'snap.sources')
html = html.replace('p.comp_id', 'p.source_id')
html = html.replace('snap.signals.items', 'snap.signals')

# Добавляем хелпер asArray внутрь seedFromSnapshot, если его нет
if 'function asArray(' not in html:
    helper = """
function asArray(val) {
    if (!val) return [];
    if (Array.isArray(val)) return val;
    try { var p = JSON.parse(val); return Array.isArray(p) ? p : []; } catch(e) { return []; }
}
"""
    html = html.replace('function seedFromSnapshot(', helper + '\nfunction seedFromSnapshot(')

# Принудительно применяем asArray к b2b при создании товаров и источников
html = html.replace('b2b: p.b2b', 'b2b: asArray(p.b2b)')
html = html.replace('b2b: s.b2b', 'b2b: asArray(s.b2b)')

# 3. Внедряем функцию applyPriceUpdate от Arena
apply_update_js = """
<script>
window.RZ = window.RZ || {};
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
    if (typeof reloadAll === 'function') {
        reloadAll(); // Встроенная перерисовка
    } else {
        location.reload(); // Запасной вариант
    }
    return "УСПЕХ! Цена обновлена.";
  }
  return "ОШИБКА: Не удалось сохранить базу";
};
</script>
"""
if 'window.RZ.applyPriceUpdate' not in html:
    html = html.replace('</body>', f'{apply_update_js}\n</body>')

with open(out_html, 'w', encoding='utf-8') as f:
    f.write(html)
print("УСПЕХ! HTML обновлен. Моки удалены, база исправлена.")
