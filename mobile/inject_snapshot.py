import sqlite3, json, os

db_path = os.path.expanduser('~/razvedka-src/data/razvedka.db')
src_html = os.path.expanduser('~/razvedka-src/mobile/preview-offline.html')
out_html = os.path.expanduser('~/razvedka-mobile/mobile/assets/index.html')

# 1. Загружаем данные из базы
conn = sqlite3.connect(db_path)
conn.row_factory = sqlite3.Row
sources = [dict(r) for r in conn.execute("SELECT * FROM sources").fetchall()]
products = [dict(r) for r in conn.execute("SELECT * FROM products").fetchall()]
signals = [dict(r) for r in conn.execute("SELECT * FROM signals").fetchall()]

# 2. Читаем оригинальный HTML
with open(src_html, 'r', encoding='utf-8') as f:
    html = f.read()

# 3. Ищем window.__SNAPSHOT__ и заменяем данные внутри
start_marker = "window.__SNAPSHOT__ = "
start_idx = html.find(start_marker)

if start_idx != -1:
    start_idx += len(start_marker)
    
    # Используем JSON-декодер, чтобы точно найти конец объекта
    decoder = json.JSONDecoder()
    snapshot_data, end_idx = decoder.raw_decode(html[start_idx:])
    
    # Заменяем пустые массивы на наши данные
    snapshot_data['sources'] = sources
    snapshot_data['products'] = products
    snapshot_data['signals'] = signals
    
    # Если в снимке были другие ключи (например, competitors), подстрахуемся
    if 'competitors' in snapshot_data:
        snapshot_data['competitors'] = sources
    if 'offers' in snapshot_data:
        snapshot_data['offers'] = products

    # Превращаем обратно в JSON
    new_json = json.dumps(snapshot_data, ensure_ascii=False)
    
    # Собираем HTML обратно
    html = html[:start_idx] + new_json + html[start_idx+end_idx:]

    # 4. Сохраняем в наш проект
    with open(out_html, 'w', encoding='utf-8') as f:
        f.write(html)
    
    print(f"УСПЕХ! Данные внедрены в интерфейс: {len(sources)} конкурентов, {len(products)} товаров.")
else:
    print("ОШИБКА: Не удалось найти window.__SNAPSHOT__ в файле.")
