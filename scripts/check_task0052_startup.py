"""Real local HTTP/lifespan startup checks using only the Python standard library."""
import hashlib
import argparse
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
from time import monotonic,sleep
from urllib.error import URLError
from urllib.request import urlopen


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--output',type=Path);args=parser.parse_args()
    root=Path('C:/Projects/VITALIS');out=args.output or root/'documentation/task0052-readiness'
    out.mkdir(parents=True,exist_ok=True)
    working=root/'local-data/development/analytics.sqlite';legacy=root/'local-data/task004-verified/analytics.sqlite'
    summary={}
    for name,path in (('schema2',working),('legacy',legacy)):
        with socket.socket() as sock:
            sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
        log=out/f'startup-{name}.txt'
        if log.exists():raise FileExistsError(log)
        before=sha(path);env=os.environ.copy();env['VITALIS_ANALYTICS_DB']=str(path)
        with log.open('w',encoding='utf-8') as stream:
            process=subprocess.Popen([sys.executable,'-m','uvicorn','app.main:app','--host','127.0.0.1','--port',str(port),'--lifespan','on'],
                                     cwd=root/'backend',env=env,stdout=stream,stderr=subprocess.STDOUT,
                                     creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0)
            try:
                if name=='schema2':
                    deadline=monotonic()+20;response=None
                    while monotonic()<deadline and process.poll() is None:
                        try:
                            with urlopen(f'http://127.0.0.1:{port}/health',timeout=.5) as reply:
                                response={'status':reply.status,'body':json.load(reply)}
                            break
                        except (URLError,TimeoutError):sleep(.1)
                    assert response=={'status':200,'body':{'status':'ok'}},log.read_text()
                    summary[name]={'http':response,'startup':'PASS','explicit_database':str(path)}
                else:
                    code=process.wait(timeout=20)
                    assert code!=0
                    text=log.read_text();assert 'MigrationRequiredError' in text and 'separate copy' in text
                    summary[name]={'exit_code':code,'clear_migration_error':True,'database_unchanged':sha(path)==before}
                    assert sha(path)==before
            finally:
                if process.poll() is None:
                    process.terminate();process.wait(timeout=10)
    (out/'startup.json').write_text(json.dumps(summary,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(summary,indent=2))


if __name__=='__main__':main()
