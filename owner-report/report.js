'use strict';
const byId=id=>document.getElementById(id);
if(location.hash)history.replaceState(null,'',location.pathname+location.search);
const number=new Intl.NumberFormat('ru-RU');
const stamp=new Intl.DateTimeFormat('ru-RU',{timeZone:'Europe/Moscow',day:'2-digit',month:'2-digit',year:'numeric',hour:'2-digit',minute:'2-digit'});
const date=s=>s.split('-').reverse().join('.');
const make=(tag,cls,value)=>{const e=document.createElement(tag);if(cls)e.className=cls;if(value!==undefined)e.textContent=value;return e};
let report=null,matched=[],limit=30,loading=false;
function photoFor(r){
 const box=make('div','photo');const urls=r.photos;
 const missing=()=>box.replaceChildren(make('span','missing','Нет фото'));
 if(!urls.length){missing();return box}
 const img=new Image();img.loading='lazy';img.decoding='async';img.alt=r.title;let pos=0;
 img.onerror=()=>{pos++;if(pos<urls.length)img.src=urls[pos];else missing()};
 box.append(img);img.src=urls[0];return box;
}
function render(){
 const text=byId('search').value.trim().toLocaleLowerCase('ru'),brand=byId('brand').value;
 const selected=report.daily_views.find(day=>day.date===byId('day').value);
 let products=report.products;
 if(selected){
  products=products.filter(row=>Object.hasOwn(selected.by_sku,row.sku))
   .map(row=>({...row,views:selected.by_sku[row.sku]}))
   .sort((a,b)=>b.views-a.views||a.title.localeCompare(b.title,'ru'));
  products.forEach((row,index)=>row.rank=index+1);
 }
 byId('day-total').textContent='Всего просмотров: '+number.format(selected?.views??report.total);
 byId('empty').textContent=selected?.views===0?'В этот день просмотров не было.':'Товары не найдены.';
 byId('daily-chart').querySelectorAll('[data-day]').forEach(bar=>{
  bar.classList.toggle('selected',bar.dataset.day===selected?.date);
 });
 matched=products.filter(r=>(!brand||r.brand===brand)&&(!text||[r.title,r.sku,r.brand].join(' ').toLocaleLowerCase('ru').includes(text)));
 const fragment=document.createDocumentFragment();
 for(const r of matched.slice(0,limit)){
  const row=make('li'),info=make('div','info'),link=make('a','',r.title);link.href=r.path;link.target='_blank';link.rel='noopener noreferrer';
  info.append(link,make('small','',[r.brand,r.sku==='Не указан'?'':r.sku].filter(Boolean).join(' · ')));
  row.append(make('span','rank',String(r.rank)),photoFor(r),info,make('strong','count',number.format(r.views)));fragment.append(row);
 }
 byId('products').replaceChildren(fragment);byId('results').textContent='Товаров: '+number.format(matched.length);byId('more').hidden=matched.length<=limit;byId('empty').hidden=matched.length>0;
}
function chooseDay(day){
 byId('day').value=day;
 byId('daily-rows').closest('details').open=false;
 limit=30;
 render();
 byId('ranking-period').scrollIntoView({block:'start'});
}
function renderDaily(days){
 const picker=byId('day');
 const previous=picker.value;
 const available=days.filter(day=>day.by_sku).reverse();
 picker.replaceChildren(new Option('За всё время',''),...available.map(day=>new Option(date(day.date),day.date)));
 if(available.some(day=>day.date===previous))picker.value=previous;
 const section=byId('daily');
 section.hidden=!days?.length;
 if(section.hidden)return;
 const graph=document.createDocumentFragment(),rows=document.createDocumentFragment();
 const peak=Math.max(1,...days.map(day=>day.views??0));
 const step=720/days.length;
 days.forEach(({date:day,views,by_sku},i)=>{
  const missing=views===null;
  const height=missing?130:Math.max(1,views/peak*125);
  const bar=document.createElementNS('http://www.w3.org/2000/svg','rect');
  const label=missing?'Нет данных':number.format(views);
  for(const [name,value] of Object.entries({x:i*step,y:130-height,width:missing?step:step*0.8,height,fill:missing?'#e6ebf0':'#205e9a'}))bar.setAttribute(name,value);
  const title=document.createElementNS(bar.namespaceURI,'title');
  title.textContent=date(day)+' — '+label;bar.append(title);graph.append(bar);
  const row=make('tr'),cell=make('td','',date(day));
  if(by_sku){
   bar.dataset.day=day;
   const button=make('button','',date(day));
   button.type='button';
   cell.replaceChildren(button);
   row.className='available';
   row.onclick=()=>chooseDay(day);
  }
  row.append(cell,make('td','',label));rows.prepend(row);
 });
 byId('daily-chart').replaceChildren(graph);
 byId('daily-rows').replaceChildren(rows);
 byId('daily-axis').replaceChildren(make('span','',date(days[0].date)),make('span','',date(days.at(-1).date)));
}
byId('daily-chart').onclick=event=>{
 const bounds=event.currentTarget.getBoundingClientRect();
 const index=Math.floor((event.clientX-bounds.left)/bounds.width*report.daily_views.length);
 const day=report.daily_views[index];
 if(day?.by_sku)chooseDay(day.date);
};
const factories=new URLSearchParams(location.search).has('factories');
if(factories){
 document.title='Контакты фабрик · МНЕ2';
 document.querySelector('#login h1').textContent='Контакты фабрик';
 byId('state').textContent='Загружаем контакты…';
 byId('switchView').href='./';
 byId('switchView').textContent='Статистика';
}
function showContacts(){
 const q=byId('lookup').value.trim().toLowerCase().replace(/[ ()-]/g,'');
 const cards=byId('cards');
 cards.replaceChildren();
 for(const [name,email,phone,wa,url] of report){
  if(![name,email,phone,url].join(' ').toLowerCase().replace(/[ ()-]/g,'').includes(q))continue;
  const card=document.createElement('article');
  const title=document.createElement('h2');
  title.textContent=name;
  card.append(title);
  function link(label,href){
   const a=document.createElement('a');
   a.textContent=label;a.href=href;
   if(href.startsWith('https:')){a.target='_blank';a.rel='noopener noreferrer'}
   card.append(a);
  }
  if(email)link(email,'mailto:'+email);
  if(phone)link(phone,'tel:'+phone);
  if(wa)link('WhatsApp','https://wa.me/'+phone.slice(1));
  link(email?'Сайт компании ↗':'Представители и дилеры ↗',url);
  cards.append(card);
 }
 byId('found').textContent=cards.childElementCount?'Найдено карточек — '+cards.childElementCount+' из '+report.length:'Совпадений нет. Попробуйте другое название.';
}
byId('lookup').oninput=showContacts;
function lockReport(){
 byId('ownerNav').hidden=true;
 byId('directory').hidden=true;
 byId('cards').replaceChildren();
 report=null;
 matched=[];
 limit=30;
 byId('report').hidden=true;
 byId('login').hidden=false;
 byId('password').value='';
 byId('products').replaceChildren();
 byId('daily-rows').replaceChildren();
 byId('daily-chart').replaceChildren();
}
async function refresh(action='report'){
 if(loading)return;
 loading=true;
 byId('logout').disabled=true;
 const state=byId('state');
 const body=new URLSearchParams({action,view:factories?'factories':'report'});
 if(action==='login')body.set('password',byId('password').value);
 try{
  const res=await fetch('./',{method:'POST',body,credentials:'same-origin',cache:'no-store',referrerPolicy:'no-referrer'});
  if(res.status===401||res.status===403){
   lockReport();
   state.hidden=action!=='login';
   state.textContent='Неверный пароль. Попробуйте ещё раз.';
   return;
  }
  if(!res.ok)throw new Error('Не удалось загрузить данные. Попробуйте ещё раз.');
  if(action==='logout'){
   lockReport();location.replace(location.pathname+location.search);
   return;
  }
  const next=await res.json();
  byId('password').value='';
  byId('login').hidden=true;
  byId('ownerNav').hidden=false;
  if(factories){
   report=next.sort((a,b)=>a[0].localeCompare(b[0],'en'));
   showContacts();byId('directory').hidden=false;state.hidden=true;return;
  }
  if(report&&report.updated_at===next.updated_at){byId('state').hidden=true;return}
  report=next;const brand=byId('brand'),selected=brand.value;
  brand.replaceChildren(new Option('Все производители',''),...Array.from(new Set(report.products.map(r=>r.brand).filter(Boolean))).sort((a,b)=>a.localeCompare(b,'ru')).map(v=>new Option(v,v)));
  brand.value=Array.from(brand.options).some(o=>o.value===selected)?selected:'';
  byId('total').textContent=number.format(report.total);byId('active').textContent=number.format(report.active);
  byId('period').textContent='За весь доступный период: '+date(report.start)+' — '+date(report.through);
  byId('stamp').textContent='Обновлено '+stamp.format(new Date(report.updated_at))+' МСК';
  renderDaily(report.daily_views);render();byId('report').hidden=false;byId('state').hidden=true;
 }catch(error){byId('state').textContent=error.message;byId('state').hidden=false}
 finally{loading=false;byId('logout').disabled=false}
}
for(const [id,event] of [['search','input'],['brand','change'],['day','change']])byId(id).addEventListener(event,()=>{limit=30;render()});
byId('more').onclick=()=>{limit+=30;render()};
byId('login').onsubmit=event=>{
 event.preventDefault();
 refresh('login');
};
byId('logout').onclick=()=>refresh('logout');
refresh();
setInterval(()=>{if(report&&!document.hidden)refresh()},300000);
document.addEventListener('visibilitychange',()=>{if(report&&!document.hidden)refresh()});
window.addEventListener('pageshow',event=>{if(event.persisted)location.reload()});
