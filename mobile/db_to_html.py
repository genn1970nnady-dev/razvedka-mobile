import sqlite3, json, os, re, random

# Пути
db_path = os.path.expanduser('~/razvedka-src/data/razvedka.db')
html_path = os.path.expanduser('~/razvedka-mobile/mobile/assets/index.html')
conn = sqlite3.connect(db_path)
conn.row_factory = sqlite3.Row

# Цвета для аватарок конкурентов
colors = ["#28343A", "#3A2B27", "#27312B", "#33292F", "#26323E", "#30302A", "#D62B1F", "#167A55", "#1B4F72", "#7B241C"]
random.seed(42) # Чтобы цвета не менялись при каждой сборке

# 1. Загружаем КОНКУРЕНТОВ (sources)
comps = []
sources = conn.execute("SELECT id, name, region, b2b FROM sources").fetchall()
for i, s in enumerate(sources):
    cid = str(s['id'])
    name = s['name'].replace('"', '\\"')
    region = (s['region'] or "СПб").replace('"', '\\"')
    b2b_str = s['b2b'] or '[]'
    try:
        b2b = json.loads(b2b_str)
        if not isinstance(b2b, list): b2b = []
    except: b2b = []
    
    color = colors[i % len(colors)]
    comps.append(f'{{id:"{cid}",name:"{name}",region:"{region}",color:"{color}",b2b:{json.dumps(b2b, ensure_ascii=False)}}}')

# 2. Загружаем ТОВАРЫ (products)
prods = []
products = conn.execute("SELECT source_id, name, size, price, our_price, cat, b2b FROM products WHERE active=1").fetchall()
for p in products:
    if not p['price']: continue # Пропускаем, если нет цены конкурента
    
    n = p['name'].replace('"', '\\"')
    sz = (p['size'] or "").replace('"', '\\"')
    cp = float(p['price'])
    op = float(p['our_price']) if p['our_price'] else cp # Если нашей цены нет, ставим цену конкурента (чтобы не было ошибки деления)
    cid = str(p['source_id'])
    cat = p['cat'] or 0
    b2b_str = p['b2b'] or '[]'
    try:
        b2b = json.loads(b2b_str)
        if not isinstance(b2b, list): b2b = []
    except: b2b = []

    prods.append(f'{{n:"{n}",sz:"{sz}",cp:{cp},op:{op},c:"{cid}",cat:{cat},b:{json.dumps(b2b, ensure_ascii=False)}}}')

# 3. Загружаем СИГНАЛЫ (signals)
sigs = []
signals = conn.execute("SELECT type, title, detail, comp, delta FROM signals ORDER BY id DESC LIMIT 15").fetchall()
for s in signals:
    t = s['title'].replace('"', '\\"')
    d = s['detail'].replace('"', '\\"')
    c = (s['comp'] or "").replace('"', '\\"')
    
    # Определяем иконку (dn, up, new)
    kind = "new"
    if s['type'] in ['price_down', 'down']: kind = "dn"
    elif s['type'] in ['price_up', 'up']: kind = "up"
    
    delta_str = f"{s['delta']:+.1f}%" if s['delta'] else ""
    m = [delta_str, c] if delta_str else [c]
    
    sigs.append(f'{{t:"{t}",m:{json.dumps(m, ensure_ascii=False)},k:"{kind}"}}')

# 4. Загружаем ПОИСКОВЫЕ ЗАПРОСЫ (SEED) - генерируем на основе имен конкурентов
seeds = []
for s in sources:
    name = s['name'].split('·')[0].strip().replace('"', '\\"')
    seeds.append(f'{{q:"{name} купить двери",r:"СПб",w:1}}')

# --- ОБНОВЛЯЕМ HTML ---
with open(html_path, 'r', encoding='utf-8') as f:
    html = f.read()

html = re.sub(r'var COMPS=\[.*?\];', f'var COMPS=[\n{",\n".join(comps)}\n];', html, flags=re.DOTALL)
html = re.sub(r'var PRODS=\[.*?\];', f'var PRODS=[\n{",\n".join(prods)}\n];', html, flags=re.DOTALL)
html = re.sub(r'var SIGNALS=\[.*?\];', f'var SIGNALS=[\n{",\n".join(sigs)}\n];', html, flags=re.DOTALL)
html = re.sub(r'var SEED=\[.*?\];', f'var SEED=[\n{",\n".join(seeds)}\n];', html, flags=re.DOTALL)

with open(html_path, 'w', encoding='utf-8') as f:
    f.write(html)

print(f"УСПЕХ! Загружено из БД:")
print(f" - Конкурентов: {len(comps)}")
print(f" - Товаров: {len(prods)}")
print(f" - Сигналов: {len(sigs)}")
print(f" - Поисковых запросов: {len(seeds)}")
