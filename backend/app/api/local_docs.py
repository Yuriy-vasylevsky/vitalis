"""Self-contained local API reference: no external Swagger/CDN assets."""
from html import escape
from fastapi.responses import HTMLResponse


def install_docs(app):
    @app.get('/docs',include_in_schema=False,response_class=HTMLResponse)
    def local_reference():
        rows=''.join('<tr><td>GET</td><td><code>'+escape(path)+'</code></td><td>'+escape(operation.get('summary',''))+'</td></tr>'
                     for path,methods in app.openapi()['paths'].items() for method,operation in methods.items() if method=='get')
        return HTMLResponse('''<!doctype html><html lang="uk"><meta charset="utf-8"><meta name="viewport" content="width=device-width">
        <title>VITALIS · Local API reference</title><style>body{font:16px system-ui;background:#111412;color:#eee;max-width:1100px;margin:40px auto;padding:24px}a{color:#b3d6a8}td{padding:16px;border-bottom:1px solid #39423a}code{overflow-wrap:anywhere}table{width:100%}</style>
        <h1>VITALIS · Read-only API</h1><p>SYNTHETIC DATA — DEVELOPMENT MODE</p>
        <p>Локальний доступ до збережених даних. API не розраховує оцінки й не змінює історію.</p>
        <p><a href="/openapi.json">OpenAPI JSON: DTO schemas, parameters and error contracts</a></p>
        <p>Діапазони дат включні, до 366 днів. Розмір сторінки — 1–100. Невідомі профілі — 404, некоректні параметри — 422, неоднозначні ревізії — 409, недоступна база — 503.</p>
        <table><thead><tr><th>Method</th><th>Path</th><th>Operation</th></tr></thead><tbody>'''+rows+'</tbody></table></html>')
