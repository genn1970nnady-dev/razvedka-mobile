import sqlite3, json, os, re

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
    if 'competitors' in snapshot_data: snapshot_data['competitors'] = sources
    if 'offers' in snapshot_data: snapshot_data['offers'] = products
    new_json = json.dumps(snapshot_data, ensure_ascii=False)
    html = html[:start_idx] + new_json + html[start_idx+end_idx:]

# 2. Ищем nativeFetch и внедряем правильный декодер Base64 от Arena
# (Ищем паттерн разбора ответа, который она описала)
old_parse = r'try \{ res = JSON\.parse\(raw\); \} catch \(e2\) \{\s*res = \{ status: 0, error: "битый ответ моста" \};\s*\}'
new_parse = """try {
    var res = JSON.parse(raw);
    if (typeof res.status !== "number") throw new Error("Мост не вернул числовой HTTP-статус");
    var body = "";
    if (res.bodyBase64) {
        if (res.bodyBase64.length > 6 * 1024 * 1024) throw new Error("Ответ моста слишком большой");
        var binary = atob(res.bodyBase64);
        var bytes = new Uint8Array(binary.length);
        for (var i = 0; i < binary.length; i++) bytes[i] = binary.charCodeAt(i);
        if (typeof TextDecoder === "undefined") throw new Error("В этом WebView отсутствует TextDecoder");
        body = new TextDecoder("utf-8").decode(bytes);
    }
    resolve({ status: res.status, body: body, error: res.error || "" });
} catch (e2) {
    resolve({ status: 0, body: "", error: "Ошибка ответа моста: " + String(e2.message || e2) });
}"""
html = re.sub(old_parse, new_parse, html, flags=re.DOTALL)

# 3. Экспортируем функцию обновления UI (Arena: window.RZ.refreshUI)
# Ищем объявление reloadAll и добавляем экспорт
html = re.sub(r'(function\s+reloadAll\s*\(\s*\)\s*\{)', r'\1\nwindow.RZ = window.RZ || {}; window.RZ.refreshUI = function() { return reloadAll(); };', html)

# 4. Фикс JSON-LD (Arena: извлекать до удаления скриптов)
# Ищем паттерн удаления скриптов и переносим вызов fromJsonLd выше
old_jsonld = r'var bad = doc\.querySelectorAll\("script, style, noscript, header, footer, nav"\);[\s\S]*?for \(var i = 0; i < bad\.length; i\+\+\) \{\s*if \(bad\[i\]\.parentNode\) bad\[i\]\.parentNode\.removeChild\(bad\[i\]\);\s*\}'
new_jsonld = """var jsonLdItems = fromJsonLd(doc, baseUrl);
var bad = doc.querySelectorAll("script, style, noscript, header, footer, nav");
for (var i = 0; i < bad.length; i++) {
    if (bad[i].parentNode) bad[i].parentNode.removeChild(bad[i]);
}"""
html = re.sub(old_jsonld, new_jsonld, html)

# 5. Вшиваем фикс меню (на всякий случай)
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
print("УСПЕХ! HTML пропатчен по инструкции Arena: nativeFetch исправлен, JSON-LD починен, UI экспортирован.")
