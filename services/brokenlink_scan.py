import os, json, time, uuid
from contextlib import contextmanager
from urllib.parse import urlparse
from collections import Counter
from dotenv import load_dotenv
from redis import Redis
load_dotenv()
r = Redis.from_url(os.getenv('REDIS_URL','redis://127.0.0.1:6379/0'), decode_responses=True)
TTL = int(os.getenv('BROKEN_LINK_SCAN_TTL',86400))
MAX_LINKS = int(os.getenv('BROKEN_LINK_MAX_LINKS',5000))
BATCH = int(os.getenv('BROKEN_LINK_BATCH_SIZE',50))
GLOBAL = int(os.getenv('BROKEN_LINK_GLOBAL_LIMIT',10))
DOMAIN = int(os.getenv('BROKEN_LINK_DOMAIN_LIMIT',2))

def key(sid, part): return f'rrinfo:scan:{sid}:{part}'
def load(sid):
    raw = r.get(key(sid,'state'))
    return json.loads(raw) if raw else None

def save(sid, state):
    state['updated'] = time.time()
    r.set(key(sid,'state'),json.dumps(state),ex=TTL)
    for part in ('links','results'): r.expire(key(sid,part),TTL)

def lock(sid): return r.lock(key(sid,'lock'),timeout=15,blocking_timeout=5)

def create(owner,url,mode):
    sid = uuid.uuid4().hex
    state = dict(owner=owner,url=url,final_url=None,status='queued',generation=uuid.uuid4().hex,mode=mode,total_links=0,available=0,checked=0,target=0,initialized=False,error=None,counts={},stop=False)
    save(sid,state)
    return sid,state['generation']

def owned(sid,owner):
    state=load(sid)
    if not state or state['owner']!=owner: raise LookupError('Scan not found')
    return state

def snapshot(sid,owner):
    with lock(sid):
        s=owned(sid,owner)
        if s['status'] in ('queued','running','stopping') and time.time()-s['updated']>180:
            s.update(status='paused' if s['initialized'] else 'failed',error='Worker inactive; resume or start a new scan.',generation=uuid.uuid4().hex)
            save(sid,s)
        return {k:v for k,v in s.items() if k not in ('owner','generation','stop')} | {'scan_id':sid}

# Atomic distributed lease acquisition: both limits or neither.
ACQUIRE = r.register_script('''
local t=redis.call('TIME'); local now=t[1]*1000+math.floor(t[2]/1000)
for i=1,2 do redis.call('ZREMRANGEBYSCORE',KEYS[i],'-inf',now) end
if redis.call('ZCARD',KEYS[1])>=tonumber(ARGV[1]) or redis.call('ZCARD',KEYS[2])>=tonumber(ARGV[2]) then return 0 end
for i=1,2 do redis.call('ZADD',KEYS[i],now+120000,ARGV[3]); redis.call('PEXPIRE',KEYS[i],130000) end
return 1
''')
@contextmanager
def slot(url, cancelled):
    host=(urlparse(url).hostname or '').lower().rstrip('.')
    keys=['rrinfo:slots:global','rrinfo:slots:host:'+host]
    token=uuid.uuid4().hex
    deadline=time.monotonic()+60
    while not ACQUIRE(keys=keys,args=[GLOBAL,DOMAIN,token]):
        if cancelled(): raise InterruptedError('Scan stopped')
        if time.monotonic()>deadline: raise TimeoutError('Concurrency queue busy; resume later')
        time.sleep(.25)
    try:
        if cancelled(): raise InterruptedError('Scan stopped')
        yield
    finally:
        with r.pipeline() as p:
            for k in keys: p.zrem(k,token)
            p.execute()
