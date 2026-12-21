import os,json,sqlite3,uuid,time,threading,hashlib
from flask import Flask,request,jsonify,send_from_directory,abort
from agent import step,initial,TEXT
from tms import TMS
app=Flask(__name__); DB=os.getenv('DB_PATH','rescue.db');lock=threading.RLock()
def conn():
 c=sqlite3.connect(DB);c.execute('create table if not exists conversations(id text primary key, tenant text, awb text, state text, messages text, updated real)');c.execute('create unique index if not exists shipment on conversations(tenant,awb)');return c
def save(s,m):
 with conn() as c:c.execute('insert or replace into conversations values(?,?,?,?,?,?)',(s['id'],s['tenant'],s['awb'],json.dumps(s),json.dumps(m),time.time()))
def load(i):
 with conn() as c:r=c.execute('select state,messages from conversations where id=?',(i,)).fetchone()
 if not r:abort(404)
 return tuple(map(json.loads,r))
def msg(m,role,text):
 if text:m.append({'role':role,'text':text,'at':time.time()})
def start(e,key):
 tenant=hashlib.sha256(key.encode()).hexdigest();awb=e['awb']
 with conn() as c:r=c.execute('select id from conversations where tenant=? and awb=?',(tenant,awb)).fetchone()
 if r:return load(r[0])
 l=e.get('customer',{}).get('preferred_language') or e.get('language') or 'en';l={'english':'en','hindi':'hi','tamil':'ta'}.get(l.lower(),l.lower());l=l if l in TEXT else 'en'
 s={'id':uuid.uuid4().hex,'tenant':tenant,'awb':awb,'reason':e.get('reason_code',''),'city':e.get('address',{}).get('city',''),'brand':e.get('brand',''),'language':l,'status':'open','created':time.time(),'last_customer':time.time(),'reminded':False,'timeline':[],'demo':key=='demo'};m=[];msg(m,'agent',initial(s));save(s,m);return s,m
keys={}
def process(i,t,key=None):
 with lock:
  s,m=load(i);key=key or keys.get(s['tenant']) or os.getenv('TMS_API_KEY','');client=TMS(key)
  if not s['demo'] and hashlib.sha256(key.encode()).hexdigest()!=s['tenant']:abort(503,'TMS key unavailable; restart conversation with key')
  def write(a,p):
   token=s['id']+':'+a+':'+json.dumps(p,sort_keys=True)
   if not s['demo']:client.write(s['awb'],a,p,token)
   s['timeline'].append({'action':a,'at':time.time()})
  reply=step(s,t,lambda pin:True if s['demo'] else client.check(pin),write);msg(m,'customer',t);msg(m,'agent',reply);s['last_customer']=time.time();save(s,m);return {'messages':[{'text':reply}] if reply else []}
def enabled():
 if os.getenv('ENABLE_EVAL','false').lower() not in ('1','true'):abort(404)
@app.post('/api/eval/conversations')
def evstart():
 enabled();d=request.get_json();key=d['tms_api_key'];client=TMS(key);e=next((e for e in client.events(d['awb']) if e['awb']==d['awb']),None)
 if not e:abort(404)
 with lock:s,m=start(e,key);keys[s['tenant']]=key
 return jsonify(conversation_id=s['id'],messages=[{'text':v['text']} for v in m if v['role']=='agent'][:1])
@app.post('/api/eval/conversations/<i>/messages')
def evmsg(i):enabled();return jsonify(process(i,request.get_json()['text']))
@app.get('/')
def home():return send_from_directory('static','index.html')
@app.post('/api/demo')
def demo():
 e={'awb':'DEMO-'+uuid.uuid4().hex[:8],'reason_code':request.json.get('reason','CUSTOMER_NOT_REACHABLE'),'brand':'Demo','address':{'city':'Hyderabad'},'language':request.json.get('language','en')};s,m=start(e,'demo');return jsonify(s=s,m=m)
@app.get('/api/list')
def listing():
 with conn() as c:rows=c.execute('select state,messages from conversations where tenant=? order by updated desc',(hashlib.sha256(b'demo').hexdigest(),)).fetchall()
 return jsonify([{'s':json.loads(s),'m':json.loads(m)} for s,m in rows])
@app.post('/api/chat/<i>')
def chat(i):
 s,m=load(i)
 if not s['demo']:abort(403)
 return jsonify(process(i,request.json['text'],'demo'))
@app.post('/api/takeover/<i>')
def takeover(i):
 with lock:
  s,m=load(i)
  if not s['demo'] or s['status']=='opt_out':abort(403)
  s['status']='human';msg(m,'operator',request.json.get('text','Operator joined'));save(s,m)
 return jsonify(ok=True)
def tick():
 while True:
  time.sleep(10)
  with lock:
   with conn() as c:rows=c.execute('select state,messages from conversations').fetchall()
   for a,b in rows:
    s,m=json.loads(a),json.loads(b)
    if s['status']!='open':continue
    age=time.time()-s['last_customer']
    if age>=int(os.getenv('HANDOFF_SECONDS','3600')) and s['reminded']:s['status']='human';save(s,m)
    elif age>=int(os.getenv('REMINDER_SECONDS','1800')) and not s['reminded']:msg(m,'agent',TEXT[s['language']][8]);s['reminded']=True;save(s,m)
threading.Thread(target=tick,daemon=True).start()
if __name__=='__main__':app.run(host='0.0.0.0',port=int(os.getenv('PORT','8000')))
