const $ = id => document.getElementById(id);
const preview=document.documentElement.hasAttribute('data-preview');
let active = false, inFlight = false;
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
    const initial=rows.filter(r=>next.start && r.page===next.start);
    const rooms=new Set(initial.map(roomName)), functions=new Set(initial.map(functionName));
    filter=rooms.size===1?[...rooms][0]:'';
    category=functions.size===1?[...functions][0]:'';
    drawer='';lampExceptions.clear();settingsOpen=false;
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
const paths={
  light:'M9 18h6m-5 3h4M8 13a6 6 0 1 1 8 0c-1 .9-1.6 2-1.6 3H9.6c0-1-.6-2.1-1.6-3Z',
  power:'M12 3v8m-4.5-6a8 8 0 1 0 9 0',
  settings:'M4 7h8m4 0h4M4 17h3m4 0h9M12 4v6M7 14v6',
  readings:'M3 18h18M5 14l4-5 4 3 6-8',
  controls:'M3 10l9-7 9 7M5 9v11h14V9M10 20v-6h4v6',
  temp:'M10 14V5a2 2 0 0 1 4 0v9a4 4 0 1 1-4 0Zm2-6v8',
  bolt:'M13 2 5 14h6l-1 8 9-13h-7l1-7Z',
  automation:'m8 4 11 8-11 8V4Z',
  switch:'M7 7h10a5 5 0 1 1 0 10H7A5 5 0 0 1 7 7Zm0 4v2',
  cover:'M2 4h20M4 5v15l5-3V5m11 0v15l-5-3V5M7 6v8m10-8v8',
  down:'m7 10 5 5 5-5',back:'m14 6-6 6 6 6'
};
function icon(name){
  const ns='http://www.w3.org/2000/svg',svg=document.createElementNS(ns,'svg'),path=document.createElementNS(ns,'path');
  svg.setAttribute('viewBox','0 0 24 24');svg.setAttribute('aria-hidden','true');
  path.setAttribute('d',paths[name]||paths.readings);svg.append(path);return svg;
}
function el(tag,cls,text){
  const n=document.createElement(tag);if(cls)n.className=cls;if(text!=null)n.textContent=text;return n;
}
let category='', filter='', drawer='', settingsOpen=false, currentRows=[], busy=false;
const lampExceptions=new Set();
const preferences={};
function prefs(){
  const platform=document.documentElement.dataset.platform||'desktop';
  if(!preferences[platform]){
    let saved={};
    try{if(!preview)saved=JSON.parse(localStorage.getItem('resident-display-'+platform))||{};}catch{}
    preferences[platform]=Object.assign({density:'design',photo:'design',shade:'design',motion:platform==='kobo'?'off':'on',grouping:'rooms',states:'on',layout:'design',theme:'design'},saved);
  }
  return preferences[platform];
}
function appearance(){
  const p=prefs(),root=document.documentElement;
  const defaults={density:'compact',photo:root.dataset.platform==='kobo'?'off':'on',shade:'deep'};
  for(const key of Object.keys(defaults))root.dataset[key]=p[key]==='design'?(design[key]||defaults[key]):p[key];
  root.dataset.motion=p.motion;
  root.dataset.layout=p.layout==='design'?design.layout:p.layout;
  root.dataset.theme=p.theme==='design'?design.theme:p.theme;
}
const isControl=r=>r.actions.some(a=>a!=='view');
function kind(r){
  const d=r.entity.split('.')[0];
  if(d==='cover')return 'cover';
  if(d==='light'||d==='switch')return d;
  if(['automation','script','scene'].includes(d))return 'automation';
  if(d==='climate'||/temperature|thermostat/i.test(r.entity))return 'temp';
  if(/power|energy|charg|vermogen|laad/i.test(r.entity))return 'bolt';
  return 'readings';
}
function roomName(r){return r.room||'Unassigned';}
const functionTypes=[
  ['Lights','light',/^(lights?|lighting|lichten|verlichting)$/i],
  ['Heating','temp',/^(heating|verwarming|climate|klimaat|danfoss)$/i],
  ['Other','cover',/^(other|overig|curtains|gordijnen|covers|shades)$/i],
  ['Ventilation','readings',/^(ventilation|ventilatie)$/i],
  ['EV charging','bolt',/^(ev charging|laadpaal|laden)$/i],
  ['Energy','bolt',/^(energy|energie)$/i],
  ['Batteries','bolt',/^(batteries|batterijen)$/i],
  ['Media','controls',/^media$/i],
  ['Automations','automation',/^(automations|automatiseringen|scenes)$/i],
  ['Switches','switch',/^switches$/i],
  ['Measurements','readings',/^(measurements|metingen)$/i]
];
function functionName(r){
  const domain=r.entity.split('.')[0];
  const direct={light:'Lights',cover:'Other',climate:'Heating',fan:'Ventilation',media_player:'Media'};
  if(direct[domain])return direct[domain];
  const page=functionTypes.find(t=>t[2].test(r.page||''));
  if(page)return page[0];
  if(['battery','power','energy'].includes(r.deviceClass))return r.deviceClass==='battery'?'Batteries':'Energy';
  if(r.page && r.page!==r.room && !/^(overview|home|overzicht|other|overig)$/i.test(r.page))return r.page;
  return {switch:'Switches',automation:'Automations',script:'Automations',scene:'Automations'}[domain]||'Measurements';
}
function groupName(r){
  if(prefs().grouping==='rooms')return roomName(r);
  if(prefs().grouping==='dashboard')return r.page;
  return {cover:'Curtains and shades',light:'Lights',switch:'Switches',automation:'Automations',temp:'Climate',bolt:'Energy',readings:'Measurements'}[kind(r)];
}
function settingsPage(){
  const area=$('settings'),platformLabel=$('platformLabel');area.replaceChildren();
  const back=button('Back to dashboard',()=>{settingsOpen=false;draw(currentRows);$('settingsButton').focus();});
  back.className='back';area.append(back,el('h2','', 'Device settings'));
  const controls=[
    ['density','Spacing',[['design','Use group design'],['compact','Compact'],['roomy','Comfortable']]],
    ['layout','Tile layout',[['design','Use group design'],['grid','Grid'],['list','List']]],
    ['grouping','Group controls by',[['rooms','Room'],['dashboard','Dashboard'],['type','Device type']]],
    ['theme','Color palette',[['design','Use group design'],['sage','Olive'],['slate','Slate blue'],['paper','Paper']]],
    ['photo','Background photograph',[['design','Use group design'],['on','Match tab'],['interior','Living room'],['courtyard','Courtyard'],['off','Hide']]],
    ['shade','Photograph shading',[['design','Use group design'],['deep','Deep'],['soft','Soft']]],
    ['states','Tile status',[['on','Show'],['off','Hide']]],
    ['motion','Transitions',[['on','On'],['off','Off']]]
  ];
  for(const [key,title,choices] of controls){
    const label=el('label','setting',title),select=el('select');
    choices.forEach(([v,t])=>select.add(new Option(t,v)));select.value=prefs()[key];
    select.onchange=()=>{
      prefs()[key]=select.value;appearance();
      if(!preview)try{localStorage.setItem('resident-display-'+document.documentElement.dataset.platform,JSON.stringify(prefs()));}catch{}
    };
    label.append(select);area.append(label);
  }
  if(platformLabel)area.append(platformLabel);
}
const pendingAdjustments=new Map();
async function command(r,action,value){
  if(busy){
    if(action==='stop'){
      pendingAdjustments.delete(r.entity+' position');
      const pending=[...pendingAdjustments];
      pendingAdjustments.clear();
      pendingAdjustments.set(r.entity+' stop',[r.entity,action,value]);
      for(const [key,item] of pending)if(key!==r.entity+' stop')pendingAdjustments.set(key,item);
    }else if(['dim','color','temperature','position','setpoint'].includes(action))pendingAdjustments.set(r.entity+' '+action,[r.entity,action,value]);
    return;
  }
  busy=true;
  try{
    if(preview){
      if(action==='dim')r.brightness=value;
      if(action==='color')r.color=value;
      if(action==='temperature')r.kelvin=value;
      if(action==='setpoint')r.target=value;
      else if(r.entity.startsWith('cover.')){
        if(action==='open')r.position=100;
        if(action==='close')r.position=0;
        if(action==='position')r.position=value;
        if(r.state!==null && action!=='stop')r.state=r.position===0?'closed':'open';
      }else if(r.state!==null && action!=='run')r.state=action==='off'||action==='disable'||(action==='dim' && value===0)?'off':'on';
      $('status').textContent='Simulated · '+r.name+' · '+action;
      draw(currentRows);
    }else{
      await api('act',{entity:r.entity,action,value});await refresh();
    }
  }catch(e){$('status').textContent=message(e);if(action==='setpoint'&&!preview)await refresh(false);}
  finally{
    busy=false;
    for(const [key,[entity,nextAction,nextValue]] of pendingAdjustments){
      pendingAdjustments.delete(key);
      const target=currentRows.find(item=>item.entity===entity && item.actions.includes(nextAction));
      if(target){command(target,nextAction,nextValue);break;}
    }
  }
}
function adjustable(panel,r,action){
  const color=action==='color',dim=action==='dim';
  const label=el('label','adjust'),name=color?'Color':dim?'Brightness':'White temperature';
  const caption=el('span','adjust-title',name),out=el('output');
  const field=el('input');field.type=color?'color':'range';field.setAttribute('aria-label',name+' · '+r.name);
  if(color){field.value=r.color||'#ffffff';}else{
    field.min=dim?0:r.minKelvin;field.max=dim?100:r.maxKelvin;
    field.value=dim?(r.brightness??50):(r.kelvin??Math.round((r.minKelvin+r.maxKelvin)/2));
  }
  const format=()=>out.textContent=color?field.value.toUpperCase():field.value+(dim?'%':' K');
  format();field.oninput=format;
  field.onchange=()=>command(r,action,color?field.value:Number(field.value));
  caption.append(out);label.append(caption,field);panel.append(label);
}
function hueOf(hex){
  if(!/^#[0-9a-f]{6}$/i.test(hex||''))return 0;
  const [r,g,b]=[1,3,5].map(i=>parseInt(hex.slice(i,i+2),16)/255);
  const max=Math.max(r,g,b),delta=max-Math.min(r,g,b);
  if(!delta)return 0;
  const sector=max===r?(g-b)/delta:max===g?(b-r)/delta+2:(r-g)/delta+4;
  return Math.round((sector*60+360)%360);
}
function hueColor(hue){
  const rgb=[5,3,1].map(n=>{
    const k=(n+hue/60)%6;
    return Math.round(255*(1-Math.max(0,Math.min(k,4-k,1)))).toString(16).padStart(2,'0');
  });
  return '#'+rgb.join('');
}
function lampSlider(r,action){
  const label=el('label','lamp-slider '+action);
  const title={dim:'Dim',color:'Hue',temperature:'White'}[action];
  const output=el('output'),input=el('input');input.type='range';
  input.min=action==='temperature'?r.minKelvin:0;
  input.max=action==='color'?359:action==='dim'?100:r.maxKelvin;
  input.value=action==='color'?hueOf(r.color):action==='dim'?(r.brightness??50):(r.kelvin??Math.round((r.minKelvin+r.maxKelvin)/2));
  input.setAttribute('aria-label',title+' · '+r.name);
  const hueNames=['Red','Amber','Yellow','Lime','Green','Mint','Cyan','Azure','Blue','Violet','Purple','Rose'];
  const update=()=>{
    output.textContent=action==='color'?hueNames[Math.round(Number(input.value)/30)%12]:input.value+(action==='dim'?'%':' K');
    input.style.setProperty('--level',((input.value-input.min)/(input.max-input.min)*100)+'%');
    input.setAttribute('aria-valuetext',output.textContent);
  };
  update();input.oninput=update;
  input.onchange=()=>command(r,action,action==='color'?hueColor(Number(input.value)):Number(input.value));
  const mark=el('span','slider-mark',action==='dim'?'☀':action==='color'?'◉':'◐');mark.setAttribute('aria-hidden','true');label.append(mark,input,output);return label;
}
function lampRow(r){
  const row=el('article','lamp-row');row.dataset.on=r.state==='on';
  const power=el('div','lamp-power');
  const canOn=r.actions.includes('on'),canOff=r.actions.includes('off');
  const toggle=canOn&&canOff&&['on','off'].includes(r.state);
  const actions=toggle?[r.state==='on'?'off':'on']:['on','off'].filter(a=>r.actions.includes(a));
  for(const a of actions){
    const b=button('',()=>command(r,a));
    b.className='power-key';b.title='Turn '+a+' · '+r.name;b.setAttribute('aria-label',b.title);
    if(toggle)b.append(icon('power'));else b.textContent=a;
    power.append(b);
  }
  if(!actions.length)power.append(icon('light'));
  const identity=el('div','lamp-name');identity.append(el('strong','',r.name));
  if(prefs().states==='on'&&r.state!==null)identity.append(el('small','',r.state));
  const settings=r.actions.filter(a=>['dim','color','temperature'].includes(a));
  row.append(power,identity);
  if(settings.length){
    const panel=el('div','lamp-options');
    for(const action of ['dim','color','temperature']){
      if(settings.includes(action))panel.append(lampSlider(r,action));
    }
    if(settings.includes('color')){
      const precise=el('details','precise-color');
      precise.append(el('summary','','Exact color'));adjustable(precise,r,'color');panel.append(precise);
    }
    row.append(panel);
  }
  return row;
}
function coverRow(r){
  const card=el('article','cover-row');
  const symbol=el('span','cover-symbol');symbol.append(icon('cover'));
  const name=el('div','lamp-name');name.append(el('strong','',r.name));
  if(r.state!==null && prefs().states==='on')name.append(el('small','',r.state+(r.position!=null?' · '+r.position+'%':'')));
  const controls=el('div','cover-actions');
  for(const action of ['open','stop','close']){
    if(!r.actions.includes(action))continue;
    const b=button({open:'Open',stop:'Stop',close:'Close'}[action],()=>command(r,action));
    b.setAttribute('aria-label',action+' · '+r.name);controls.append(b);
  }
  card.append(symbol,name,controls);
  if(r.actions.includes('position')){
    const label=el('label','cover-position'),out=el('output'),input=el('input');input.type='range';input.min=0;input.max=100;
    input.value=r.position??50;input.setAttribute('aria-label','Open percentage · '+r.name);
    out.textContent=r.position!=null?r.position+'%':'Set position';input.oninput=()=>{out.textContent=input.value+'%';};
    input.onchange=()=>command(r,'position',Number(input.value));label.append(input,out);card.append(label);
  }
  return card;
}
function thermostatRow(r){
  const card=el('article','heat-row'),mark=el('span','heat-symbol'),name=el('div','lamp-name');
  mark.append(icon('temp'));name.append(el('strong','',r.name));
  if(r.measured!=null && prefs().states==='on')name.append(el('small','','Room · '+r.measured+'°'));
  card.append(mark,name);
  if(r.target==null){
    if(r.state!=null)card.append(el('small','',r.state));
    return card;
  }
  const stepper=el('div','setpoint'),output=el('output');
  const controls=r.actions.includes('setpoint') && Number.isFinite(r.increment);
  let target=r.target;
  const format=value=>value.toLocaleString(undefined,{minimumFractionDigits:1,maximumFractionDigits:3})+'°';
  output.textContent=format(target);
  output.setAttribute('aria-label','Target temperature · '+r.name);
  if(controls){
    const next=direction=>{
      const slot=(target-r.minTemp)/r.nativeStep;
      const stride=Math.round(r.increment/r.nativeStep);
      const n=direction>0?Math.floor(slot+1e-7)+stride:Math.ceil(slot-1e-7)-stride;
      const last=Math.floor((r.maxTemp-r.minTemp)/r.nativeStep+1e-7);
      return Number((r.minTemp+Math.max(0,Math.min(last,n))*r.nativeStep).toFixed(3));
    };
    const update=direction=>{
      target=next(direction);output.textContent=format(target);
      sync();command(r,'setpoint',target);
    };
    const minus=button('−',()=>update(-1)),plus=button('+',()=>update(1));
    minus.setAttribute('aria-label','Lower target · '+r.name);plus.setAttribute('aria-label','Raise target · '+r.name);
    const sync=()=>{minus.disabled=next(-1)>=target;plus.disabled=next(1)<=target;};
    sync();stepper.append(minus,output,plus);
  }else stepper.append(output);
  card.append(stepper);return card;
}
function tile(r){
  if(r.entity.startsWith('climate.'))return thermostatRow(r);
  if(kind(r)==='light')return lampRow(r);
  if(kind(r)==='cover')return coverRow(r);
  const card=el('article','tile'),row=el('div','tile-row'),badge=el('span','device-icon');
  card.dataset.on=r.state==='on';badge.append(icon(kind(r)));
  const text=el('div','tile-name'),title=el('strong','',r.name);
  text.append(title);
  if(r.state!==null && (prefs().states==='on'||!isControl(r))){
    const value=r.state+(r.unit?' '+r.unit:'')+(r.state==='on'&&r.brightness!=null?' · '+r.brightness+'%':'');
    text.append(el('small','',value));
  }
  const switches=r.actions.includes('on')&&r.actions.includes('off')&&['on','off'].includes(r.state);
  const available=r.actions.filter(a=>a!=='view');
  const single=available.length===1 && ['run','enable','disable','on','off'].includes(available[0]);
  const primary=switches?(r.state==='on'?'off':'on'):(single?available[0]:null);
  const extras=r.actions.filter(a=>a!=='view' && a!==primary && !(switches && ['on','off'].includes(a)));
  function expand(){drawer=drawer===r.entity?'':r.entity;draw(currentRows);}
  const identity=extras.length?button('',expand):el('div');
  identity.className='identity';identity.append(badge,text);
  if(extras.length){
    identity.setAttribute('aria-expanded',drawer===r.entity);
    identity.setAttribute('aria-label',r.name+' · controls');
    identity.append(icon('down'));
  }
  row.append(identity);
  if(primary){
    const toggle=button('',()=>command(r,primary));toggle.className='quick';
    const verb=['on','off'].includes(primary)?'Turn '+primary:primary;
    toggle.setAttribute('aria-label',verb+' · '+r.name);toggle.title=verb;toggle.append(icon(primary==='run'?'automation':'power'));row.append(toggle);
  }
  card.append(row);
  if(drawer===r.entity && extras.length){
    card.classList.add('expanded');const panel=el('div','drawer');
    for(const action of extras){
      if(['dim','color','temperature'].includes(action))adjustable(panel,r,action);
      else panel.append(button(action.charAt(0).toUpperCase()+action.slice(1),()=>command(r,action)));
    }
    card.append(panel);
  }
  return card;
}
function lightTree(rows){
  const byId=new Map(rows.map(r=>[r.entity,r])),parent=new Map(),children=new Map();
  for(const r of rows){
    for(const id of r.members||[]){
      if(!byId.has(id)||parent.has(id))continue;
      let ancestor=r.entity;
      while(ancestor && ancestor!==id)ancestor=parent.get(ancestor);
      if(ancestor===id)continue;
      parent.set(id,r.entity);
      if(!children.has(r.entity))children.set(r.entity,[]);
      children.get(r.entity).push(byId.get(id));
    }
  }
  function render(r){
    const card=tile(r),members=children.get(r.entity);
    if(!members)return card;
    const block=el('div','light-family'),expanded=lampExceptions.has(r.entity);
    const toggle=button('',()=>{if(expanded)lampExceptions.delete(r.entity);else lampExceptions.add(r.entity);draw(currentRows);});
    toggle.className='member-toggle';toggle.setAttribute('aria-expanded',expanded);
    toggle.setAttribute('aria-label',(expanded?'Collapse ':'Expand ')+r.name+' · '+members.length+' lights');
    toggle.append(el('span','',String(members.length)),icon('down'));
    card.append(toggle);block.append(card);
    if(expanded){
      const list=el('div','member-list');members.forEach(child=>list.append(render(child)));block.append(list);
    }
    return block;
  }
  return {roots:rows.filter(r=>!parent.has(r.entity)),render};
}
function draw(rows){
  currentRows=rows;appearance();document.documentElement.dataset.dashboard='ready';
  $('settingsButton').hidden=false;
  $('settingsButton').replaceChildren(icon('settings'));
  $('settingsButton').onclick=()=>{settingsOpen=!settingsOpen;draw(currentRows);};
  $('items').hidden=settingsOpen;$('filters').hidden=settingsOpen;$('settings').hidden=!settingsOpen;
  $('tabs').hidden=settingsOpen;
  if($('logout'))$('logout').hidden=!settingsOpen;
  $('title').textContent=settingsOpen?'Settings':design.title;
  $('summary').textContent=settingsOpen?'Personalize this device':rows.length+' shared '+(rows.length===1?'entity':'entities');
  if(settingsOpen){settingsPage();return;}
  const items=$('items'),nav=$('tabs'),filters=$('filters');
  const navOffset=nav.scrollLeft, roomOffset=filters.scrollLeft;
  items.replaceChildren();nav.replaceChildren();filters.replaceChildren();
  const rooms=[...new Set(rows.map(roomName))].sort((a,b)=>a.localeCompare(b));
  const available=new Set(rows.map(functionName));
  const categories=[...new Set([...functionTypes.map(t=>t[0]),...available])].filter(name=>available.has(name));
  if(!available.has(category))category='';
  if(!rooms.includes(filter))filter='';
  filters.setAttribute('aria-label','Filter by room');filters.setAttribute('role','group');
  nav.setAttribute('aria-label','Filter by function');
  for(const name of ['',...rooms]){
    const chip=button(name||'All',()=>{filter=name;drawer='';draw(rows);});
    chip.setAttribute('aria-pressed',name===filter);filters.append(chip);
  }
  for(const name of ['',...categories]){
    const tab=button('',()=>{category=name;drawer='';draw(rows);});
    tab.append(icon(name?(functionTypes.find(t=>t[0]===name)?.[1]||'readings'):'controls'),el('span','',name||'All'));
    tab.setAttribute('aria-current',name===category?'page':'false');nav.append(tab);
  }
  nav.scrollLeft=navOffset;filters.scrollLeft=roomOffset;
  const selected=rows.filter(r=>(!filter||roomName(r)===filter)&&(!category||functionName(r)===category));
  document.documentElement.dataset.screen=selected.length && selected.every(r=>!isControl(r))?'readings':'controls';
  if(!selected.length)items.append(el('p','empty',rows.length?'No shared devices match these filters.':'No shared devices yet.'));
  const tree=lightTree(selected);
  const groups=[...new Set(tree.roots.map(groupName))];
  for(const name of groups){
    const section=el('section','cluster'),grid=el('div','tiles');
    section.setAttribute('aria-label',name);
    if(groups.length>1)section.append(el('div','room-marker',name));
    tree.roots.filter(r=>groupName(r)===name).forEach(r=>grid.append(tree.render(r)));
    section.append(grid);
    items.append(section);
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
  } catch(e){delete document.documentElement.dataset.dashboard;active=false;currentRows=[];opened=false;settingsOpen=false;$('settingsButton').hidden=true;$('settings').hidden=true;$('filters').hidden=true;$('filters').replaceChildren();$('summary').textContent='';$('items').hidden=false;$('items').replaceChildren();$('tabs').hidden=true;$('login').hidden=false;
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
setInterval(()=>{if(active&&!busy&&!settingsOpen&&!document.hidden&&!document.querySelector('#items :focus, #tabs :focus'))refresh();},15000);
if('serviceWorker' in navigator)navigator.serviceWorker.register('sw.js').catch(()=>{});
refresh();
}
