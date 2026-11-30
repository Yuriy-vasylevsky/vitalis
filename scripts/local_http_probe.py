"""One-shot loopback HTTP probe; complete body first, then client-owned close.

No automatic retries. This avoids urllib's implicit Connection: close while
retaining status/length/JSON checks in callers. It is not a server workaround.
"""
from http.client import HTTPConnection
from urllib.parse import urlsplit

def request_bytes(url, method='GET', timeout=20):
    target = urlsplit(url)
    if target.scheme != 'http' or target.hostname not in ('127.0.0.1', 'localhost', '::1'):
        raise ValueError('Probe permits loopback HTTP only')
    connection = HTTPConnection(target.hostname, target.port, timeout=timeout)
    try:
        path = target.path or '/'
        if target.query: path += '?' + target.query
        connection.request(method, path, headers={'Connection': 'keep-alive'})
        response = connection.getresponse()
        with response:
            body = response.read()
            declared = response.getheader('Content-Length')
            if declared is not None and len(body) != int(declared):
                raise ValueError('Incomplete HTTP response')
            return response.status, body
    finally:
        connection.close()
