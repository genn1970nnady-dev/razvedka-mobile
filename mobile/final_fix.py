import sqlite3, json, os

db_path = os.path.expanduser('~/razvedka-src/data/razvedka.db')
src_html = os.path.expanduser('~/razvedka-src/mobile/preview-offline.html')
out_html = os.path.expanduser('~/razvedka-mobile/mobile/assets/index.html')

conn = sqlite3.connect(db_path)
conn.row_factory = sqlite3.Row
sources = [dict(r) for r in conn.execute("SELECT * FROM sources").fetchall()]
products = [dict(r) for r in conn.execute("SELECT * FROM products").fetchall()]
signals = [dict(r) for r in conn.execute("SELECT * FROM signals").fetchall()]

with open(src_html, 'r', encoding='utf-8') as f:
    html = f.read()

# 1. Вшиваем данные в SNAPSHOT
start_marker = "window.__SNAPSHOT__ = "
start_idx = html.find(start_marker)
if start_idx != -1:
    start_idx += len(start_marker)
    decoder = json.JSONDecoder()
    snapshot_data, end_idx = decoder.raw_decode(html[start_idx:])
    snapshot_data['sources'] = sources
    snapshot_data['products'] = products
    snapshot_data['signals'] = signals
    if 'competitors' in snapshot_data: snapshot_data['competitors'] = sources
    if 'offers' in snapshot_data: snapshot_data['offers'] = products
    new_json = json.dumps(snapshot_data, ensure_ascii=False)
    html = html[:start_idx] + new_json + html[start_idx+end_idx:]

# 2. Блокируем ТОЛЬКО внешние запросы (к сайтам конкурентов)
mock_script = """
<script>
(function() {
    const origFetch = window.fetch;
    window.fetch = async function(url, options) {
        let u = url.toString();
        // Если интерфейс пытается скачать сайт конкурента (внешний http)
        if (u.startsWith('http') && !u.includes('127.0.0.1') && !u.includes('localhost') && !u.includes('/api/')) {
            // Возвращаем пустую страницу, чтобы не было ошибки CORS
            return new Response("<html><body></body></html>", { status: 200, headers: {'Content-Type': 'text/html'} });
        }
        // Все остальные запросы пропускаем как есть
        return origFetch(url, options);
    };
})();
</script>
"""
if '// Если интерфейс пытается скачать сайт конкурента' not in html:
    html = html.replace('</head>', f'{mock_script}\n</head>')

with open(out_html, 'w', encoding='utf-8') as f:
    f.write(html)
print("УСПЕХ! База данных вшита. Ошибки CORS заблокированы.")
