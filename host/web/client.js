const $ = id => document.getElementById(id);
const preview=document.documentElement.hasAttribute('data-preview');
let namedPage=false;
let page = 'Home', active = false, inFlight = false;
let design={title:'My home',start:'',layout:'list',theme:'sage'};
let opened=false, selectionChanged=false;
function autoPlatform(){
  const agent=navigator.userAgent;
  if(/Kobo/i.test(agent))return 'kobo';
  if(/Android/i.test(agent))return 'android';
  if(/iP(hone|ad|od)/i.test(agent)||(navigator.platform==='MacIntel' && navigator.maxTouchPoints>1))return 'ios';
  return 'desktop';
}
function applyDesign(next,platform,rows,openStart){
  design=next;
  document.documentElement.dataset.platform=platform;
  document.documentElement.dataset.theme=design.theme;
  document.documentElement.dataset.layout=design.layout;
  if(openStart){
    namedPage=Boolean(design.start && rows.some(r=>r.page===design.start));
    page=namedPage?design.start:'Home';
  }
}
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
  const pages=[...new Set(rows.map(r=>r.page))].sort();
  const home=button('Home',()=>{namedPage=false;page='Home';draw(rows);});
  home.setAttribute('aria-current',!namedPage);
  $('tabs').append(home);
  for(const name of pages){
    const tab=button(name,()=>{namedPage=true;page=name;draw(rows);});
    tab.setAttribute('aria-current',namedPage && name===page);
    $('tabs').append(tab);
  }
  $('title').textContent=namedPage?page:design.title;
  if(!namedPage){
    if(!pages.length)$('items').textContent='No controls have been shared with you yet.';
    for(const name of pages){
      const count=rows.filter(r=>r.page===name).length;
      const tile=button(name,()=>{namedPage=true;page=name;draw(rows);});
      tile.className='page-tile';
      const detail=document.createElement('small');
      detail.textContent=count+(count===1?' control':' controls');
      tile.append(detail);
      $('items').append(tile);
    }
    return;
  }
  const matches=rows.filter(r=>r.page===page);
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
          if(action==='dim' && r.brightness!=null)field.value=r.brightness;
          if(action==='temperature' && r.kelvin!=null)field.value=r.kelvin;
          field.placeholder=field.min+'–'+field.max+(action==='dim'?' %':' K');
        }
        caption.append(field);card.append(caption);
      }
      const control=button(label?'Apply '+label.toLowerCase().replace('choose ',''):action.charAt(0).toUpperCase()+action.slice(1),async event=>{
        if(label && !field.reportValidity())return;
        if(preview){
          const value=field.type==='color'?field.value:field.valueAsNumber;
          if(action==='color')r.color=value;
          if(action==='dim')r.brightness=value;
          if(action==='temperature')r.kelvin=value;
          if(r.state!==null){
            if(action==='off'||action==='disable'||(action==='dim' && value===0))r.state='off';
            else if(action!=='run')r.state='on';
          }
          $('status').textContent='Simulated · '+r.name+' · '+action+(label?' · '+value:'');
          draw(rows);return;
        }
        event.target.disabled=true;
        try {await api('act',{entity:r.entity,action,value:action==='color'?field.value:field.valueAsNumber}); await refresh();}
        catch(e){$('status').textContent=message(e);await refresh(false);}
      });
      control.setAttribute('aria-label', control.textContent+' · '+r.name);
      card.append(control);
    }
    $('items').append(card);
  }
}
async function refresh(clear=true) {
  if(inFlight)return; inFlight=true;
  try {
    const selection=$('platform').value;
    const platform=selection==='auto'?autoPlatform():selection;
    const {rows,design:next}=await api('dashboard',{platform});
    applyDesign(next,platform,rows,!opened || document.documentElement.dataset.platform!==platform);
    opened=true; active=true; $('login').hidden=true;$('logout').hidden=false;$('tabs').hidden=false;
    if(clear)$('status').textContent='';draw(rows);
  } catch(e){active=false;$('items').replaceChildren();$('tabs').hidden=true;$('login').hidden=false;
    $('title').textContent='Welcome home';if(e.code!==401||!clear)$('status').textContent=message(e);
    $('logout').hidden=e.code!==403;
  } finally {inFlight=false;if(!preview && active && selectionChanged){selectionChanged=false;refresh();}}
}
if(preview){
  window.showDashboardPreview=(rows,next,platform)=>{
    const sample=rows.map(row=>({...row}));
    applyDesign(next,platform,sample,true);
    $('status').textContent='';
    draw(sample);
  };
}else{
const requested=new URLSearchParams(location.search).get('platform');
let initial=requested;
try{initial=initial||localStorage.getItem('resident-platform');}catch{}
if(['android','ios','kobo','desktop','auto'].includes(initial))$('platform').value=initial;
$('platform').onchange=()=>{
  try{localStorage.setItem('resident-platform',$('platform').value);}catch{}
  opened=false;
  if(inFlight){selectionChanged=true;return;}
  if(active)refresh();
};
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
