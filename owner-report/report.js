'use strict';
const byId=id=>document.getElementById(id);
window.addEventListener('hashchange',()=>location.reload());
const key=new URLSearchParams(location.hash.slice(1)).get('key')||'';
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
 matched=report.products.filter(r=>(!brand||r.brand===brand)&&(!text||[r.title,r.sku,r.brand].join(' ').toLocaleLowerCase('ru').includes(text)));
 const fragment=document.createDocumentFragment();
 for(const r of matched.slice(0,limit)){
  const row=make('li'),info=make('div','info'),link=make('a','',r.title);link.href=r.path;link.target='_blank';link.rel='noopener noreferrer';
  info.append(link,make('small','',[r.brand,r.sku==='Не указан'?'':r.sku].filter(Boolean).join(' · ')));
  row.append(make('span','rank',String(r.rank)),photoFor(r),info,make('strong','count',number.format(r.views)));fragment.append(row);
 }
 byId('products').replaceChildren(fragment);byId('results').textContent='Товаров: '+number.format(matched.length);byId('more').hidden=matched.length<=limit;byId('empty').hidden=matched.length>0;
}
async function refresh(){
 if(loading||!key)return;
 loading=true;
 try{
  const res=await fetch('./',{method:'POST',body:new URLSearchParams({key}),credentials:'omit',cache:'no-store',referrerPolicy:'no-referrer'});
  if(!res.ok)throw new Error(res.status===403?'Личная ссылка недействительна.':'Не удалось обновить статистику.');
  const next=await res.json();
  if(report&&report.updated_at===next.updated_at){byId('state').hidden=true;return}
  report=next;const brand=byId('brand'),selected=brand.value;
  brand.replaceChildren(new Option('Все производители',''),...Array.from(new Set(report.products.map(r=>r.brand).filter(Boolean))).sort((a,b)=>a.localeCompare(b,'ru')).map(v=>new Option(v,v)));
  brand.value=Array.from(brand.options).some(o=>o.value===selected)?selected:'';
  byId('total').textContent=number.format(report.total);byId('active').textContent=number.format(report.active);
  byId('period').textContent='За весь доступный период: '+date(report.start)+' — '+date(report.through);
  byId('stamp').textContent='Обновлено '+stamp.format(new Date(report.updated_at))+' МСК';
  render();byId('report').hidden=false;byId('state').hidden=true;
 }catch(error){byId('state').textContent=error.message;byId('state').hidden=false}
 finally{loading=false}
}
for(const [id,event] of [['search','input'],['brand','change']])byId(id).addEventListener(event,()=>{limit=30;render()});
byId('more').onclick=()=>{limit+=30;render()};
if(key){byId('state').textContent='Загружаем статистику…';refresh();setInterval(()=>{if(!document.hidden)refresh()},300000);document.addEventListener('visibilitychange',()=>{if(!document.hidden)refresh()})}
