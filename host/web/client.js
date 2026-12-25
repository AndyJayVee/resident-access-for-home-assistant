const $ = id => document.getElementById(id);
const preview=document.documentElement.hasAttribute('data-preview');
let namedPage=false;
let page = 'Home', active = false, inFlight = false;
const tabs = ['Home', 'Lights', 'Climate', 'EV charging', 'More'];
function button(text, fn) {
  const b = document.createElement('button'); b.textContent = text; b.onclick = fn; return b;
}
async function api(path, body = {}) {
  const response = await fetch('api/' + path, { method:'POST', headers:{'Content-Type':'application/json','X-Resident-Access':'1'}, body:JSON.stringify(body) });
  if (!response.ok) throw Object.assign(new Error(), {code:response.status});
  return response.json();
}
function message(e) {
  return ({401:'Sign in with your resident account.',403:'Access denied. Ask your administrator to check device approval.',429:'Too many attempts. Try again in five minutes.'})[e.code] || 'Request failed. Check your connection and try again.';
}
function draw(rows) {
  $('items').replaceChildren(); $('tabs').replaceChildren();
  for (const tab of tabs) {
    const b = button(tab, () => { namedPage=false; page=tab; draw(rows); }); b.setAttribute('aria-current',!namedPage && tab===page); $('tabs').append(b);
  }
  $('title').textContent=!namedPage && page==='Home'?'My home':page;
  if(!namedPage && (page==='More'||page==='Home')){
    const pages=[...new Set(rows.map(r=>r.page))].sort();
    if(!pages.length)$('items').textContent='No controls have been shared with you yet.';
    for(const name of pages){const count=rows.filter(r=>r.page===name).length;$('items').append(button(name+(page==='Home'?' · '+count:''),()=>{namedPage=true;page=name;draw(rows);}));}
    return;
  }
  const matches = rows.filter(r=>!namedPage && page==='Climate'?['Heating','Ventilation','Danfoss'].includes(r.page):r.page===page);
  if (!matches.length) $('items').textContent='No controls are available on this dashboard yet.';
  for (const r of matches) {
    const card=document.createElement('article'), title=document.createElement('h2'); title.textContent=r.name; card.append(title);
    if(r.state!==null) {const s=document.createElement('small'); s.textContent='State · '+r.state; card.append(s,document.createElement('br'));}
    for(const action of r.actions.filter(a=>a!=='view')) {
      const field=document.createElement('input');
      const label = {color:'Choose color', temperature:'White temperature', dim:'Brightness'}[action];
      if(label){
        const caption=document.createElement('label');
        caption.textContent=label;
        if(action==='color'){
          field.type='color';
          field.value=r.color || '#ffffff';
        }else{
          field.type='number'; field.required=true;
          field.min=action==='dim'?0:r.minKelvin;
          field.max=action==='dim'?100:r.maxKelvin;
          field.placeholder=field.min+'–'+field.max+(action==='dim'?' %':' K');
        }
        caption.append(field);card.append(caption);
      }
      const control=button(label?'Apply '+label.toLowerCase().replace('choose ',''):action.charAt(0).toUpperCase()+action.slice(1),async event=>{
        if(preview)return;
        if(label && !field.reportValidity())return;
        event.target.disabled=true;
        try {await api('act',{entity:r.entity,action,value:action==='color'?field.value:field.valueAsNumber}); await refresh();}
        catch(e){$('status').textContent=message(e);await refresh(false);}
      });
      control.disabled=preview;
      field.disabled=preview;
      control.setAttribute('aria-label', control.textContent+' · '+r.name);
      card.append(control);
    }
    $('items').append(card);
  }
}
async function refresh(clear=true) {
  if(inFlight)return; inFlight=true;
  try {const rows=await api('home'); active=true; $('login').hidden=true;$('logout').hidden=false;$('tabs').hidden=false;
    if(clear)$('status').textContent='';draw(rows);
  } catch(e){active=false;$('items').replaceChildren();$('tabs').hidden=true;$('login').hidden=false;
    $('title').textContent='Welcome home';if(e.code!==401||!clear)$('status').textContent=message(e);
    $('logout').hidden=e.code!==403;
  } finally {inFlight=false;}
}
if(preview){
  window.showDashboardPreview=rows=>{page='Home';namedPage=false;draw(rows);};
}else{
$('login').onsubmit=async e=>{e.preventDefault();try{
  const result=await api('login',{user:$('user').value,password:$('password').value,invite:$('invite').value,device:$('device').value});
  $('password').value='';$('invite').value=''; $('login').hidden=true;
  $('status').textContent='Ask your administrator to approve this device. Matching code: '+result.device;
  $('items').replaceChildren(button('Check approval',()=>refresh()));$('logout').hidden=false;
}catch(err){$('status').textContent=message(err);}};
$('logout').onclick=async()=>{try{await api('logout');location.reload();}catch(e){$('status').textContent=message(e);}};
setInterval(()=>{if(active&&!document.hidden&&!document.querySelector('#items :focus, #tabs :focus'))refresh();},15000);
if('serviceWorker' in navigator)navigator.serviceWorker.register('sw.js').catch(()=>{});
refresh();
}
