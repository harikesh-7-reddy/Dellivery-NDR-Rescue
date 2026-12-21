'use strict';
const $=id=>document.getElementById(id);
const customer=location.hash.startsWith('#chat=')?location.hash.slice(6):'';
const names={en:'English',hi:'Hindi',hinglish:'Hinglish',ta:'Tamil',te:'Telugu',
  CUSTOMER_NOT_REACHABLE:'Customer unreachable',CUSTOMER_REFUSED:'Delivery refused',NOT_ORDERED:'Order denied',
  COD_NOT_READY:'Cash unavailable',ADDRESS_ISSUE:'Address issue',FUTURE_DELIVERY_REQUESTED:'Later delivery requested',
  human:'Human',open:'Open',opt_out:'Opted out',syncing:'Syncing',resolved:'Resolved',closed:'Closed',
  rto:'Return to origin',reattempt:'Reschedule',prepaid:'Prepaid',address_update:'Address correction',
  agent:'Assistant',operator:'Operator',customer:'Customer',handoff:'Escalated',close_politely:'Closed politely'};
const icons={
  package:'M3 7l9-5 9 5v10l-9 5-9-5ZM3 7l9 5 9-5M12 12v10M7.5 4.5l9 5v4',
  inbox:'M2 13 6 4h12l4 9v6H2ZM2 13h6l2 3h4l2-3h6',chart:'M4 20V9m7 11V3m7 17V6',
  sliders:'M3 6h5m4 0h9M3 18h10m4 0h4M8 4h4v4H8zM13 16h4v4h-4zM3 12h18',
  layers:'M3 7l9-5 9 5-9 5ZM3 12l9 5 9-5M3 17l9 5 9-5',down:'m6 9 6 6 6-6',
  logout:'M10 4H3v16h7M8 12h13m-5-5 5 5-5 5',arrow:'M3 12h17m-6-6 6 6-6 6',
  lock:'M5 10h14v11H5ZM8 10V7a4 4 0 0 1 8 0v3M12 14v3',
  refresh:'M20 10a8 8 0 1 0 0 5m0-11v6h-6',plus:'M12 4v16M4 12h16',
  search:'M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0ZM15 15l6 6',left:'m15 5-7 7 7 7',right:'m9 5 7 7-7 7',
  external:'M13 4h7v7M20 4 9 15M10 5H4v15h15v-6',
  user:'M16 7a4 4 0 1 1-8 0 4 4 0 1 1 8 0ZM4 21v-2a6 6 0 0 1 6-6h4a6 6 0 0 1 6 6v2',
  bot:'M4 8h16v12H4ZM12 8V4H9M8 13v2m8-2v2M2 12v4m20-4v4',
  send:'M3 3l18 9-18 9 3-9ZM6 12h15',history:'M4 11a8 8 0 1 1 1 6M4 5v6h6M12 7v5l3 2',
  clock:'M21 12a9 9 0 1 0-18 0 9 9 0 1 0 18 0ZM12 6v6l4 2',
  check:'M21 12a9 9 0 1 1-6-8M8 11l4 4 9-10',
  rupee:'M6 4h12M6 9h12M7 4h3a5 5 0 0 1 0 10H7l8 7',
  chat:'M20 11a8 8 0 1 1-15 4L3 21l6-2M8 10h8M8 13h5',
  growth:'m3 17 6-7 4 4 8-9M14 5h7v7'
};
function el(tag,text,css){const n=document.createElement(tag);if(text!=null)n.textContent=text;if(css)n.className=css;return n}
function icon(key,holder=el('i')){
  const ns='http://www.w3.org/2000/svg',svg=document.createElementNS(ns,'svg'),path=document.createElementNS(ns,'path');
  for(const [k,v] of Object.entries({viewBox:'0 0 24 24',stroke:'currentColor',fill:'none','stroke-width':1.8,'stroke-linecap':'round','stroke-linejoin':'round','aria-hidden':'true'}))svg.setAttribute(k,v);
  path.setAttribute('d',icons[key]||icons.package);svg.append(path);holder.append(svg);return holder
}
document.querySelectorAll('[data-icon]').forEach(n=>icon(n.dataset.icon,n));
const dateFmt=new Intl.DateTimeFormat('en-IN',{day:'numeric',month:'short',timeZone:'Asia/Kolkata'});
const timeFmt=new Intl.DateTimeFormat('en-IN',{hour:'numeric',minute:'2-digit',hour12:true,timeZone:'Asia/Kolkata'});
const time=ts=>timeFmt.format(ts*1000), date=ts=>dateFmt.format(ts*1000), stamp=ts=>date(ts)+' · '+time(ts);
const count=x=>x.toLocaleString('en-IN'), rupee=x=>x===null?'—':'₹'+x.toLocaleString('en-IN',{minimumFractionDigits:2,maximumFractionDigits:2});
const duration=s=>s===null?'—':s<1?'<1 sec':s<60?Math.floor(s)+' sec':s<3600?Math.floor(s/60)+' min '+Math.floor(s%60)+'s':Math.floor(s/3600)+'h '+Math.floor(s/60%60)+'m';
const pct=n=>n===null?'—':Number(n.toFixed(n>0&&n<.01?4:2))+'%';
let selected=null,page=1,screen='inbox',version=0,active=false,lastChat='',lastList='',editing='',timer,role='customer',busy=0;
const formKeys=new Map();
function newKey(){return crypto.randomUUID?crypto.randomUUID():Array.from(crypto.getRandomValues(new Uint8Array(16)),v=>v.toString(16).padStart(2,'0')).join('')}
function notice(s){$('notice').textContent=s;clearTimeout(timer);timer=setTimeout(()=>$('notice').textContent='',2800)}
function error(e){$('error').textContent=e.message}
function connection(ok){
  $('connection').textContent=ok?'Connected':'Offline';
  $('connection').classList.toggle('off',!ok)
}
async function api(path,body,key){
  const headers={'Content-Type':'application/json'};
  if(customer)headers['X-Chat-Token']=customer;
  if(key)headers['Idempotency-Key']=key;
  let r;
  try{r=await fetch(path,{method:body?'POST':'GET',headers,body:body?JSON.stringify(body):undefined,signal:AbortSignal.timeout(130000)})}
  catch(e){connection(false);throw Error('Connection interrupted. Retry the same action to check its status.')}
  const result=await r.json().catch(()=>({}));
  if(!r.ok){
    if(r.status===401&&!customer){clearChat();formKeys.clear();active=false;$('auth').hidden=false;$('nav').hidden=$('account').hidden=$('desk').hidden=true}
    throw Error(result.detail||'Request failed. Try again.')
  }
  return result
}
async function mutation(path,body){
  const id=path+JSON.stringify(body);
  if(!formKeys.has(id))formKeys.set(id,newKey());
  const result=await api(path,body,formKeys.get(id));
  formKeys.delete(id);return result
}
function action(id,fn,event='onclick'){
  const node=$(id);node[event]=async e=>{
    if(event==='onsubmit')e.preventDefault();
    const b=event==='onclick'?node:node.querySelector('button');
    if(b.disabled)return;
    b.disabled=true;busy++;$('error').textContent='';
    try{await fn()}catch(err){error(err)}finally{busy--;b.disabled=false}
  }
}
function empty(message){const n=el('div',message,'empty');n.prepend(icon('inbox'));return n}
function badge(status){return el('span',names[status]||status,'tag '+status)}
function avatar(s){
  const letters=(s.customer_name||'').split(/\s+/).filter(Boolean).slice(0,2).map(x=>Array.from(x)[0]).join('').toUpperCase();
  return el('span',letters||'•','avatar '+['','blue','lavender','sand'][s.id.charCodeAt(0)%4])
}
function tile(title,value,desc,glyph,warn=false){
  const t=el('div',null,'kpi');
  t.append(icon(glyph),el('span',title,'name'),el('b',value),el('small',desc,warn?'alert':''));
  return t
}
function metrics(m){
  $('metrics').replaceChildren(
    tile('Contacted',count(m.contacted),count(m.responded)+' replied','chat'),
    tile('Resolved',count(m.resolved),'Includes returns','check'),
    tile('Rescued',count(m.rescued),pct(m.rescued_pct)+' of contacted','growth'),
    tile('Median resolution',duration(m.median_seconds),'From chat creation','clock'),
    tile('Cost / rescue',rupee(m.inr_per_rescue),m.review?'Review · above ₹10':'Estimated · ₹10 review','rupee',m.review)
  );
  if(screen!=='analytics')return;
  $('basis').textContent=($('workspace').value==='demo'?'Demo simulations':'TMS sandbox events')+' · '+count(m.total)+' cases. Contacted counts unique chats with a posted message. External message delivery is unverified.';
  $('totals').replaceChildren(tile('Imported',count(m.imported),'From carrier feed','package'),tile('Chat posts',count(m.outbound),'Includes reminders','chat'),tile('Escalated',count(m.escalated),m.human+' with operators','user'),tile('First response',duration(m.reply_seconds),'Median time to reply','clock'),tile('Estimated spend',rupee(m.estimated_inr),'Channel costs','rupee'));
  $('charts').replaceChildren();
  const labels={reason:'Failure reasons',language:'Languages',brand:'Brands',outcome:'Conversation outcomes',status:'Case status'};
  for(const [key,values] of Object.entries(m.breakdown)){
    const chart=el('div',null,'chart');chart.append(el('h2',labels[key]));
    if(!m.total)chart.append(el('small','No cases yet'));
    for(const [label,n] of Object.entries(values)){
      const line=el('div',null,'spread'),p=el('progress');p.max=m.total||1;p.value=n;
      const value=names[label]||label;p.setAttribute('aria-label',value);
      line.append(el('span',value,'truncate'),el('b',count(n)));chart.append(line,p)
    }
    $('charts').append(chart)
  }
  $('cost').textContent=count(m.outbound)+' posts × '+rupee(m.message_rate)+' + '+count(m.calls)+' accepted calls × '+rupee(m.call_rate)+' = '+rupee(m.estimated_inr)+' estimated. '+(m.review?'Investigate cost above ₹10 per rescue.':'Review costs above ₹10 per rescue.');
  $('cost').classList.toggle('warn',m.review)
}
function list(data){
  const snapshot=JSON.stringify([data.items,selected]);
  $('count').textContent=count(data.total);$('pagecount').textContent='Page '+page+' of '+Math.max(1,Math.ceil(data.total/40));
  $('prev').disabled=page<=1;$('next').disabled=page*40>=data.total;
  if(snapshot===lastList)return;
  lastList=snapshot;
  $('list').replaceChildren(...data.items.map(s=>{
    const b=el('button'),row=el('div',null,'line'),box=el('div',null,'rowtext'),top=el('div',null,'spread');
    top.append(el('strong',s.customer_name||s.brand),badge(s.status));
    box.append(top,el('span',(names[s.reason]||s.reason)+(s.sync_error?' · Review':''),'reason'),el('span',s.awb+' · '+s.brand,'sub'));
    row.append(avatar(s),box);b.append(row);
    b.setAttribute('aria-pressed',s.id===selected);
    b.onclick=async()=>{
      if(busy)return;
      if(selected!==s.id)clearChat();
      selected=s.id;$('inbox').classList.add('opened');await reload();
      if(innerWidth<=680)$('thread').scrollIntoView({block:'start'})
    };return b
  }));
  if(!data.total)$('list').append(empty($('search').value||$('filter').value?'No matching shipments.':'No shipments yet.'))
}
function setRole(next){
  role=next;$('form').hidden=role!=='customer';$('reply').hidden=role!=='operator';
  $('asCustomer').setAttribute('aria-pressed',role==='customer');$('asOperator').setAttribute('aria-pressed',role==='operator');
  $('hint').textContent=customer?'Reply STOP to opt out.':role==='operator'?'Assistant paused · You are replying as the operator.':$('workspace').value==='demo'?'Customer simulation · No carrier writes.':'Customer input · Confirmed changes update the TMS sandbox.'
}
function chat(messages,status){
  const snap=JSON.stringify(messages),changed=snap!==lastChat;
  if(changed){
    let day='';
    const nodes=[];
    for(const m of messages){
      if(day!==date(m.at)){day=date(m.at);nodes.push(el('span',day,'day'))}
      const b=el('div',null,'bubble '+m.role);
      b.append(el('strong',names[m.role]||m.role),document.createTextNode(m.text));
      const at=el('small',time(m.at)+'  ✓');at.title='Saved in this chat';b.append(at);nodes.push(b)
    }
    if(!nodes.length)nodes.push(empty('No messages posted.'));
    $('chat').replaceChildren(...nodes);$('chat').scrollTop=$('chat').scrollHeight;lastChat=snap
  }
  const closed=!['open','human'].includes(status);
  $('compose').hidden=closed;$('closed').hidden=!closed;
  $('closed').textContent=status==='syncing'?'Waiting for carrier confirmation.':(names[status]||status)+' · No further action required.';
  $('roles').hidden=!!customer||status!=='human';
  setRole(customer||status!=='human'?'customer':role);
  if(changed)requestAnimationFrame(()=>{$('chat').scrollTop=$('chat').scrollHeight})
}
function clearChat(){
  selected=null;lastChat='';role='customer';$('text').value=$('operator').value='';
  $('title').textContent='Conversation';$('person').textContent='Select a shipment';$('avatar').hidden=true;
  for(const k of ['compose','link','ops','closed'])$(k).hidden=true;
  $('chat').replaceChildren(empty('Select a shipment to see its messages.'));
  $('details').replaceChildren();$('timeline').replaceChildren()
}
function showCase({s,m}){
  $('avatar').replaceWith(avatar(s));$('thread').querySelector('.avatar').id='avatar';
  $('person').textContent=s.customer_name||'Customer';$('title').textContent=s.brand+' · '+s.awb;
  $('ops').hidden=$('link').hidden=false;
  $('info').replaceChildren(badge(s.status),el('span',names[s.language]||s.language));
  $('take').hidden=s.status!=='open';$('resume').hidden=s.status!=='human';
  chat(m,s.status);
  const fields=[['AWB',s.awb],['Brand',s.brand],['City',s.city],['Payment',s.payment_mode],['Attempt',s.attempt_no],['Reason',names[s.reason]||s.reason],['Outcome',names[s.outcome]||s.outcome||'Pending']];
  $('details').replaceChildren(...fields.flatMap(([k,v])=>[el('dt',k),el('dd',v??'Unavailable')]));
  $('timeline').replaceChildren(...s.timeline.slice().reverse().map(t=>{const n=el('div',t.action);n.append(el('small',stamp(t.at)));return n}))
}
async function refresh(){
  const request=++version;
  if(customer){
    const d=await api('/api/customer');if(request!==version)return;
    $('person').textContent=d.brand+' · Delivery help';$('title').textContent=d.demo?'Demo chat':'Delivery chat';
    $('ops').hidden=false;$('take').hidden=$('resume').hidden=true;
    $('info').textContent=(names[d.status]||d.status)+' · '+d.status;chat(d.messages,d.status);return
  }
  const data=await api('/api/inbox',{page,workspace:$('workspace').value,status:$('filter').value,search:$('search').value});
  if(request!==version)return;
  active=true;$('desk').hidden=$('nav').hidden=$('account').hidden=false;$('auth').hidden=true;
  connection(true);
  const demo=$('workspace').value==='demo';
  $('demoTools').hidden=!demo||screen!=='inbox';
  $('workspaceNote').textContent=demo?'Demo workspace · Simulated outreach':'TMS sandbox · Confirmed actions update test shipments';
  $('poll').textContent=demo?'Demo · Local chat':!data.polling?'Polling disabled':data.poll?'Last poll '+stamp(data.poll.at)+' · '+count(data.poll.count)+' read'+(data.poll.invalid?' · '+data.poll.invalid+' invalid':''):'Waiting for first full poll';
  $('brands').replaceChildren(...data.brands.map(b=>el('option',b)));
  metrics(data.metrics);
  if(screen!=='inbox')return;
  if(!data.items.length&&page>1){page--;return refresh()}
  if(!selected&&data.items.length&&innerWidth>680)selected=data.items[0].id;
  list(data);
  if(!selected){clearChat();return}
  const d=await api('/api/cases/'+selected);
  if(request===version&&d.s.id===selected)showCase(d)
}
async function reload(){
  try{await refresh()}catch(e){if(customer||$('auth').hidden)error(e)}
  finally{$('loading').hidden=true}
}
function reset(){
  page=1;clearChat();$('inbox').classList.remove('opened');reload()
}
$('back').onclick=()=>$('inbox').classList.remove('opened');
$('asCustomer').onclick=()=>setRole('customer');$('asOperator').onclick=()=>setRole('operator');
$('refresh').onclick=()=>{$('error').textContent='';reload()};
$('workspace').onchange=()=>{$('search').value=$('filter').value='';reset()};
$('filter').onchange=reset;
$('prev').onclick=()=>{if(page>1){clearChat();page--;reload()}};
$('next').onclick=()=>{clearChat();page++;reload()};
let debounce;
$('search').oninput=()=>{clearTimeout(debounce);debounce=setTimeout(reset,260)};
action('login',async()=>{const token=$('token').value.trim();$('token').value='';await api('/api/login',{token});await refresh()},'onsubmit');
action('logout',async()=>{await api('/api/logout',{});location.replace('/')});
action('create',async()=>{
  const d=await mutation('/api/demo',{reason:$('reason').value,language:$('language').value,brand:$('demoBrand').value,customer_name:$('demoName').value});
  clearChat();selected=d.s.id;page=1;$('filter').value=$('search').value='';$('inbox').classList.add('opened');await refresh();
  if(innerWidth<=680)$('thread').scrollIntoView({block:'start'})
});
action('form',async()=>{
  const input=$('text'),text=input.value;
  if(!text.trim())throw Error('Enter a message first.');
  await mutation(customer?'/api/customer':'/api/chat/'+selected,{text});if(text===input.value)input.value='';await refresh()
},'onsubmit');
async function take(body){
  await mutation('/api/takeover/'+selected,body);
  role=body.resume?'customer':'operator';$('operator').value='';await refresh()
}
action('take',()=>take({}));action('resume',()=>take({resume:true}));
action('reply',()=>take({text:$('operator').value}),'onsubmit');
action('link',async()=>{
  const tab=window.open('about:blank','_blank');
  if(!tab)throw Error('Allow a new tab for the private customer chat.');
  tab.opener=null;
  try{const d=await api('/api/link/'+selected,{});tab.location.replace('/'+d.fragment)}
  catch(e){tab.close();throw e}
});
const choices={languages:['en','hi','hinglish','ta','te'],actions:['reattempt','address_update','prepaid','rto']};
async function loadPolicy(){
  const name=$('brand').value.trim();editing='';$('saved').textContent='';
  if(!name)return;
  const policy=await api('/api/brand?name='+encodeURIComponent(name));
  if(name!==$('brand').value.trim())return;
  editing=name;$('tone').value=policy.tone;
  for(const [k,values] of Object.entries(choices)){
    $(k).querySelectorAll('label').forEach(x=>x.remove());
    for(const v of values){
      const label=el('label',names[v]),box=document.createElement('input');
      box.type='checkbox';box.value=v;box.checked=policy[k].includes(v);label.prepend(box);$(k).append(label)
    }
  }
}
$('brand').onchange=()=>loadPolicy().catch(error);
action('config',async()=>{
  if(!editing||editing!==$('brand').value.trim())throw Error('Enter the brand name and wait for its rules.');
  const d={name:editing,tone:$('tone').value};
  for(const k of Object.keys(choices))d[k]=Array.from($(k).querySelectorAll(':checked'),x=>x.value);
  await api('/api/brand',d);$('saved').textContent='Rules saved for '+editing;notice('Brand rules saved')
},'onsubmit');
for(const btn of document.querySelectorAll('nav button'))btn.onclick=()=>{
  screen=btn.dataset.page;
  for(const item of document.querySelectorAll('nav button'))item.setAttribute('aria-current',item===btn?'page':'false');
  $('heading').textContent=({inbox:'Recovery Inbox',analytics:'Analytics',settings:'Brand Settings'})[screen];
  for(const id of ['inbox','analytics','settingsPanel'])$(id).hidden=id!==(screen==='settings'?'settingsPanel':screen);
  $('metrics').hidden=screen==='settings';
  if(screen==='settings'){$('settings').open=true;loadPolicy().catch(error)}
  reload()
};
document.addEventListener('click',e=>{for(const key of ['profile','options'])if(!$(key).contains(e.target))$(key).open=false});
if(customer){$('client').append($('thread'));$('guestMark').hidden=false;active=true}
reload();
setInterval(()=>{if(active&&!document.hidden&&!busy)reload()},6000);
window.addEventListener('focus',()=>{if(active&&!busy)reload()});
window.addEventListener('hashchange',()=>location.reload());
