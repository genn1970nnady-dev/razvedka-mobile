import csv, re

new_comps = []
new_seed = []
colors = ["#28343A", "#3A2B27", "#27312B", "#33292F", "#26323E", "#30302A", "#D62B1F", "#167A55"]

# Читаем CSV
with open('competitors.csv', 'r', encoding='utf-8') as f:
    reader = csv.reader(f)
    next(reader, None) # Пропускаем заголовок
    for i, row in enumerate(reader):
        if not row or len(row) < 3: continue
        name = row[1].strip()
        if not name: continue
        
        cid = f"c{i+1}"
        color = colors[i % len(colors)]
        
        # Формируем объект конкурента (ставим регион СПб по умолчанию)
        comp_obj = f'{{id:"{cid}",name:"{name}",region:"СПб",color:"{color}",b2b:["УК","ТСЖ"]}}'
        new_comps.append(comp_obj)
        
        # Генерируем поисковые запросы для вкладки "Поиск"
        new_seed.append(f'{{q:"{name} купить двери",r:"СПб",w:1}}')
        if len(row) > 3 and row[3] and row[3] not in ["-", "не найден"]:
            site = row[3].split('/')[0].strip()
            new_seed.append(f'{{q:"site:{site} двери",r:"СПб",w:2}}')

# Читаем index.html
with open('assets/index.html', 'r', encoding='utf-8') as f:
    html = f.read()

# Оставляем 6 старых конкурентов, чтобы работали демо-товары
old_comps = '''{id:"sd",name:"СеверДверь",region:"СПб",color:"#28343A",b2b:["УК","ТСЖ","МКД"]},{id:"mm",name:"МКД-Металл",region:"СПб",color:"#3A2B27",b2b:["УК","ЖКС","МКД"]},{id:"bd",name:"БалтДверь",region:"Лен. обл.",color:"#27312B",b2b:["УК","оптом"]},{id:"sz",name:"СЗ-Металл",region:"Калининград",color:"#33292F",b2b:["УК","ТСЖ"]},{id:"ps",name:"ПараднаяСПб",region:"СПб",color:"#26323E",b2b:["УК","ЖКС","ТСЖ"]},{id:"lm",name:"ЛюкМастер",region:"СПб",color:"#30302A",b2b:[]}'''

# Склеиваем старых и новых
all_comps = old_comps + ",\n" + ",\n".join(new_comps)
all_seed = ",\n".join(new_seed)

# Заменяем массивы в HTML
html = re.sub(r'var COMPS=\[.*?\];', f'var COMPS=[\n{all_comps}\n];', html, flags=re.DOTALL)
html = re.sub(r'var SEED=\[.*?\];', f'var SEED=[\n{all_seed}\n];', html, flags=re.DOTALL)

with open('assets/index.html', 'w', encoding='utf-8') as f:
    f.write(html)

print(f"OK: Добавлено {len(new_comps)} конкурентов и {len(new_seed)} запросов.")
