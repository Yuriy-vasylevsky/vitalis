"""Measured HTTP probe: no retries, database writes, score calculations or installs."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import http.client
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import threading
import time
from urllib.request import urlopen
from urllib.parse import urlsplit
from ipaddress import ip_address, ip_network

IDS = ['15fa6e91-a130-5af0-bd59-eb68577ec0ba', '4ebce25b-12a5-5c5e-b38d-c49ebe2c90fd', '934b263a-b9fa-53ff-90e6-5fb490d926dd']

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--base-url')
    parser.add_argument('--fixture', action='store_true')
    parser.add_argument('--selector', action='store_true')
    parser.add_argument('--half-close', action='store_true')
    parser.add_argument('--stdlib', action='store_true')
    parser.add_argument('--bounded-read', action='store_true')
    parser.add_argument('--http', default='auto', choices=['auto', 'h11'])
    parser.add_argument('--transport', default='urllib', choices=['urllib', 'keep-alive', 'close'])
    parser.add_argument('--clients', default='1,5,10,20')
    parser.add_argument('--rounds', type=int, default=2)
    parser.add_argument('--workloads', default='interactive,bulk')
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    root = Path('C:/Projects/VITALIS')
    server = None
    log = (args.output / 'server.txt').open('w', encoding='utf-8')
    if args.base_url:
        base = args.base_url.rstrip('/')
        target = urlsplit(base)
        if target.scheme != 'http' or target.path or target.username or target.password:
            raise ValueError('Use an explicit local HTTP origin only')
        if target.hostname != 'localhost':
            address = ip_address(target.hostname)
            if not (address.is_loopback or any(address in ip_network(network) for network in ('10.0.0.0/8', '172.16.0.0/12', '192.168.0.0/16'))):
                raise ValueError('Public network probes are prohibited')
    else:
        with socket.socket() as available:
            available.bind(('127.0.0.1', 0)); port = available.getsockname()[1]
        base = f'http://127.0.0.1:{port}'
        env = dict(os.environ, VITALIS_ANALYTICS_DB=str(root / 'local-data/development/analytics.sqlite'))
        command = [sys.executable, '-m', 'uvicorn', 'task0063_transport_fixture:app' if args.fixture else 'app.main:app', '--host', '127.0.0.1', '--port', str(port), '--http', args.http, '--log-level', 'debug']
        env['PYTHONPATH'] = str(Path(__file__).resolve().parent)
        if args.selector: command.extend(['--loop', 'task0063_transport_fixture:selector_loop_factory'])
        if args.half_close: command.extend(['--http', 'task0063_transport_fixture:HalfCloseProtocol'])
        if args.stdlib:
            assert args.fixture
            command = [sys.executable, str(Path(__file__).with_name('task0063_transport_fixture.py')), str(port)]
        server = subprocess.Popen(command, cwd=root / 'backend', env=env, stdout=log, stderr=subprocess.STDOUT, creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0)
    results = []
    try:
        for attempt in range(100):
            try:
                with urlopen(base + '/api/v1/health', timeout=2) as response:
                    assert response.status == 200
                break
            except OSError:
                if server and server.poll() is not None: raise RuntimeError('Startup failed')
                time.sleep(.1)
        else: raise RuntimeError('Readiness timeout')
        for workload in args.workloads.split(','):
            for clients in map(int, args.clients.split(',')):
                gate = threading.Barrier(clients)
                def worker(index):
                    rows = []
                    gate.wait()
                    for round_index in range(args.rounds):
                        identity = IDS[(index + round_index) % 3]
                        paths = ['/api/v1/profiles', f'/api/v1/profiles/{identity}/dashboard'] if workload == 'interactive' else [f'/api/v1/profiles/{identity}/{route}' for route in ('scores', 'sleep', 'activity', 'heart', 'history')]
                        if args.fixture: paths = ['/payload']
                        for path in paths:
                            started = time.perf_counter(); connection = None
                            row = {'path': path, 'client': index, 'round': round_index}
                            try:
                                if args.transport == 'urllib':
                                    response = urlopen(base + path, timeout=90)
                                else:
                                    authority = base.split('://', 1)[1]
                                    connection = http.client.HTTPConnection(authority, timeout=90)
                                    connection.request('GET', path, headers={'Connection': 'close' if args.transport == 'close' else 'keep-alive'})
                                    response = connection.getresponse()
                                with response:
                                    row.update(status=response.status, content_length=response.getheader('Content-Length'), connection=response.getheader('Connection'))
                                    if args.bounded_read:
                                        parts = []
                                        while True:
                                            part = response.read(16 * 1024)
                                            if not part: break
                                            parts.append(part)
                                        body = b''.join(parts)
                                    else:
                                        body = response.read()
                                    row['bytes'] = len(body)
                                    assert response.status == 200, response.status
                                    assert row['content_length'] is None or len(body) == int(row['content_length'])
                                    json.loads(body)
                                row['ok'] = True
                            except Exception as error:
                                row.update(ok=False, error=type(error).__name__, detail=str(error))
                            finally:
                                if connection: connection.close()
                            row['seconds'] = time.perf_counter() - started; rows.append(row)
                    return rows
                started = time.perf_counter()
                with ThreadPoolExecutor(clients) as pool:
                    rows = [row for group in pool.map(worker, range(clients)) for row in group]
                case = {'workload': workload, 'clients': clients, 'seconds': time.perf_counter() - started, 'requests': len(rows), 'failures': sum(not row['ok'] for row in rows), 'server_exit': server.poll() if server else None, 'rows': rows}
                results.append(case)
                (args.output / 'results.json').write_text(json.dumps({'http': args.http, 'fixture': args.fixture, 'selector': args.selector, 'bounded_read': args.bounded_read, 'stdlib': args.stdlib, 'half_close': args.half_close, 'transport': args.transport, 'rounds': args.rounds, 'base': base, 'cases': results}, indent=2))
                print(json.dumps({key: value for key, value in case.items() if key != 'rows'}), flush=True)
    finally:
        if server and server.poll() is None:
            server.terminate(); server.wait(timeout=15)
        log.close()

if __name__ == '__main__': main()
