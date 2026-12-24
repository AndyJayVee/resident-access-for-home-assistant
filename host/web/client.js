const $ = id => document.getElementById(id);
let page = 'Thuis', active = false, inFlight = false;
const tabs = ['Thuis', 'Lichten', 'Klimaat', 'Laadpaal', 'Meer'];
function button(text, fn) {
  const b = document.createElement('button'); b.textContent = text; b.onclick = fn; return b;
}
async function api(path, body = {}) {
  const response = await fetch('api/' + path, { method:'POST', headers:{'Content-Type':'application/json','X-Mijn-Huis':'1'}, body:JSON.stringify(body) });
  if (!response.ok) throw Object.assign(new Error(), {code:response.status});
  return response.json();
}
function message(e) {
  return ({401:'Meld je aan met je eigen account.',403:'Geen toegang. Controleer de toestelgoedkeuring.',429:'Te veel pogingen. Probeer het over vijf minuten opnieuw.'})[e.code] || 'Verzoek mislukt. Controleer je verbinding en probeer opnieuw.';
}
function draw(rows) {
  $('items').replaceChildren(); $('tabs').replaceChildren();
  for (const tab of tabs) {
    const b = button(tab, () => { page=tab; draw(rows); }); b.setAttribute('aria-current',tab===page); $('tabs').append(b);
  }
  $('title').textContent=page==='Thuis'?'Mijn woning':page;
  if(page==='Meer'||page==='Thuis'){
    const pages=[...new Set(rows.map(r=>r.page))].sort();
    if(!pages.length)$('items').textContent='Er zijn nog geen functies vrijgegeven.';
    for(const name of pages){const count=rows.filter(r=>r.page===name).length;$('items').append(button(name+(page==='Thuis'?' · '+count:''),()=>{page=name;draw(rows);}));}
    return;
  }
  const matches = rows.filter(r=>page==='Klimaat'?['Verwarming','Ventilatie','Danfoss'].includes(r.page):r.page===page);
  if (!matches.length) $('items').textContent='Er zijn hier nog geen functies vrijgegeven.';
  for (const r of matches) {
    const card=document.createElement('article'), title=document.createElement('h2'); title.textContent=r.name; card.append(title);
    if(r.state!==null) {const s=document.createElement('small'); s.textContent='Stand · '+r.state; card.append(s,document.createElement('br'));}
    for(const action of r.actions.filter(a=>a!=='bekijken')) {
      const field=document.createElement('input');
      if(action==='dimmen'){ field.type='number'; field.min=0;field.max=100; field.placeholder='Helderheid 0–100%'; field.setAttribute('aria-label',field.placeholder);card.append(field);}
      card.append(button(action,async event=>{
        if(action==='dimmen' && (!field.value || !field.checkValidity())) {field.reportValidity();return;}
        event.target.disabled=true;
        try {await api('act',{entity:r.entity,action,value:field.valueAsNumber}); await refresh();}
        catch(e){$('status').textContent=message(e);await refresh(false);}
      }));
    }
    $('items').append(card);
  }
}
async function refresh(clear=true) {
  if(inFlight)return; inFlight=true;
  try {const rows=await api('home'); active=true; $('login').hidden=true;$('logout').hidden=false;$('tabs').hidden=false;
    if(clear)$('status').textContent='';draw(rows);
  } catch(e){active=false;$('items').replaceChildren();$('tabs').hidden=true;$('login').hidden=false;
    $('title').textContent='Welkom thuis';if(e.code!==401||!clear)$('status').textContent=message(e);
    $('logout').hidden=e.code!==403;
  } finally {inFlight=false;}
}
$('login').onsubmit=async e=>{e.preventDefault();try{
  const result=await api('login',{user:$('user').value,password:$('password').value,invite:$('invite').value,device:$('device').value});
  $('password').value='';$('invite').value=''; $('login').hidden=true;
  $('status').textContent='Laat de beheerder dit toestel goedkeuren. Controlecode: '+result.device;
  $('items').replaceChildren(button('Goedkeuring controleren',()=>refresh()));$('logout').hidden=false;
}catch(err){$('status').textContent=message(err);}};
$('logout').onclick=async()=>{try{await api('logout');location.reload();}catch(e){$('status').textContent=message(e);}};
setInterval(()=>{if(active&&!document.hidden&&!document.querySelector('#items input:focus'))refresh();},15000);
if('serviceWorker' in navigator)navigator.serviceWorker.register('sw.js').catch(()=>{});
refresh();
