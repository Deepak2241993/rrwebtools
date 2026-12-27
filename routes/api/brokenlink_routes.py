# Import this module AFTER seotool is created and BEFORE blueprint registration.
import csv
import io
import uuid
import json

from flask import jsonify, request, session, Response, current_app
from redis.exceptions import RedisError

from routes.api.seotoolapi import seotool

from services.brokenlink_scan import (
    r,
    key,
    create,
    owned,
    snapshot,
    lock,
    save,
    BATCH
)

from tasks.brokenlink_task import run_scan

def owner():
    if 'broken_scan_owner' not in session: session['broken_scan_owner']=uuid.uuid4().hex
    return session['broken_scan_owner']

def reply(data): return jsonify(status=True,data=data)
def error(message,code=400): return jsonify(status=False,message=message),code

def enqueue(sid,generation):
    try: run_scan.delay(sid,generation)
    except Exception:
        with lock(sid):
            from services.brokenlink_scan import load
            s=load(sid)
            if s and s['generation']==generation:
                s.update(status='paused' if s['initialized'] else 'failed',error='Queue unavailable'); save(sid,s)
        raise

@seotool.route('/broken-link/scans',methods=['POST'])
def broken_scan_start():
    data=request.get_json(silent=True)
    if not isinstance(data,dict): return error('Invalid JSON')
    url=data.get('url'); mode=data.get('mode','next')
    if not isinstance(url,str) or not url.strip() or len(url)>2048 or mode not in ('all','next'): return error('Invalid URL or mode')
    url=url.strip(); url=url if '://' in url else 'https://'+url
    try:
        sid,gen=create(owner(),url,mode)
    except RedisError:
        current_app.logger.warning('Broken link state storage unavailable')
        return error('Redis is unavailable. Check the configured Redis service and try again.',503)
    try: enqueue(sid,gen)
    except Exception: return error('Queue unavailable',503)
    return reply({'scan_id':sid}),202

@seotool.route('/broken-link/scans/<sid>',methods=['GET'])
def broken_scan_status(sid):
    try: return reply(snapshot(sid,owner()))
    except LookupError: return error('Scan not found',404)

@seotool.route('/broken-link/scans/<sid>/resume',methods=['POST'])
def broken_scan_resume(sid):
    data=request.get_json(silent=True) or {}; mode=data.get('mode','next') if isinstance(data,dict) else None
    if mode not in ('all','next'): return error('Invalid mode')
    try:
        with lock(sid):
            s=owned(sid,owner())
            if s['status'] in ('queued','running','stopping'): return error('Scan already active',409)
            if s['initialized'] and s['checked']>=s['available']: return error('Scan completed',409)
            gen=uuid.uuid4().hex
            s.update(generation=gen,status='queued',stop=False,error=None,mode=mode,target=s['available'] if mode=='all' else min(s['available'],s['checked']+BATCH)); save(sid,s)
        enqueue(sid,gen)
        return reply({'scan_id':sid}),202
    except LookupError: return error('Scan not found',404)
    except Exception: return error('Queue unavailable',503)

@seotool.route('/broken-link/scans/<sid>/stop',methods=['POST'])
def broken_scan_stop(sid):
    try:
        with lock(sid):
            s=owned(sid,owner())
            if s['status'] in ('queued','running','stopping'):
                s.update(stop=True,status='stopping'); save(sid,s)
        return reply({'scan_id':sid})
    except LookupError: return error('Scan not found',404)

@seotool.route('/broken-link/scans/<sid>/results')
def broken_scan_results(sid):
    try: owned(sid,owner())
    except LookupError: return error('Scan not found',404)
    offset=max(0,request.args.get('offset',0,type=int)); rows=r.lrange(key(sid,'results'),offset,offset+99)
    return reply({'links':[json.loads(x) for x in rows],'next_offset':offset+len(rows)})

@seotool.route('/broken-link/scans/<sid>/csv')
def broken_scan_csv(sid):
    try: owned(sid,owner())
    except LookupError: return error('Scan not found',404)
    fields=['url','anchor_text','type','status_code','status','nofollow','occurrences','response_time_ms','redirect_url','error']
    out=io.StringIO(); writer=csv.writer(out); writer.writerow(fields)
    def safe(v):
        s='' if v is None else str(v)
        return "'"+s if s.lstrip().startswith(('=','+','-','@')) or s.startswith(('\t','\r','\n')) else s
    for raw in r.lrange(key(sid,'results'),0,-1):
        row=json.loads(raw); writer.writerow([safe(row.get(f)) for f in fields])
    return Response('\ufeff'+out.getvalue(),mimetype='text/csv',headers={'Content-Disposition':'attachment; filename="broken-links.csv"','Cache-Control':'no-store'})
