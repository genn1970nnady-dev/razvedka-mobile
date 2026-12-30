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

# 2. ИСПРАВЛЕНИЕ ОШИБОК ИЗ ARENA (Фиксим парсинг снимка)
html = html.replace('snap.sources.sources', 'snap.sources')
html = html.replace('snap.signals.items', 'snap.signals')
html = html.replace('p.comp_id', 'p.source_id')

# 3. ВНЕДРЯЕМ МОСТ RZBridge (Перехватчик fetch)
bridge_script = """
<script>
(function() {
    const origFetch = window.fetch;
    window.fetch = async function(url, options) {
        let u = url.toString();
        // Если это внешний сайт, а не API приложения - используем нативный Java-мост
        if (u.startsWith('http') && !u.includes('/api/') && !u.includes('127.0.0.1')) {
            return new Promise((resolve, reject) => {
                if (!window.RZBridge) {
                    // Если моста нет (например, открыли в обычном браузере), отдаем пустоту
                    return resolve(new Response("<html></html>", {status: 200}));
                }
                const id = window.RZBridge.queue(u);
                const timer = setInterval(() => {
                    const resStr = window.RZBridge.take(id);
                    if (resStr) {
                        clearInterval(timer);
                        try {
                            const data = JSON.parse(resStr);
                            if (data.status === 200) {
                                const html = atob(data.body_b64);
                                resolve(new Response(html, {status: 200, headers: {'Content-Type': 'text/html; charset=utf-8'}}));
                            } else {
                                reject(new Error(data.error));
                            }
                        } catch(e) { reject(e); }
                    }
                }, 100);
            });
        }
        return origFetch(url, options);
    };
})();
</script>
"""
if 'window.RZBridge.queue' not in html:
    html = html.replace('<head>', f'<head>\n{bridge_script}')

# 4. Фикс меню (на всякий случай)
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
print("УСПЕХ! Данные исправлены, мост RZBridge внедрен в HTML.")
