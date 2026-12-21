"""Single-process persistent service; no browser needed for background jobs."""
import os, json, sqlite3, time, threading, hashlib, secrets, uuid, hmac
from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from agent import initial, step, TEXT
from tms import TMS
DB=os.getenv('DB_PATH','rescue.db'); LOCK=threading.RLock(); STOP=threading.Event(); KEYS={}
ADMIN=os.getenv('ADMIN_TOKEN',''); EVAL=os.getenv('ENABLE_EVAL','false').lower()=='true'; KEY=os.getenv('TMS_API_KEY','')
def digest(x):return hashlib.sha256(x.encode()).hexdigest()
def db():
 c=sqlite3.connect(DB);c.execute('PRAGMA journal_mode=WAL');c.executescript('CREATE TABLE IF NOT EXISTS cases(id TEXT PRIMARY KEY, tenant TEXT, awb TEXT, state TEXT, messages TEXT, UNIQUE(tenant,awb)); CREATE TABLE IF NOT EXISTS optouts(tenant TEXT, customer TEXT, PRIMARY KEY(tenant,customer)); CREATE TABLE IF NOT EXISTS brands(name TEXT PRIMARY KEY, config TEXT);');return c
def save(s,m):
 with db() as c:c.execute('INSERT INTO cases VALUES(?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET state=excluded.state,messages=excluded.messages',(s['id'],s['tenant'],s['awb'],json.dumps(s),json.dumps(m)))
def load(i):
 with db() as c:r=c.execute('SELECT state,messages FROM cases WHERE id=?',(i,)).fetchone()
 if not r:raise HTTPException(404,'Unknown conversation')
 return tuple(map(json.loads,r))
def rows(tenant=None):
 with db() as c:r=c.execute('SELECT state,messages FROM cases'+(' WHERE tenant=?' if tenant else ''),(tenant,) if tenant else ()).fetchall()
 return [tuple(map(json.loads,x)) for x in r]
def add(m,role,text):
 if text:m.append(dict(role=role,text=text,at=time.time()))
def start(e,key):
 tenant=digest(key);awb=e['awb']; customer=digest(str(e.get('customer',{}).get('phone') or awb)); l=e.get('customer',{}).get('preferred_language') or e.get('language') or 'en';l=l if l in TEXT else 'en'
 with LOCK,db() as c:
  r=c.execute('SELECT id FROM cases WHERE tenant=? AND awb=?',(tenant,awb)).fetchone()
  if r:return load(r[0])
  opted=c.execute('SELECT 1 FROM optouts WHERE tenant=? AND customer=?',(tenant,customer)).fetchone()
  s=dict(id=uuid.uuid4().hex,tenant=tenant,awb=awb,customer=customer,brand=e.get('brand','Demo'),reason=e.get('reason_code',''),city=e.get('address',{}).get('city',''),language=l,status='opt_out' if opted else 'open',created=time.time(),last_customer=time.time(),reminded=False,timeline=[],demo=key=='demo');m=[]
  if not opted:add(m,'agent',initial(s))
  save(s,m);return s,m
def process(i,text,key):
 if not isinstance(text,str) or not 0<len(text.strip())<=2000:raise HTTPException(422,'Invalid message')
 with LOCK:
  s,m=load(i)
  if digest(key)!=s['tenant']:raise HTTPException(403,'Wrong workspace')
  client=TMS(key)
  def write(a,p):
   token=s['id']+':'+a+':'+json.dumps(p,sort_keys=True)
   if not s['demo']:client.write(s['awb'],a,p,token)
   s['timeline'].append(dict(action=a,at=time.time()))
   if a=='opt_out':
    with db() as c:c.execute('INSERT OR IGNORE INTO optouts VALUES(?,?)',(s['tenant'],s['customer']))
  try:reply=step(s,text,lambda pin:len(pin)==6 if s['demo'] else client.check(pin),write)
  except Exception:raise HTTPException(503,'Carrier unavailable; retry confirmation safely')
  add(m,'customer',text);add(m,'agent',reply);s['last_customer']=time.time();save(s,m);return {'messages':[{'text':reply}] if reply else []}
def tick():
 with LOCK:
  for s,m in rows():
   if s['status']!='open':continue
   age=time.time()-s['last_customer']
   if s['reminded'] and age>=int(os.getenv('HANDOFF_SECONDS','3600')):s['status']='human';s['timeline'].append(dict(action='handoff',at=time.time()));save(s,m)
   elif not s['reminded'] and age>=int(os.getenv('REMINDER_SECONDS','1800')):add(m,'agent',TEXT[s['language']][8]);s['reminded']=True;save(s,m)
def worker():
 while not STOP.wait(10):
  try:tick()
  except Exception:pass
  if KEY:
   try:
    for e in TMS(KEY).events():
     if STOP.is_set():break
     start(e,KEY)
   except Exception:pass
@asynccontextmanager
async def lifespan(app):
 STOP.clear();threading.Thread(target=worker,daemon=True).start();yield;STOP.set()
app=FastAPI(lifespan=lifespan)
def admin(r):
 if not ADMIN or not hmac.compare_digest(r.headers.get('Authorization',''),'Bearer '+ADMIN):raise HTTPException(401,'Operator token required')
def ev():
 if not EVAL:raise HTTPException(404)
@app.get('/')
def home():return FileResponse('static/index.html')
@app.get('/health')
def health():return {'ok':True}
@app.post('/api/eval/conversations')
def evstart(d:dict):
 ev();key=d.get('tms_api_key');awb=d.get('awb')
 if not isinstance(key,str) or not key or not isinstance(awb,str):raise HTTPException(422)
 try:e=next((x for x in TMS(key).events(awb) if x['awb']==awb),None)
 except Exception:raise HTTPException(503,'Carrier unavailable')
 if not e:raise HTTPException(404)
 s,m=start(e,key);KEYS[s['tenant']]=key;return dict(conversation_id=s['id'],messages=[{'text':x['text']} for x in m if x['role']=='agent'][:1])
@app.post('/api/eval/conversations/{i}/messages')
def evmsg(i:str,d:dict):
 ev();s,_=load(i)
 if s['demo']:raise HTTPException(403)
 return process(i,d.get('text'),KEYS.get(s['tenant'],KEY))
@app.post('/api/demo')
def demo(r:Request,d:dict):
 admin(r);s,m=start(dict(awb='DEMO-'+uuid.uuid4().hex,reason_code=d.get('reason','CUSTOMER_NOT_REACHABLE'),language=d.get('language','en'),brand=d.get('brand','Demo'),address={'city':'Hyderabad'}),'demo');return dict(s=s,m=m)
@app.get('/api/list')
def listing(r:Request):
 admin(r);return [dict(s=s,m=m) for s,m in rows() if s['demo'] or (KEY and s['tenant']==digest(KEY))]
@app.post('/api/chat/{i}')
def chat(i:str,r:Request,d:dict):
 admin(r);s,_=load(i);return process(i,d.get('text'),'demo' if s['demo'] else KEY)
@app.post('/api/takeover/{i}')
def takeover(i:str,r:Request,d:dict):
 admin(r)
 with LOCK:
  s,m=load(i)
  if s['tenant'] not in (digest('demo'),digest(KEY)) or s['status'] in ('opt_out','resolved','closed'):raise HTTPException(403)
  s['status']='open' if d.get('resume') else 'human';add(m,'operator',str(d.get('text',''))[:2000]);save(s,m)
 return {'ok':True}
if __name__=='__main__':
 import uvicorn
 uvicorn.run(app,host='0.0.0.0',port=int(os.getenv('PORT','8000')))
