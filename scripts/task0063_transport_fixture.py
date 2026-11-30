"""Isolated synthetic transport fixture: no FastAPI, SQLite or project data."""
import asyncio
import os
from uvicorn.protocols.http.h11_impl import H11Protocol

class HalfCloseTransport:
    def __init__(self, transport):
        self.transport = transport; self.timer = None
    def __getattr__(self, key): return getattr(self.transport, key)
    def close(self):
        if self.timer is not None or self.transport.is_closing(): return
        if self.transport.can_write_eof():
            self.transport.write_eof()
            self.timer = asyncio.get_running_loop().call_later(5, self.transport.close)
        else: self.transport.close()

class HalfCloseProtocol(H11Protocol):
    def connection_made(self, transport):
        self.half_close = HalfCloseTransport(transport)
        super().connection_made(self.half_close)
    def connection_lost(self, exc):
        if self.half_close.timer: self.half_close.timer.cancel()
        super().connection_lost(exc)

PAYLOAD = b'{"padding":"' + b'x' * (256 * 1024) + b'"}'

def selector_loop_factory():
    return asyncio.SelectorEventLoop()

async def app(scope, receive, send):
    if scope['type'] == 'lifespan':
        while True:
            event = await receive()
            if event['type'] == 'lifespan.startup':
                await send({'type': 'lifespan.startup.complete'})
            elif event['type'] == 'lifespan.shutdown':
                await send({'type': 'lifespan.shutdown.complete'}); return
    else:
        body = b'{"status":"ok"}' if scope['path'].endswith('health') else PAYLOAD
        await send({'type': 'http.response.start', 'status': 200, 'headers': [(b'content-type', b'application/json'), (b'content-length', str(len(body)).encode())]})
        if os.environ.get('VITALIS_PROBE_CHUNKS') == '1':
            for offset in range(0, len(body), 16384):
                await send({'type': 'http.response.body', 'body': body[offset:offset + 16384], 'more_body': True})
            await send({'type': 'http.response.body', 'body': b''})
        else:
            await send({'type': 'http.response.body', 'body': body})

if __name__ == '__main__':
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
    import sys
    class Handler(BaseHTTPRequestHandler):
        protocol_version = 'HTTP/1.1'
        def do_GET(self):
            body = b'{"status":"ok"}' if self.path.endswith('health') else PAYLOAD
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Content-Length', str(len(body)))
            self.end_headers()
            self.wfile.write(body)
    ThreadingHTTPServer(('127.0.0.1', int(sys.argv[1])), Handler).serve_forever()
