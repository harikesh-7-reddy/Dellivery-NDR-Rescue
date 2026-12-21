import json,collections
from datetime import date
from agent import step
counts=collections.Counter();errors=[]
for line in open('data/sample_conversations.jsonl'):
 r=json.loads(line);s={'language':r['language'],'reason':r['reason_code'],'city':r['city'],'status':'open'};writes=[]
 for t in r['customer_turns']:step(s,t,lambda p:len(p)==6,lambda a,p:writes.append((a,p)),date(2026,12,21))
 actual=s.get('outcome','no_reply' if not r['customer_turns'] else 'unknown');g=r['gold'];ok=actual==g['action']
 if ok and actual=='address_update':ok=all(writes[-1][1].get(k)==g[k] for k in ('line1','landmark','pincode'))
 if ok and actual=='reattempt':ok=writes[-1][1]['slot']==g['slot'] and (date.fromisoformat(writes[-1][1]['date'])-date(2026,12,21)).days==g['day_offset']
 counts['total']+=1;counts['correct']+=ok
 if not ok:errors.append(r['conversation_id'])
print(dict(counts));print('Mismatch IDs:',errors)
