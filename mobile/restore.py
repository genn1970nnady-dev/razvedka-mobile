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

# Вшиваем данные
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

# Фикс меню (чтобы открывалось)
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
print("УСПЕХ! Стабильный интерфейс восстановлен.")
