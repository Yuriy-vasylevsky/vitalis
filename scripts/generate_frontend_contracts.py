"""Generate TypeScript transport declarations from the real local OpenAPI."""
from pathlib import Path
import json
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'backend'))
from app.main import app


def ts(schema):
    if '$ref' in schema:return schema['$ref'].split('/')[-1]
    if 'const' in schema:return json.dumps(schema['const'])
    if 'enum' in schema:return ' | '.join(json.dumps(v) for v in schema['enum'])
    if 'anyOf' in schema:return ' | '.join(ts(s) for s in schema['anyOf'])
    kind=schema.get('type')
    if kind=='array':return '('+ts(schema['items'])+')[]'
    if kind=='object':
        if isinstance(schema.get('additionalProperties'),dict):return 'Record<string, '+ts(schema['additionalProperties'])+'>'
        required=schema.get('required',[])
        return '{ '+ '; '.join(json.dumps(k)+('' if k in required else '?')+': '+ts(v) for k,v in schema.get('properties',{}).items())+' }'
    return {'integer':'number','number':'number','boolean':'boolean','string':'string','null':'null'}.get(kind,'unknown')


if __name__=='__main__':
    schemas=app.openapi()['components']['schemas']
    out=ROOT/'frontend/src/types/api.generated.ts'
    out.parent.mkdir(parents=True,exist_ok=True)
    out.write_text('// Generated from backend OpenAPI. Edit the server DTO or generator, not this file.\n'+
                   '\n'.join('export type '+name+' = '+ts(schema)+';\n' for name,schema in sorted(schemas.items())),encoding='utf-8')
    print(f'Generated {len(schemas)} transport declarations')
