import re
from datetime import datetime,timedelta,timezone
IST=timezone(timedelta(hours=5,minutes=30))
TEXT={
'en':['Please tell us how we can resolve your delivery.','Please confirm: ','Confirmed. Your request was recorded.','Please provide house number, landmark and a valid six-digit pincode.','Please choose a date within three days (not Sunday) and morning, afternoon or evening.','We cannot offer refunds or discounts. We can arrange delivery or return.','Sorry for the inconvenience. Our operations team can assist.','You are opted out. No more messages.','Reminder: please reply about your delivery.','I can help with your delivery only.'],
'hi':['कृपया बताएं कि डिलीवरी कैसे पूरी करें।','कृपया पुष्टि करें: ','आपका अनुरोध दर्ज हो गया है।','मकान नंबर, पहचान स्थल और छह अंकों का पिनकोड बताएं।','तीन दिनों के अंदर रविवार छोड़कर सुबह, दोपहर या शाम चुनें।','हम छूट या रिफंड नहीं दे सकते। डिलीवरी या वापसी चुनें।','असुविधा के लिए क्षमा करें। हमारी टीम सहायता कर सकती है।','अब आपको संदेश नहीं भेजे जाएंगे।','याद दिलाना: कृपया डिलीवरी के बारे में जवाब दें।','मैं केवल डिलीवरी में सहायता कर सकता हूँ।'],
'hinglish':['Delivery kaise resolve karein?','Please confirm karein: ','Aapki request record ho gayi hai.','House number, landmark aur 6 digit pincode batayein.','Teen din ke andar Sunday chhodkar subah, dopahar ya shaam chuniyega.','Refund ya discount nahi de sakte. Delivery ya return chuniyega.','Sorry, ops team aapki madad kar sakti hai.','Aap opt out ho gaye hain. Aur messages nahi aayenge.','Reminder: delivery ke liye reply karein.','Main sirf delivery mein help kar sakta hoon.'],
 'ta':['உங்கள் விநியோகத்தை எப்படி சரிசெய்யலாம்?','உறுதி செய்யுங்கள்: ','உங்கள் கோரிக்கை பதிவு செய்யப்பட்டது.','வீட்டு எண், அடையாளம் மற்றும் ஆறு இலக்க அஞ்சல் குறியீட்டை அளிக்கவும்.','மூன்று நாட்களுக்குள் ஞாயிறு தவிர காலை, மதியம் அல்லது மாலை தேர்வு செய்யவும்.','தள்ளுபடி அல்லது பணத்தைத் திருப்பித் தர இயலாது. விநியோகம் அல்லது திருப்புதல் தேர்வு செய்யவும்.','மன்னிக்கவும். எங்கள் குழு உதவும்.','இனி செய்திகள் அனுப்பப்படாது.','நினைவூட்டல்: விநியோகம் குறித்து பதிலளிக்கவும்.','விநியோகம் குறித்து மட்டுமே உதவ முடியும்.']}
def lang(t,old='en'):
 if re.search('[\u0b80-\u0bff]',t):return 'ta'
 if re.search('[\u0900-\u097f]',t):return 'hi'
 if re.search(r'\b(haan|nahi|kal|parso|aaj|karo|bhej|chahiye|hai|tha|do|paas)\b',t.lower()):return 'hinglish'
 return old if old in TEXT else 'en'
def initial(s):
 l=s['language']; reason=s['reason']; i=3 if 'ADDRESS' in reason else 4 if 'REACHABLE' in reason else 0
 return TEXT[l][i]
def step(s,t,check,write,today=None):
 t=t.strip(); x=t.lower(); s['language']=lang(t,s['language']); L=TEXT[s['language']]; today=today or datetime.now(IST).date()
 def has(p):return bool(re.search(p,x))
 def finish(a,p):
  write(a,p);s.update(status='resolved',outcome=a,pending=None);return L[2]
 if s['status']=='opt_out':return None
 if has(r'^stop\b|unsubscribe|opt.out|संदेश बंद|செய்தி அனுப்ப வேண்டாம்'):
  write('opt_out',{});s.update(status='opt_out',outcome='opt_out',pending=None);return L[7]
 if s['status']!='open':return None
 if has('idiot|go to hell|useless|bekaar|pagal|dimaag mat|बेकार|परेशान मत|பயனற்ற|தொல்லை'):
  s.update(status='closed',outcome='close_politely',pending=None);return L[6]
 if has('discount|refund|छूट|रिफंड|தள்ளுபடி'):s['outcome']='no_promise';return L[5]
 if has('cricket|match|recommend a|phone batao|मैच|மேட்ச்'):s['outcome']='redirect';return L[9]
 if s.get('pending') and not has(r'\b(but|instead|actually|change|wrong|not|nahi)\b') and has(r'^(yes\b|haan\b|ha\b|correct\b|confirm\b|ok\b|okay\b|हाँ|हां|सही|ஆம்|சரி)'):
  a,p=s['pending'];return finish(a,p)
 a=None;p={}
 if has('never ordered|not order|did not order|cancel|return it|don.t want|wapas|nahi chahiye|रद्द|वापस|नहीं चाहिए|ரத்து|வேண்டாம்|திருப்பி'):
  a='rto';p={'reason':'customer confirmed refusal'}
 elif has('upi|online|prepaid|ऑनलाइन|ஆன்லைன்|ஆன்லைனில்'):
  a='prepaid';p={'mode':'prepaid'}
 elif 'ADDRESS' in s['reason'] or has('address|pincode|landmark|पता|முகவரி'):
  d=s.setdefault('address_draft',{}); pin=re.findall(r'(?<!\d)\d{5,6}(?!\d)',t)
  if pin:d['pincode']=pin[-1]
  clean=re.sub(r'^.*?(?:\.\s*|।\s*|Full address:\s*)','',t,count=1,flags=re.I) if re.search(r'\.\s*|।\s*|Full address:',t,re.I) else t
  m=re.search(r'^(.*),\s*(?:near\s+|landmark\s*:?\s*)?([^,]+?)(?:\s+(?:ke paas|के पास|அருகில்))?,\s*(?:pincode|pin|पिनकोड|பின்கோடு)?\s*\d{5,6}',clean,re.I)
  if m:d.update(line1=re.sub(r'^(?:It is|Full address:)\s+', '',m[1].strip(),flags=re.I),landmark=m[2].strip())
  else:
   m=re.search(r'(?:house|flat|plot|address)\s*[:#]?\s*[^,]+',t,re.I)
   if m and not has('wrong|missing|galat'):d['line1']=m[0]
   m=re.search(r'(?:landmark|near)\s*[: ]\s*([^,]+)',t,re.I)
   if m:d['landmark']=m[1].strip()
  if not all(d.get(k) for k in ('line1','landmark','pincode')) or len(d['pincode'])!=6 or not check(d['pincode']):s['pending']=None;return L[3]
  a='address_update';p={**d,'city':s['city']}
 else:
  day=2 if has('day after tomorrow|parso|परसों|மறுநாள்') else 1 if has('tomorrow|\\bkal\\b|कल|நாளை') else 0 if has('today|\\baaj\\b|आज|இன்று') else None
  slot='morning' if has('morning|subah|सुबह|காலை') else 'afternoon' if has('afternoon|dopahar|दोपहर|மதியம்') else 'evening' if has('evening|shaam|शाम|மாலை') else None
  draft=s.setdefault('slot_draft',{});
  if day is not None:draft['date']=(today+timedelta(days=day)).isoformat()
  iso=re.search(r'\d{4}-\d{2}-\d{2}',t)
  if iso:draft['date']=iso[0]
  if slot:draft['slot']=slot
  if not all(draft.get(k) for k in ('date','slot')):s['pending']=None;return L[4]
  try:date=datetime.fromisoformat(draft['date']).date()
  except ValueError:s['pending']=None;return L[4]
  if not 0<=(date-today).days<=3 or date.weekday()==6:s['pending']=None;return L[4]
  a='reattempt';p={**draft,'note':'Customer confirmed slot'}
 s['pending']=[a,p];return L[1]+', '.join(str(v) for k,v in p.items() if k!='note')
