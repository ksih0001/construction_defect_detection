'use strict';
const $ = s => document.querySelector(s);
const main = $('main'), modal = $('dialog');
const askedLang = new URLSearchParams(location.search).get('lang');
if (askedLang === 'en' || askedLang === 'zh') localStorage.setItem('lang', askedLang);
let en = localStorage.getItem('lang') === 'en';
const t = (cn, english) => en ? english : cn;
const esc = s => String(s).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const paths = {
  logo:'M3 8V3h5m8 0h5v5m0 8v5h-5m-8 0H3v-5M7.5 18v-7.5L12 6l4.5 4.5V18zM12 6v12',
  user:'M20 21v-2a6 6 0 0 0-6-6h-4a6 6 0 0 0-6 6v2M16 7a4 4 0 1 1-8 0 4 4 0 1 1 8 0',
  logout:'M10 4H4v16h6m5-13 5 5-5 5m5-5H9',
  clock:'M3 12a9 9 0 1 0 2-6L3 8m0-5v5h5m4 0v5l3 2',
  add:'M12 5v14m-7-7h14', arrow:'M4 12h16m-6-6 6 6-6 6',
  upload:'M12 16V3M7 8l5-5 5 5M4 14v5a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-5',
  down:'M12 3v13m-5-5 5 5 5-5M4 16v3a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-3',
  photo:'M3 4h18v16H3zM3 17l5-5 4 4 4-5 5 6M12 9a1 1 0 1 0 0 .1',
  close:'M6 6l12 12M18 6 6 18',check:'M4 13l5 5L20 6',
  info:'M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0M12 16v-5m0-3v.1',
  lang:'M3 5h11M8 3v2m3 0c0 5-4 10-8 12m2-9c1 3 3 5 6 7m1 6 5-13 5 13m-8-4h6',
  lock:'M5 10h14v11H5zM8 10V7a4 4 0 0 1 8 0v3m-4 4v3',
  trash:'M4 7h16M10 11v6m4-6v6M6 7l1 13h10l1-13M9 7V4h6v3',
  eye:'M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7S2 12 2 12m13 0a3 3 0 1 1-6 0 3 3 0 1 1 6 0',
  eyeOff:'M3 3l18 18M10.6 5.1A10 10 0 0 1 12 5c6.5 0 10 7 10 7a17 17 0 0 1-3 3.9M6.6 6.6C3.7 8.4 2 12 2 12s3.5 7 10 7a9.6 9.6 0 0 0 5.4-1.6M9.9 9.9a3 3 0 0 0 4.2 4.2'
};
const icon = n => '<svg aria-hidden="true" viewBox="0 0 24 24"><path d="'+paths[n]+'"/></svg>';
const label = name => t({Crack:'裂缝',Spalling:'剥落',Corrosion:'锈蚀'}[name],name);
// Only the fallback modes are labelled; the normal YOLO26 mode needs no badge.
const modeName = m => m==='rules' ? t('规则演示','Rule-based demo') : m==='hybrid' ? t('部分为规则演示','Partly rule-based') : '';
const size = n => n<1048576?Math.ceil(n/1024)+' KB':(n/1048576).toFixed(1)+' MB';
const count = n => t(n+' 张照片',n+' photo'+(n===1?'':'s'));
const date = job => new Date(job.created*1000).toLocaleString(en?'en-GB':'zh-CN',{year:'numeric',month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit'});
const reason = key => ({
  mismatch:t('两次输入的密码不一致。','Passwords do not match.'),
  fields:t('用户名须为 2–64 个字符，密码须为 8–128 个字符。请检查输入。','Check your details. Use 2–64 characters for username and 8–128 for password.'),
  taken:t('该用户名已注册。','Username already taken.'),
  credentials:t('用户名或密码错误。','Incorrect username or password.'),
  format:t('仅支持 PNG、JPG 和 JPEG 图片。','Only PNG, JPG and JPEG files are supported.'),
  limit:t('每批最多选择 200 张照片。','Select up to 200 photos per inspection.'),
  size:t('单张上限 20 MB，每批上限 1 GB。','Limit of 20 MB per photo and 1 GB per batch.'),
  login:t('登录已过期，请重新登录。','Session expired. Sign in again.'),
  missing:t('记录不存在或已过期。','Inspection unavailable or expired.'),
  blur:t('已跳过，清晰度或纹理不足','Skipped · low sharpness or texture'),
  small:t('已跳过，短边不足 96 px','Skipped · short side under 96 px'),
  invalid:t('已跳过，图片无效或超出规格','Skipped · invalid or unsupported image'),
  error:t('分析失败，请重试','Analysis failed. Please retry.')
}[key] || t('操作失败，请检查本地服务并重试。','Could not complete request. Check the local server and retry.'));
let user = {}, screen='auth', signup=false, selected=[], urls=[], busy=false;
let logs=[], result=null, poll, messageTimer, focusIndex=0, filter='', ascending=false;
function notify(msg) {
  clearTimeout(messageTimer);
  $('#notice').textContent=msg;
  $('#notice').hidden=false;
  messageTimer=setTimeout(()=>$('#notice').hidden=true,5000);
}
async function api(path, data) {
  const options = data===undefined ? {} : {method:'POST',headers:{'X-PCS':'1'},
    body:data instanceof Blob?data:JSON.stringify(data)};
  const response=await fetch('/api/'+path,options);
  const obj=await response.json();
  if(!response.ok){
    if(response.status===401) reset();
    throw new Error(obj.error);
  }
  return obj;
}
const btn=(a,html,cls='')=>'<button type="button" data-act="'+a+'" class="'+cls+'">'+html+'</button>';
const createText=()=>t('新建检测','New inspection');
const historyText=()=>t('历史记录','Log history');
// Reports downloaded in this visit keep showing "Downloaded" (clicking again downloads again).
const downloaded=new Set();
const download=(job,cls='primary')=>downloaded.has(job.id)?
  '<a class="button '+cls+' done" href="/api/jobs/'+job.id+'/report" download>'+icon('check')+t('已下载','Downloaded')+'</a>':
  '<a class="button '+cls+'" href="/api/jobs/'+job.id+'/report" download>'+icon('down')+t('下载报告','Download report')+'</a>';
function header(){
  document.documentElement.lang=en?'en':'zh-CN';
  $('header').innerHTML='<div class="top"><div class="brand"><img src="/detecta.svg" alt="Detecta"></div>'+
    (user.name?'<nav>'+btn('new',icon('add')+createText(),screen==='history'?'':'active')+
    btn('history',icon('clock')+historyText(),screen==='history'?'active':'')+'</nav>':'')+
    '<div class="right">'+btn('language',icon('lang')+t('EN','中文'),'plain')+
    (user.name?'<span class="person" title="'+esc(user.name)+'">'+icon('user')+'<span>'+esc(user.name)+'</span></span>'+btn('logout',icon('logout')+'<span class="txt">'+t('退出','Log out')+'</span>','plain'):'')+'</div></div>';
  $('header').inert=busy;
}
function reset(){
  clearTimeout(poll);
  modal.close(); user={}; signup=false; busy=false; logs=[]; result=null; selected=[];
  show('auth');
}
function show(next){
  clearTimeout(poll);
  urls.forEach(URL.revokeObjectURL);
  urls=[];
  screen=next;
  header();
  main.className=next;
  ({auth:authPage,new:uploadPage,history:historyPage,results:resultsPage,progress:progressPage})[next]();
}
function authPage(){
  const sign=t('登录','Sign in'), create=t('创建账号','Create account');
  const field=(name,title,type='text',auto=name,min=1,max=64)=>{
    const input='<input id="f-'+name+'" name="'+name+'" required type="'+type+'" autocomplete="'+auto+'" minlength="'+min+'" maxlength="'+max+'">';
    return '<label for="f-'+name+'">'+title+'</label>'+(type==='password'?
      '<span class="pw">'+input+'<button type="button" data-act="peek" aria-pressed="false" aria-label="'+t('显示密码','Show password')+'">'+icon('eye')+'</button></span>':input);
  };
  main.innerHTML='<canvas class="backdrop" aria-hidden="true"></canvas><div class="entry"><section class="intro">'+
    '<h1>'+t('AI 混凝土表面检测','AI-Powered <br>Concrete Inspection')+'</h1>'+
    '<p class="lead">'+t('上传现场照片，查看疑似裂缝、剥落和钢筋锈蚀的位置。','Upload site photos to identify possible cracks, spalling and corrosion.')+'</p>'+
    '<figure class="scene"><canvas aria-hidden="true"></canvas></figure></section>'+
    '<section class="access"><form novalidate><h2>'+(signup?create:t('欢迎回来','Welcome back'))+'</h2>'+
    '<div class="tabs" role="group">'+btn('loginTab',sign,signup?'':'current')+btn('registerTab',create,signup?'current':'')+'</div>'+
    (signup?field('fullname',t('姓名','Full name'),'text','name',1,60):'')+
    field('username',t('用户名','Username'),'text','username',2)+
    field('password',t('密码','Password')+(signup?t('（至少 8 位）',' (8+ characters)'):''),'password',signup?'new-password':'current-password',8,128)+
    (signup?field('confirm',t('确认密码','Confirm password'),'password','new-password',8,128):'')+
    '<p class="error" role="alert" hidden></p>'+
    '<button type="submit" class="primary">'+(signup?create:t('登录工作台','Sign in to dashboard'))+icon('arrow')+'</button>'+
    '<small>'+icon('lock')+t('检测记录最多保留 7 天，之后自动删除','Inspections are deleted automatically after 7 days')+'</small></form></section></div>';
  if(window.mountBackdrop)mountBackdrop($('.backdrop'));
  if(window.mountScan)mountScan($('.scene canvas'),{crack:t('裂缝','Crack'),spalling:t('剥落','Spalling'),corrosion:t('锈蚀','Corrosion')},'/facade.svg');
  const form=$('form'), error=form.querySelector('.error'), submit=form.querySelector('[type=submit]');
  const fail=msg=>{error.textContent=msg;error.hidden=false};
  form.onsubmit=async e=>{
    e.preventDefault();
    if(form.ariaBusy==='true')return;
    error.hidden=true;
    const data=Object.fromEntries(new FormData(form));
    const bad=[...form.elements].find(el=>el.name&&!el.checkValidity());
    if(bad){bad.focus();return fail(reason('fields'))}
    if(signup&&data.password!==data.confirm){form.elements.confirm.focus();return fail(reason('mismatch'))}
    const label=submit.innerHTML;
    form.ariaBusy='true'; submit.disabled=true;
    submit.textContent=signup?t('正在创建…','Creating account…'):t('正在登录…','Signing in…');
    try{user=await api(signup?'register':'login',data); show('new')}
    catch(err){form.ariaBusy='false';submit.disabled=false;submit.innerHTML=label;fail(reason(err.message))}
  };
}
function intro(title,m){
  return '<div class="heading"><h1>'+title+'</h1>'+(modeName(m)?'<span class="mode">'+modeName(m)+'</span>':'')+'</div>';
}
function caution(m){
  return '<p class="caution">'+icon('info')+(m==='rules'?
    t('当前按颜色与纹理筛查疑似区域。评分仅表示规则匹配程度，所有照片均需人工复核。','Colour and texture rules flag potential defects. Scores are rule matches. Review all photos manually.'):
    t('模型仅辅助筛查。所有照片均需人工复核。','Model predictions require manual review of all photos.'))+'</p>';
}
function uploadPage(){
  main.innerHTML=intro(createText(),user.mode)+'<section class="panel uploader"><h2>'+t('上传现场照片','Upload site photos')+'</h2>'+
    '<p>'+t('请选择清晰的混凝土表面照片。每批最多 200 张，单张不超过 20 MB。','Use clear photos of concrete surfaces. Up to 200 photos per batch, 20 MB each.')+'</p>'+
    '<input type="file" accept=".png,.jpeg,.jpg" multiple hidden id="files">'+
    '<div id="drop"><div class="symbol">'+icon('upload')+'</div><strong>'+t('拖放照片到这里','Drag and drop photos here')+'</strong>'+
    '<p>PNG &nbsp;·&nbsp; JPG &nbsp;·&nbsp; JPEG</p>'+btn('browse',t('浏览文件','Browse files'),'primary')+'</div>'+
    '<div id="picks"></div></section>'+caution(user.mode);
  $('#files').onchange=e=>{addFiles([...e.target.files]);e.target.value=''};
  const drop=$('#drop');
  drop.ondragover=e=>{e.preventDefault();drop.classList.add('over')};
  drop.ondragleave=()=>drop.classList.remove('over');
  drop.ondrop=e=>{e.preventDefault();drop.classList.remove('over');addFiles([...e.dataTransfer.files])};
  picks();
}
function addFiles(list){
  const all=selected.concat(list);
  if(all.length>200)return notify(reason('limit'));
  if(all.some(f=>!/\.(png|jpe?g)$/i.test(f.name)))return notify(reason('format'));
  if(all.some(f=>!f.size||f.size>20971520)||all.reduce((n,f)=>n+f.size,0)>1073741824)return notify(reason('size'));
  selected=all; picks();
}
function picks(){
  urls.forEach(URL.revokeObjectURL);
  urls=[];
  $('#drop').classList.toggle('compact',selected.length>0);
  if(!selected.length){
    $('#picks').innerHTML='<div class="sample">'+icon('photo')+t('没有照片？','No photos yet?')+btn('sample',t('试用 3 张合成样图','Try 3 synthetic samples'),'link')+'</div>';
    return;
  }
  const total=selected.reduce((n,f)=>n+f.size,0);
  $('#picks').innerHTML='<div class="picked"><div class="line"><strong>'+count(selected.length)+' · '+size(total)+'</strong>'+btn('clear',t('清空','Clear'),'plain')+'</div>'+
    '<div class="thumbs">'+selected.map((f,i)=>{
      const url=URL.createObjectURL(f); urls.push(url);
      return '<div><img loading="lazy" alt="'+esc(f.name)+'" src="'+url+'"><button type="button" aria-label="'+esc(t('移除 ','Remove ')+f.name)+'" data-remove="'+i+'">'+icon('close')+'</button></div>'
    }).join('')+'</div><div class="end">'+btn('start',t('开始分析','Start analysis')+icon('arrow'),'primary')+'</div></div>';
}
function progressPage(){
  main.innerHTML='<section class="panel waiting"><div class="symbol">'+icon('logo')+'</div><h2 id="stage"></h2><progress></progress><p id="fraction"></p></section>';
}
function meter(title,n,total){
  $('#stage').textContent=title; $('progress').max=total; $('progress').value=n;
  $('#fraction').textContent=n+' / '+total;
}
async function start(){
  busy=true; show('progress');
  try{
    meter(t('正在上传','Uploading'),0,selected.length);
    const {id}=await api('jobs',{total:selected.length});
    for(const [i,f] of selected.entries()){
      await api('jobs/'+id+'/upload?name='+encodeURIComponent(f.name),f);
      meter(t('正在上传','Uploading'),i+1,selected.length);
    }
    selected=[]; busy=false; header(); await openJob(id);
  }catch(err){busy=false;if(user.name)show('new');throw err}
}
async function openJob(id){
  const current=screen;
  const data=await api('jobs/'+id);
  if(current!==screen)return;
  result=data;
  if(result.state==='done'){show('results');return}
  show('progress');
  meter(t('正在分析','Analyzing'),result.processed,result.total);
  poll=setTimeout(()=>openJob(id).catch(e=>{if(user.name)show('new');notify(reason(e.message))}),650);
}
const summary=job=>job.labels.length?job.labels.map(label).join(' · '):
  (job.skipped===job.total?t('无可分析照片','No usable photos'):t('未标出疑似区域','No candidates flagged'));
const photoUrl=p=>'/api/jobs/'+result.id+'/photo/'+p.id;
function resultsPage(){
  const j=result;
  main.innerHTML=intro(t('检测结果','Inspection results'),j.mode)+
    '<section class="panel"><div class="line summary"><div><p>'+date(j)+' &nbsp; / &nbsp; '+count(j.total)+' &nbsp; / &nbsp; '+size(j.size)+'</p>'+
    '<h2>'+summary(j)+'</h2><p>'+t('标注区域','Regions')+' '+j.photos.reduce((s,p)=>s+p.findings.length,0)+' &nbsp; · &nbsp; '+t('跳过或失败','Skipped or failed')+' '+j.skipped+'</p></div>'+
    '<div class="actions">'+btn('new',createText(),'secondary')+download(j)+'</div></div>'+
    '<div class="gallery">'+j.photos.map((p,i)=>'<button class="tile" data-photo="'+i+'">'+
      (['ok','blur'].includes(p.status)?'<img loading="lazy" src="'+photoUrl(p)+'" alt="">':'<div class="placeholder">'+icon('photo')+'</div>')+
      '<b>'+esc(p.name)+'</b>'+(p.status==='ok'?'<span class="chips">'+(p.findings.length?
        Object.entries(p.findings.reduce((m,f)=>(m[f.label]=(m[f.label]||0)+1,m),{})).map(([k,n])=>'<span class="chip '+k.toLowerCase()+'">'+label(k)+(n>1?' ×'+n:'')+'</span>').join(''):
        '<span class="chip none">'+t('未标出','None flagged')+'</span>')+'</span>':'<span class="skip">'+reason(p.status)+'</span>')+'</button>').join('')+'</div></section>'+caution(j.mode);
}
function viewer(i){
  focusIndex=i;
  const p=result.photos[i], rules=result.mode==='rules';
  const available=['ok','blur'].includes(p.status);
  modal.innerHTML='<div class="line"><strong>'+esc(p.name)+'</strong>'+btn('close',icon('close'),'plain')+'</div>'+
    (available?'<img class="large" src="'+photoUrl(p)+'" alt="'+esc(p.name)+'">':'')+
    (p.status!=='ok'?'<p>'+reason(p.status)+'</p>':p.findings.length?
    '<table><thead><tr><th>'+t('疑似缺陷','Candidate')+'</th><th>'+(rules?t('规则评分','Rule score'):t('模型置信度','Confidence'))+'</th><th>'+t('标注框宽 × 高','Box width × height')+'</th></tr></thead><tbody>'+
    p.findings.map((f,n)=>'<tr><td>'+(n+1)+'. '+label(f.label)+'</td><td>'+(rules?f.score.toFixed(2):(100*f.score).toFixed(1)+'%')+'</td><td>'+(f.box[2]-f.box[0])+' × '+(f.box[3]-f.box[1])+' px</td></tr>').join('')+
    '</tbody></table>':'<p>'+t('未标出疑似区域，请人工复核。','No candidates flagged. Review manually.')+'</p>')+
    '<div class="line"><div class="actions">'+btn('prev','‹','secondary')+(i+1)+' / '+result.total+btn('next','›','secondary')+'</div>'+
    (available?'<a class="button primary" download="Detecta-'+result.id.slice(0,8)+'-'+(i+1)+'.jpg" href="'+photoUrl(p)+'">'+icon('down')+t('下载图片','Download image')+'</a>':'')+'</div>';
  if(!modal.open)modal.showModal();
  modal.scrollTop=0;
}
function historyPage(){
  main.innerHTML=intro(historyText())+'<div class="line tools"><p>'+t('检测记录和标注图片将在 7 天后自动删除。','Inspections and annotated images are automatically removed after 7 days.')+'</p><div class="actions">'+
    '<select aria-label="'+t('筛选','Filter')+'"><option value="">'+t('全部类型','All types')+'</option>'+
    ['Crack','Spalling','Corrosion'].map(l=>'<option value="'+l+'">'+label(l)+'</option>').join('')+'</select>'+
    btn('sort',ascending?t('最早优先 ↑','Oldest ↑'):t('最新优先 ↓','Newest ↓'),'secondary')+'</div></div><div id="records"></div>';
  $('select').value=filter;
  $('select').onchange=e=>{filter=e.target.value;records()};
  records();
}
function records(){
  if(logs===null){$('#records').innerHTML='<div class="panel empty" aria-busy="true"><p>'+t('正在加载记录…','Loading inspections…')+'</p></div>';return}
  if(logs===false){$('#records').innerHTML='<div class="panel empty">'+icon('info')+'<p>'+t('无法加载记录，请检查网络后重试。','Could not load inspections. Check your connection and retry.')+'</p>'+btn('history',t('重试','Retry'),'primary')+'</div>';return}
  const list=logs.filter(j=>!filter||j.labels.includes(filter));
  if(ascending)list.reverse();
  $('#records').innerHTML=list.map(j=>'<div class="record"><div><strong>'+date(j)+'</strong><p>'+count(j.total)+' · '+size(j.size)+'</p></div>'+
    '<div>'+(j.state!=='done'?'<strong>'+t('分析中','Analyzing')+'</strong>':j.labels.length?
      '<div class="chips">'+j.labels.map(l=>'<span class="chip '+l.toLowerCase()+'">'+label(l)+'</span>').join('')+'</div>':'<strong>'+summary(j)+'</strong>')+
      (modeName(j.mode)?'<p>'+modeName(j.mode)+'</p>':'')+'</div>'+
    '<div class="actions">'+btn('job-'+j.id,t('查看详情','View details')+icon('arrow'),'soft')+(j.state==='done'?download(j,'secondary'):'')+
    '<button type="button" data-act="del-'+j.id+'" class="secondary danger" aria-label="'+t('删除记录','Delete inspection')+'">'+icon('trash')+t('删除','Delete')+'</button></div></div>').join('')||
    '<div class="panel empty">'+icon('clock')+'<p>'+t('暂无符合条件的记录','No matching inspections')+'</p>'+btn('new',createText(),'primary')+'</div>';
}
document.addEventListener('click',async e=>{
  const link=e.target.closest('a[download]');
  if(link){
    e.preventDefault();
    if(link.ariaBusy==='true')return;
    link.ariaBusy='true';
    // Show progress on the button itself: generating → downloaded → back to normal.
    const label=link.innerHTML;let ok=false;
    link.innerHTML='<span class="spinner" aria-hidden="true"></span>'+t('正在生成…','Preparing…');
    try{
      const response=await fetch(link.href);
      if(response.status===401)reset();
      if(!response.ok)throw new Error((await response.json()).error);
      const file=document.createElement('a');
      file.href=URL.createObjectURL(await response.blob());
      file.download=link.download||response.headers.get('content-disposition')?.split('"')[1]||'inspection.pdf';
      file.click();
      setTimeout(()=>URL.revokeObjectURL(file.href),60000);
      ok=true;
    }catch(err){notify(reason(err.message))}
    link.ariaBusy='false';
    const report=link.href.match(/jobs\/([^/]+)\/report$/);
    if(ok&&report){downloaded.add(report[1]);link.classList.add('done');link.innerHTML=icon('check')+t('已下载','Downloaded')}
    else link.innerHTML=label;
    return;
  }
  const b=e.target.closest('button');
  if(!b||busy)return;
  const a=b.dataset.act;
  $('#notice').hidden=true;
  try{
    if(b.dataset.remove!==undefined){selected.splice(Number(b.dataset.remove),1);picks()}
    if(b.dataset.photo!==undefined)viewer(Number(b.dataset.photo));
    if(a==='language'){
      const entries=screen==='auth'?Object.fromEntries(new FormData($('form'))):null;
      en=!en;localStorage.setItem('lang',en?'en':'zh');
      if(screen==='progress'){header();return}
      show(screen);
      if(entries)for(const [k,v] of Object.entries(entries))$('form').elements[k].value=v;
    }
    if(a==='logout'){await api('logout',{});reset()}
    if(a==='loginTab'||a==='registerTab'){signup=a==='registerTab';authPage()}
    if(a==='new')show('new');
    if(a==='browse')$('#files').click();
    if(a==='sample'){
      b.disabled=true;
      const files=await Promise.all(['crack','spalling','corrosion'].map(async name=>{
        const r=await fetch('/'+name+'.jpg');
        return new File([await r.blob()],'sample-'+name+'.jpg',{type:'image/jpeg'});
      }));
      if(b.isConnected)addFiles(files);
    }
    if(a==='clear'){selected=[];picks()}
    if(a==='start')await start();
    if(a==='history'){
      logs=null;filter='';show('history');
      try{logs=await api('jobs')}catch(err){logs=false;if(!user.name)return}
      if(screen==='history')records();
    }
    if(a==='peek'){
      const input=b.previousElementSibling, visible=input.type==='password';
      input.type=visible?'text':'password';
      b.setAttribute('aria-pressed',visible);
      b.ariaLabel=visible?t('隐藏密码','Hide password'):t('显示密码','Show password');
      b.innerHTML=icon(visible?'eyeOff':'eye');
    }
    if(a==='sort'){ascending=!ascending;historyPage()}
    if(a?.startsWith('job-'))await openJob(a.slice(4));
    if(a?.startsWith('del-')){
      const id=a.slice(4);
      if(!confirm(t('删除这条检测记录及其所有照片？此操作无法撤销。','Delete this inspection and all its photos? This cannot be undone.')))return;
      b.disabled=true;
      await api('jobs/'+id+'/delete',{});
      logs=logs.filter(j=>j.id!==id);
      records();
    }
    if(a==='close')modal.close();
    if(a==='prev'||a==='next')viewer((focusIndex+result.total+(a==='prev'?-1:1))%result.total);
  }catch(err){notify(reason(err.message));b.disabled=false}
});
modal.onkeydown=e=>{
  if(e.key==='ArrowRight'||e.key==='ArrowLeft')viewer((focusIndex+result.total+(e.key==='ArrowLeft'?-1:1))%result.total)
};
for(const name of ['dragover','drop'])document.addEventListener(name,e=>e.preventDefault());
api('me').then(me=>{user=me;show(me.name?'new':'auth')}).catch(()=>{show('auth');notify(reason('server'))});
