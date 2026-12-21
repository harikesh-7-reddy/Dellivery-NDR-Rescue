import requests,time,threading,hashlib
from collections import defaultdict,deque
BASE='https://d2fx6o52qv8n2b.cloudfront.net'
class TMS:
 lock=threading.Lock(); calls=defaultdict(deque)
 def __init__(self,key):self.key=key
 def request(self,method,path,body=None,idem=None):
  headers={'Authorization':'Bearer '+self.key}
  if idem:headers['Idempotency-Key']=idem
  for attempt in range(6):
   while True:
    with self.lock:
     q=self.calls[self.key];now=time.monotonic()
     while q and now-q[0]>=60:q.popleft()
     if len(q)<30:q.append(now);break
     wait=60-(now-q[0])
    time.sleep(max(.05,wait))
   try:
    r=requests.request(method,BASE+path,json=body,headers=headers,timeout=15,allow_redirects=False)
    if 300<=r.status_code<400:raise RuntimeError('Unexpected TMS redirect')
    if r.status_code==429:time.sleep(float(r.headers.get('Retry-After','2')));continue
    if r.status_code<500:r.raise_for_status();return r.json() if r.content else {}
   except (requests.Timeout,requests.ConnectionError):pass
   time.sleep(min(16,2**attempt))
  raise RuntimeError('TMS unavailable; retry safely')
 def events(self,awb=None):
  page=1
  while page:
   from urllib.parse import urlencode
   data=self.request('GET','/v1/ndr?'+urlencode({'status':'open','page':page,'per_page':50,**({'awb':awb} if awb else {})}))
   if isinstance(data,list):yield from data;return
   rows=next((data[k] for k in ('items','events','data','ndrs','results') if isinstance(data.get(k),list)),[])
   yield from rows;page=data.get('next_page')
 def check(self,pin):
  r=self.request('GET','/v1/pincodes/'+pin);return r.get('serviceable',r.get('is_serviceable',False))
 def write(self,awb,a,p,token):
  endpoint={'address_update':'address','prepaid':'payment-mode','opt_out':'opt-out'}.get(a,a)
  return self.request('POST',f'/v1/shipments/{awb}/{endpoint}',p,hashlib.sha256(token.encode()).hexdigest())
