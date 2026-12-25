const $=id=>document.getElementById(id);
let config,key;
function el(tag,text){const n=document.createElement(tag);if(text!==undefined)n.textContent=text;return n;}
function options(select,pairs){const old=select.value;select.replaceChildren();for(const [v,t] of pairs)select.add(new Option(t,v));if(pairs.some(p=>p[0]===old))select.value=old;}
async function api(op,data={}){const r=await fetch('api/'+op,{method:'POST',headers:{'Content-Type':'application/json','X-Resident-Access':'1','X-Admin-Passphrase':key},body:JSON.stringify(data)});if(!r.ok)throw Error('Request failed ('+r.status+'). Check the form and your connection.');return r.json();}
function run(fn){return async e=>{e?.preventDefault();try{await fn();}catch(err){$('status').textContent=err.message;}};}
function btn(text,fn){const b=el('button',text);b.type='button';b.onclick=run(fn);return b;}
function filtered(){const dev=$('haDevice').value;return config.entities.filter(e=>(e.device||'')===dev);}
function entities(){options($('entity'),filtered().map(e=>[e.id,e.name+' · '+e.id])); layers();}
function layers(){
 const list=$('layers');list.replaceChildren();const e=config.entities.find(x=>x.id===$('entity').value);if(!e)return;
 const rule=(k,t)=>config.rules.find(r=>r.entity===e.id&&r.kind===k&&r.target===t)?.actions;
 for(const [kind,title,targets] of [
   ['expose','1 · Choose available actions',[['*','Available in the resident app']]],
   ['group','2 · Set group permissions',config.groups.map(g=>[g,g])],
   ['device','3 · Limit a device (optional)',config.devices.filter(d=>d.approved).map(d=>[d.id,d.name+' · '+d.user])]
 ]){
  const box=el('fieldset');box.append(el('legend',title));list.append(box);
  if(!targets.length){box.append('No approved devices yet.');continue;}
  const select=el('select');select.setAttribute('aria-label',title);options(select,targets);box.append(select);const editor=el('div');box.append(editor);
  function paint(){editor.replaceChildren();const id=select.value, current=rule(kind,id);
    const device=config.devices.find(d=>d.id===id), group=config.users.find(u=>u.name===device?.user)?.grp;
    const exposed=rule('expose','*')||[];
    const choices=kind==='expose'?e.actions:exposed.filter(a=>kind!=='device'||(rule('group',group)||[]).includes(a));
    const selected=current??(kind==='device'?choices:[]);
    const page=el('select');
    if(kind==='expose'){const l=el('label','Dashboard');options(page,config.pageNames.map(n=>[n,n]));page.value=config.pages[e.id]||({light:'Lights',climate:'Heating',media_player:'Media'}[e.id.split('.')[0]]||'Other');l.append(page);editor.append(l);}
    const controls=choices.map(a=>{const l=el('label'),i=el('input');i.type='checkbox';i.checked=selected.includes(a);l.append(i,' '+a);editor.append(l);return [a,i];});
    if(!choices.length)editor.append(el('p','Enable actions in the previous layer first.'));
    async function save(actions){await api('rule',{entity:e.id,kind,target:id,actions,...(kind==='expose'?{page:page.value}:{})});await load();$('status').textContent='Permissions saved.';}
    editor.append(btn('Save',()=>save(controls.filter(x=>x[1].checked).map(x=>x[0]))));
    if(kind==='device')editor.append(btn('Use group permissions',()=>save(null)));
  }
  select.onchange=paint;paint();
 }
}
async function load(){
 config=await api('config');$('firstSteps').open=!config.users.length;$('manage').hidden=false;$('unlock').hidden=true;
 options($('haDevice'),[['','Entities without a device'],...Object.entries(config.haDevices).sort((a,b)=>a[1].localeCompare(b[1]))]);entities();
 const importGroup=$('importGroup');
 const previousGroup=importGroup.value;
 options(importGroup,config.groups.map(g=>[g,g]));
 if(!previousGroup && config.groups.includes('Residents'))importGroup.value='Residents';
 showImportReport();
 closePreview();
 options($('group'),config.groups.map(g=>[g,g]));$('members').replaceChildren();$('devices').replaceChildren();
 for(const u of config.users){const row=el('article'),sel=el('select');sel.setAttribute('aria-label','Group for '+u.name);options(sel,config.groups.map(g=>[g,g]));sel.value=u.grp;
 row.append(el('h2',u.name),sel,btn('Change group',async()=>{await api('membership',{user:u.name,group:sel.value});await load();}));row.append(btn('Remove resident',async()=>{if(confirm('Remove this resident and revoke access on all their devices?')){await api('remove-user',{user:u.name});await load();}}));$('members').append(row);}
 for(const d of config.devices){const row=el('article');row.append(el('h2',d.name),el('p',d.user+' · '+d.id));
 if(!d.approved)row.append(btn('Approve',async()=>{await api('approve',{device:d.id});await load();}));
 row.append(btn('Revoke',async()=>{await api('revoke',{device:d.id});await load();}));$('devices').append(row);}
}
$('haDevice').onchange=entities;$('entity').onchange=layers;$('refresh').onclick=run(load);
$('unlock').onsubmit=run(async()=>{key=$('key').value;await load();$('key').value='';$('status').textContent='';});
$('groupForm').onsubmit=run(async()=>{await api('group',{name:$('groupName').value});$('groupName').value='';await load();});
$('inviteForm').onsubmit=run(async()=>{const r=await api('invite',{user:$('user').value,group:$('group').value});$('code').textContent='Share this single-use code privately. It expires in 24 hours: '+r.code;await load();});

run(async()=>{
  const mode=await api('access-mode');
  if(mode.passphrase){$('unlock').hidden=false;return;}
  try {await load();}
  catch(err){$('status').textContent='Open this page as a Home Assistant administrator. If your Supervisor cannot verify your account, set an admin passphrase in the app configuration and restart. '+err.message;}
})();

async function importControls(button,full){
  button.disabled=true;
  $('status').textContent='Reading Home Assistant dashboards…';
  try {
    const group=$('importGroup').value;
    const result=await api(full?'enable-dashboard-controls':'import-dashboards',{group});
    await load();
    $('importDetails').open=true;
    $('status').textContent=full?'Enabled all supported controls for '+(result.added+result.existing)+' entities in '+group+'. See Last import for details.':'Shared '+result.added+' new entities with '+group+'. Already configured: '+result.existing+'. Restricted or unreadable dashboards, views or cards skipped: '+result.skipped+'.';
  } finally {button.disabled=false;}
}
$('dashboardImport').onclick=run(()=>importControls($('dashboardImport'),false));
$('enableAll').onclick=run(()=>importControls($('enableAll'),true));

function showImportReport(){
  const report=config.reports[$('importGroup').value];
  const box=$('importReport');
  box.replaceChildren();
  if(!report){
    box.append(el('p','No import report saved for this group yet. Preview the current dashboard, or run the import again to record its results.'));
    return;
  }
  box.append(el('p',new Date(report.time*1000).toLocaleString()+' · '+report.entries.length+' entities found · '+report.skipped+' restricted or unreadable items skipped.'));
  const names=new Map(config.entities.map(e=>[e.id,e.name]));
  const pages=new Map();
  for(const entry of report.entries){
    if(!pages.has(entry.page))pages.set(entry.page,[]);
    pages.get(entry.page).push(entry);
  }
  for(const [page,entries] of pages){
    box.append(el('h3',page));
    const list=el('ul');
    for(const entry of entries){
      const outcome=report.full?'Enabled: '+entry.actions.join(', '):entry.added?'Added: '+entry.actions.join(', '):'Already configured · permissions kept';
      list.append(el('li',(names.get(entry.entity)||entry.entity)+' · '+entry.entity+' · '+outcome));
    }
    box.append(list);
  }
}
let previewRequest=0;
function closePreview(){
  previewRequest++;
  $('previewPanel').hidden=true;
  $('previewBody').replaceChildren();
}
$('closePreview').onclick=()=>{closePreview();$('openPreview').focus();};
$('importGroup').onchange=()=>{closePreview();showImportReport();};
let studioRows=[];
function draft(){
  return {title:$('designTitle').value.trim(),start:$('designStart').value,layout:$('designLayout').value,theme:$('designTheme').value,density:$('designDensity').value,photo:$('designPhoto').value,shade:$('designShade').value};
}
function paintStudio(){
  const frame=$('previewBody').querySelector('iframe');
  if(frame?.contentWindow?.showDashboardPreview){
    frame.contentWindow.showDashboardPreview(studioRows,draft(),$('designPlatform').value);
  }
}
async function openStudio(){
  closePreview();
  const request=previewRequest, group=$('importGroup').value, platform=$('designPlatform').value;
  const [rows,design]=await Promise.all([api('preview',{group}),api('design',{group,platform})]);
  if(request!==previewRequest)return;
  studioRows=rows;
  $('designTitle').value=design.title;
  options($('designStart'),[['','Overview'],...[...new Set(rows.map(r=>r.page))].sort().map(p=>[p,p])]);
  $('designStart').value=rows.some(r=>r.page===design.start)?design.start:'';
  $('designLayout').value=design.layout;
  $('designTheme').value=design.theme;
  $('designDensity').value=design.density||'compact';
  $('designPhoto').value=design.photo||(platform==='kobo'?'off':'on');
  $('designShade').value=design.shade||'deep';
  $('designStatus').textContent='';
  const frame=el('iframe');
  frame.title='Interactive dashboard for '+group;
  frame.className='device-'+platform;
  frame.onload=paintStudio;
  frame.src='preview.html';
  $('previewTitle').textContent='Design dashboard · '+group;
  $('previewPanel').hidden=false;
  $('previewBody').append(frame);
  $('previewPanel').scrollIntoView({block:'start'});
}
$('openPreview').onclick=run(openStudio);
$('designPlatform').onchange=run(openStudio);
$('designForm').oninput=()=>{$('designStatus').textContent='Unsaved changes';paintStudio();};
$('designForm').onsubmit=run(async()=>{
  const platform=$('designPlatform').value, group=$('importGroup').value, design=draft();
  await api('save-design',{group,platform,design});
  if(group===$('importGroup').value && platform===$('designPlatform').value && JSON.stringify(design)===JSON.stringify(draft()))
    $('designStatus').textContent='Saved for '+group+' · '+$('designPlatform').selectedOptions[0].textContent+'.';
});
