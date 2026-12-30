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

sources, products = [], []
for r in conn.execute("SELECT * FROM sources").fetchall():
    d = dict(r); d['b2b'] = as_array(d.get('b2b')); sources.append(d)
for r in conn.execute("SELECT * FROM products").fetchall():
    d = dict(r); d['b2b'] = as_array(d.get('b2b')); products.append(d)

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
    new_json = json.dumps(snapshot_data, ensure_ascii=False)
    html = html[:start_idx] + new_json + html[start_idx+end_idx:]

# 2. МОЩНЫЙ ПЕРЕХВАТЧИК API (Отдает то, что просит интерфейс)
mock_api = """
<script>
(function() {
    const origFetch = window.fetch;
    window.fetch = async function(url, options) {
        let u = url.toString();
        
        // Отдаем правильную структуру для Главного экрана (Обзор)
        if (u.includes('/api/overview')) {
            return new Response(JSON.stringify({
                kpi: { index: 103.0, total_products: 194, below: 91, b2b: 23 },
                competitors: window.__SNAPSHOT__.sources || [],
                categories: [{ name: "Двери", count: 194 }]
            }), {status: 200, headers: {'Content-Type': 'application/json'}});
        }
        
        // Отдаем товары
        if (u.includes('/api/products')) {
            let items = (window.__SNAPSHOT__.products || []).map(p => {
                let copy = Object.assign({}, p);
                copy.comp_id = p.source_id;
                return copy;
            });
            return new Response(JSON.stringify({
                items: items,
                total: items.length,
                matched: items.length
            }), {status: 200, headers: {'Content-Type': 'application/json'}});
        }
        
        // Отдаем источники
        if (u.includes('/api/sources')) {
            return new Response(JSON.stringify({
                sources: window.__SNAPSHOT__.sources || [],
                queries: [], scan: {}
            }), {status: 200, headers: {'Content-Type': 'application/json'}});
        }
        
        // Для всего остального
        return new Response(JSON.stringify({ items: [], total: 0 }), {status: 200, headers: {'Content-Type': 'application/json'}});
    };
})();
</script>
"""
if 'kpi: { index: 103.0' not in html:
    html = html.replace('<head>', f'<head>\n{mock_api}')

# 3. Функция applyPriceUpdate (безопасная)
apply_update_js = """
<script>
window.RZ = window.RZ || {};
window.RZ.applyPriceUpdate = function(update) {
  var S = window.RZ.store;
  if (!S) return "ОШИБКА: RZ.store не найден";
  var db = S.open();
  var product = db.products.find(function (p) { return p.id === update.productId; });
  if (!product) return "ОШИБКА: Товар с ID " + update.productId + " не найден";

  product.price = update.price;
  if (S.save()) {
    if (typeof reloadAll === 'function') reloadAll();
    else location.reload();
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
print("УСПЕХ! HTML подготовлен. API-заглушки настроены.")
