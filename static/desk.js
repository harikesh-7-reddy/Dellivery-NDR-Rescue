'use strict';
const $=id=>document.getElementById(id), customer=location.hash.startsWith('#chat=')?location.hash.slice(6):'';
let selected=null, page=1, version=0, active=false, lastChat='', editing='';
const time=ts=>new Date(ts*1000).toLocaleString();
function el(tag,text){const e=document.createElement(tag);e.textContent=text;return e}
function report(error){$('error').textContent=error.message}
async function api(path,body){
  const headers={'Content-Type':'application/json'};
  if(customer)headers['X-Chat-Token']=customer;
  const response=await fetch(path,{method:body?'POST':'GET',headers,body:body?JSON.stringify(body):undefined});
  const result=await response.json();
  if(!response.ok){
    if(response.status===401&&!customer){active=false;$('auth').hidden=false;$('desk').hidden=$('logout').hidden=true}
    throw Error(result.detail||'Request failed');
  }
  $('error').textContent='';
  return result
}
function action(id,fn,event='onclick'){
  $(id)[event]=async e=>{
    if(event==='onsubmit')e.preventDefault();
    const b=event==='onclick'?$(id):$(id).querySelector('button');
    if(b)b.disabled=true;
    try{await fn()}catch(err){report(err)}finally{if(b)b.disabled=false}
  }
}
function chat(messages,status){
  const snap=JSON.stringify(messages);
  if(lastChat!==snap){
    $('chat').replaceChildren(...messages.map(m=>{
      const b=el('div',m.text);b.className='bubble '+m.role;
      b.append(el('small',m.role+' · '+time(m.at)));return b
    }));
    $('chat').scrollTop=$('chat').scrollHeight;lastChat=snap
  }
  $('form').hidden=!['open','human'].includes(status)
}
async function refresh(){
  const request=++version;
  if(customer){
    const d=await api('/api/customer');
    $('title').textContent=d.brand+' · Delivery help';
    $('info').textContent=(d.demo?'Demo · ':'Sandbox · ')+d.status+' · Reply STOP to opt out.';
    chat(d.messages,d.status);return
  }
  const params=new URLSearchParams({page,workspace:$('workspace').value,status:$('filter').value,search:$('search').value});
  const data=await api('/api/overview?'+params);
  if(request!==version)return;
  active=true;$('desk').hidden=$('logout').hidden=false;$('auth').hidden=true;
  const n=data.metrics;
  const values=[['Contacted',n.contacted],['Resolved',n.resolved],['Rescued',n.rescued+' · '+n.rescued_pct+'%'],['Median resolution',n.median_seconds===null?'—':Math.round(n.median_seconds/60)+' min'],['Cost / rescue',n.inr_per_rescue===null?'—':'₹'+n.inr_per_rescue]];
  $('metrics').replaceChildren(...values.map(([name,v])=>{let box=el('div',name);box.append(el('b',v));return box}));
  $('poll').textContent=!data.polling?'Polling off · configure a sandbox key':data.poll?'Last poll · '+time(data.poll.at)+' · '+data.poll.count+' read · '+data.poll.invalid+' invalid':'Polling sandbox · first sync pending';
  $('brands').replaceChildren(...data.brands.map(b=>el('option',b)));
  $('list').replaceChildren(...data.items.map(x=>{
    const b=el('button',(x.demo?'Demo':'TMS')+' · '+x.brand+' · '+x.status+(x.sync_error?' · review':''));
    b.append(document.createElement('br'),el('span',x.awb+' · '+x.reason));
    b.setAttribute('aria-pressed',String(x.id===selected));
    b.onclick=()=>{selected=x.id;$('text').value=$('operator').value='';refresh().then(()=>{if(innerWidth<=700)$('thread').scrollIntoView()}).catch(report)};
    return b
  }));
  if(!data.total)$('list').append(el('p','No matching shipments.'));
  $('prev').disabled=page===1;$('next').disabled=page*40>=data.total;
  $('count').textContent='Page '+page+' · '+data.total+' found';
  if(!selected)return;
  const {s,m}=await api('/api/cases/'+selected);
  if(request!==version||s.id!==selected)return;
  $('title').textContent=s.brand+' · '+s.awb;
  $('info').textContent=[s.demo?'Demo':'TMS sandbox',s.language,s.status,s.outcome,s.sync_error?'Review carrier sync':''].filter(Boolean).join(' · ');
  $('ops').hidden=false;
  $('take').hidden=s.status!=='open';$('reply').hidden=$('resume').hidden=s.status!=='human';
  chat(m,s.status);
  $('timeline').replaceChildren(...s.timeline.map(t=>el('p',time(t.at)+' · '+t.action)))
}
action('login',async()=>{await api('/api/login',{token:$('token').value});$('token').value='';await refresh()},'onsubmit');
action('logout',async()=>{await api('/api/logout',{});location.reload()});
action('create',async()=>{
  const data=await api('/api/demo',{reason:$('reason').value,language:$('language').value,brand:$('brand').value});
  selected=data.s.id;page=1;$('workspace').value='demo';$('filter').value=$('search').value=$('text').value=$('operator').value='';await refresh()
});
action('form',async()=>{
  const input=$('text');if(!input.value.trim())return;
  await api(customer?'/api/customer':'/api/chat/'+selected,{text:input.value});input.value='';await refresh()
},'onsubmit');
async function take(body){await api('/api/takeover/'+selected,body);$('operator').value='';await refresh()}
action('take',()=>take({}));
action('resume',()=>take({resume:true}));
action('reply',()=>take({text:$('operator').value}),'onsubmit');
action('link',async()=>{
  const d=await api('/api/link/'+selected,{});
  const a=document.createElement('a');a.href='/'+d.fragment;a.target='_blank';a.rel='noopener';a.click()
});
function reset(){
  page=1;selected=null;$('form').hidden=$('ops').hidden=true;$('title').textContent='Customer conversation';
  $('info').textContent='Select a shipment to open its chat.';chat([],'');refresh().catch(report)
}
for(const id of ['workspace','filter'])$(id).onchange=reset;
let delay;
$('search').oninput=()=>{clearTimeout(delay);delay=setTimeout(reset,250)};
$('prev').onclick=()=>{if(page>1){page--;refresh().catch(report)}};
$('next').onclick=()=>{page++;refresh().catch(report)};
const choices={languages:['en','hi','hinglish','ta'],actions:['reattempt','address_update','prepaid','rto']};
async function loadPolicy(){
  if(!$('settings').open)return;
  const name=$('brand').value.trim();editing='';$('saved').textContent='';
  const policy=await api('/api/brand?name='+encodeURIComponent(name));
  if(name!==$('brand').value.trim())return;
  editing=name;$('editing').textContent='Editing '+name;$('tone').value=policy.tone;
  for(const [k,values] of Object.entries(choices)){
    $(k).querySelectorAll('label').forEach(x=>x.remove());
    for(const v of values){
      const label=el('label',v),box=document.createElement('input');
      box.type='checkbox';box.value=v;box.checked=policy[k].includes(v);
      label.prepend(box);$(k).append(label)
    }
  }
}
$('settings').ontoggle=$('brand').onchange=()=>loadPolicy().catch(report);
action('config',async()=>{
  if(!editing||editing!==$('brand').value.trim())throw Error('Load the selected brand before editing.');
  const d={name:editing,tone:$('tone').value};
  for(const k of Object.keys(choices))d[k]=Array.from($(k).querySelectorAll(':checked'),x=>x.value);
  await api('/api/brand',d);$('saved').textContent='Rules saved for '+editing
},'onsubmit');
if(customer){$('client').append($('thread'));$('subtitle').textContent='Customer chat';active=true}
refresh().catch(e=>{if(customer||$('auth').hidden)report(e)});
setInterval(()=>{if(active&&!document.hidden)refresh().catch(report)},5000);
window.addEventListener('focus',()=>{if(active)refresh().catch(report)});
window.addEventListener('hashchange',()=>location.reload());

