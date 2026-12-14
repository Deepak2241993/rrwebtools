import json
from bs4 import BeautifulSoup
from celery_app import celery
from services.brokenlink import extract_links, check_single_link
from services.metatag import fetch_html
from services.brokenlink_scan import r,key,load,save,lock,slot,MAX_LINKS,BATCH,TTL

@celery.task(name='rrinfo.brokenlink.run')
def run_scan(sid,generation):
    def cancelled():
        s=load(sid)
        return not s or s['generation']!=generation or s['stop']
    try:
        with lock(sid):
            s=load(sid)
            if not s or s['generation']!=generation or s['status'] not in ('queued','stopping'): return
            s['status']='running' if not s['stop'] else 'stopping'; save(sid,s)
        if not s['initialized']:
            with slot(s['url'],cancelled):
                page=fetch_html(s['url'])
            links,skipped=extract_links(BeautifulSoup(page['html'],'html.parser'),page['final_url'])
            with lock(sid):
                s=load(sid)
                if not s or s['generation']!=generation: return
                if s['stop']: raise InterruptedError()
                selected=links[:MAX_LINKS]
                r.delete(key(sid,'links'))
                if selected: r.rpush(key(sid,'links'),*[json.dumps(x) for x in selected])
                s.update(initialized=True,final_url=page['final_url'],total_links=len(links),available=len(selected),skipped_links=skipped,target=len(selected) if s['mode']=='all' else min(BATCH,len(selected)))
                save(sid,s)
        while True:
            with lock(sid):
                s=load(sid)
                if not s or s['generation']!=generation: return
                if s['stop']: raise InterruptedError()
                if s['checked']>=s['target']:
                    s['status']='completed' if s['checked']>=s['available'] else 'paused'; save(sid,s); return
                index=s['checked']; raw=r.lindex(key(sid,'links'),index)
                if raw is None: raise RuntimeError('Saved link list expired')
                link=json.loads(raw); save(sid,s)
            with slot(link['url'],cancelled):
                result=check_single_link(link)
            with lock(sid):
                s=load(sid)
                if not s or s['generation']!=generation: return
                s['checked']+=1
                status=result['status']; s['counts'][status]=s['counts'].get(status,0)+1
                # Commit result and cursor atomically.
                import time
                s['updated']=time.time()
                with r.pipeline() as p:
                    p.rpush(key(sid,'results'),json.dumps(result)); p.expire(key(sid,'results'),TTL)
                    p.set(key(sid,'state'),json.dumps(s),ex=TTL); p.expire(key(sid,'links'),TTL); p.execute()
    except Exception as exc:
        with lock(sid):
            s=load(sid)
            if s and s['generation']==generation:
                s['status']='stopped' if isinstance(exc,InterruptedError) or s['stop'] else ('paused' if s['initialized'] else 'failed')
                s['error']=None if s['status']=='stopped' else 'Scan interrupted; retry or resume.'
                save(sid,s)
        if not isinstance(exc,InterruptedError): raise
