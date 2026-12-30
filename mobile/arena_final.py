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

sources, products, signals = [], [], []
for r in conn.execute("SELECT * FROM sources").fetchall():
    d = dict(r); d['b2b'] = as_array(d.get('b2b')); sources.append(d)
for r in conn.execute("SELECT * FROM products").fetchall():
    d = dict(r); d['b2b'] = as_array(d.get('b2b')); products.append(d)
for r in conn.execute("SELECT * FROM signals").fetchall():
    signals.append(dict(r))

with open(src_html, 'r', encoding='utf-8') as f:
    html = f.read()

# 1. Вшиваем базу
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

# 2. Умный мок API (читает из RZ.store, а не из снимка)
mock_api = """
<script>
(function() {
    const origFetch = window.fetch;
    window.fetch = async function(url, options) {
        let u = url.toString();
        if (u.includes('/api/products')) {
            let store = window.RZ && window.RZ.store ? window.RZ.store.open() : null;
            let prods = store ? store.products : (window.__SNAPSHOT__.products || []);
            
            // Мапим source_id в comp_id, как просила Arena
            let items = prods.map(p => {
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
        
        if (u.includes('/api/sources')) {
            let store = window.RZ && window.RZ.store ? window.RZ.store.open() : null;
            let srcs = store ? store.sources : (window.__SNAPSHOT__.sources || []);
            return new Response(JSON.stringify({ sources: srcs, queries: [], scan: {} }), {status: 200, headers: {'Content-Type': 'application/json'}});
        }
        
        if (u.includes('/api/')) {
            return new Response(JSON.stringify({ items: [], total: 0 }), {status: 200, headers: {'Content-Type': 'application/json'}});
        }
        return origFetch(url, options);
    };
})();
</script>
"""
if 'copy.comp_id = p.source_id' not in html:
    html = html.replace('<head>', f'<head>\n{mock_api}')

# 3. Однократный сброс кэша
reset_script = """
<script>
(function () {
  var marker = "rz_final_reset_v1";
  try {
    if (!localStorage.getItem(marker)) {
      localStorage.removeItem("rz_db_v2");
      localStorage.setItem(marker, "done");
    }
  } catch (e) {}
})();
</script>
"""
if 'rz_final_reset_v1' not in html:
    html = html.replace('<head>', f'<head>\n{reset_script}')

# 4. Функция applyPriceUpdate от Arena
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
        reloadAll(); // Перерисовка без перезагрузки страницы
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
print("УСПЕХ! HTML собран по инструкции Arena (умный мок, applyPriceUpdate).")
