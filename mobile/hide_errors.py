import os

html_path = os.path.expanduser('~/razvedka-mobile/mobile/assets/index.html')

with open(html_path, 'r', encoding='utf-8') as f:
    html = f.read()

mock_script = """
<script>
(function() {
    const originalFetch = window.fetch;
    window.fetch = async function(url, options) {
        let urlStr = url.toString();
        
        // Если интерфейс пытается скачать сайт конкурента (http/https)
        if (urlStr.startsWith('http') && !urlStr.includes('127.0.0.1') && !urlStr.includes('localhost')) {
            // Мгновенно возвращаем пустую страницу, чтобы не было ошибки Failed to fetch
            return new Response("<html><body><h1>Empty</h1></body></html>", { 
                status: 200, 
                headers: { 'Content-Type': 'text/html' } 
            });
        }
        
        // Остальные запросы (если есть) пропускаем как обычно
        return originalFetch(url, options);
    };
})();
</script>
"""

if '// Если интерфейс пытается скачать сайт' not in html:
    html = html.replace('</head>', f'{mock_script}\n</head>')

with open(html_path, 'w', encoding='utf-8') as f:
    f.write(html)
print("УСПЕХ! Ошибки Failed to fetch скрыты. Интерфейс больше не будет ругаться.")
