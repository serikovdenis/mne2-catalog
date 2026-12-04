// The catalog filters, product picker and specification tables share these values.
const productFacetCache = new WeakMap();
function pickerAttributes(p){
 if (productFacetCache.has(p)) return productFacetCache.get(p);
 const t=[p.title,p.description,JSON.stringify(p.specifications||{})].join(' ').replace(/<[^>]*>/g,' ').toLowerCase();
 let drawer=typeof p.sliding_table==='boolean'?(p.sliding_table?'yes':'no'):'';
 if(!drawer){if(/без выдвиж|невыдвиж|неподвижн[а-яё]* (?:рабоч[а-яё]* )?стол|стационарн[а-яё]* (?:рабоч[а-яё]* )?стол/.test(t))drawer='no';
 else if(/выдвижн/.test(t)&&!/выдвижн[а-яё]* механизм/.test(t))drawer='yes';}
 let stations=String(p.stations||'');
 if(!stations){if(/двух(?:станцион|позицион|стол)|два (?:рабочих )?стола|две рабочие позиции/.test(t))stations='2';else if(/одно(?:станцион|позицион|стол)|один рабочий стол/.test(t))stations='1';}
 const m=String(p.size_cm||'').match(/^(\d+(?:[.,]\d+)?)\s*[xх×*]\s*(\d+(?:[.,]\d+)?)$/i);
 const size=m?m.slice(1).map(n=>Number(n.replace(',','.'))).sort((a,b)=>b-a).join('×'):'';
 let drive=p.drive&&p.drive!=='Не указан'?p.drive:'';
 if(!drive){const explicit=[['Пневматический',/пневматическ/],['Гидравлический',/гидравлическ/],['Ручной',/ручн[а-яё]*\s+(?:термо)?пресс|(?:термо)?пресс\s+ручн[а-яё]*/]].filter(([,pattern])=>pattern.test(t));if(explicit.length===1)drive=explicit[0][0];}
 const nonPress=['continuous_belt_fusing','powder_shaker_dryer','automatic_film_cutter','rhinestone_shaking_machine'].includes(p.equipment_type);
 if(p.press_construction==='open_heating_plate'||nonPress){drive='';drawer='';stations='';}
 if(p.integrated_work_table===false){drawer='';stations='';}
 let width=Number(p.width_mm)||0;
 if(!width){
   const source=Object.entries(p.specifications||{}).map(([k,v])=>k+': '+v).join('\n')+'\n'+String(p.description||'');
   const explicit=source.match(/(?:^|[\n.•])\s*(?:Рабочая ширина переноса|Рабочая ширина|Максимальная ширина печати|Ширина печати)\s*[:—]\s*(\d+(?:[.,]\d+)?)(?:\s*[xх×]\s*\d+(?:[.,]\d+)?)?\s*(мм|см)(?![а-я])/i);
   if(explicit) width=Math.round(Number(explicit[1].replace(',','.'))*(explicit[2].toLowerCase()==='см'?10:1));
   else if(size) width=Math.round(Number(size.split('×')[0])*10);
 }
 const attributes={equipment:p.equipment_type||'',thermoplates:p.thermoplate_count>0?String(p.thermoplate_count):'',layout:['same_side','opposite_sides','lateral_shuttle'].includes(p.table_layout)?p.table_layout:'',construction:p.category==='flat'?(['open_heating_plate','portable_thermoplate'].includes(p.press_construction)?p.press_construction:'press'):'',head:!nonPress&&!['open_heating_plate','portable_thermoplate'].includes(p.press_construction)&&['linear','swing','fixed'].includes(p.head_movement)?p.head_movement:'',category:p.category,brand:p.brand||'',laminate:p.laminate_mode||'',width:width?String(width):'',drive,drawer,stations,size};
 productFacetCache.set(p,attributes);
 return attributes;
}

const facetLabels = {
  equipment: ['Тип оборудования', {continuous_belt_fusing:'Проходная машина термосклеивания',powder_shaker_dryer:'DTF-шейкер с сушкой',automatic_film_cutter:'Автоматический резчик плёнки',rhinestone_shaking_machine:'Машина для выкладки страз'}],
  construction: ['Конструкция оборудования',{press:'Термопресс с прижимом',open_heating_plate:'Открытая нагревательная плита',portable_thermoplate:'Переносная термоплита'}],
  drive:['Тип привода'], stations:['Количество рабочих позиций'], thermoplates:['Количество термоплит'],
  layout:['Расположение столов',{same_side:'Выход на одну сторону',opposite_sides:'Выход в разные стороны',lateral_shuttle:'Столы перемещаются влево-вправо'}],
  drawer:['Выдвижной стол',{yes:'Да',no:'Нет'}],
  head:['Перемещение термоплиты',{linear:'Линейно перемещаемая',swing:'Поворотная',fixed:'Без бокового перемещения'}],
  laminate:['Режим ламинирования']
};
const specAliases = {
  'Рабочее поле':['Размер рабочей зоны','Размер нагревательной плиты','Размер плиты','Рабочая плита','Нагревательная плита','Плита'],
  'Тип привода':['Привод'],
  'Количество рабочих позиций':['Количество рабочих станций','Количество рабочих столов','Рабочих столов','Рабочие столы'],
  'Таймер':['Время','Диапазон времени','Выдержка'],
  'Рабочая температура':['Температура','Диапазон температуры','Температурный диапазон'],
  'Электропитание':['Питание','Напряжение'],
  'Масса':['Вес'], 'Масса нетто':['Вес нетто'], 'Масса брутто':['Вес брутто','Вес в упаковке'],
  'Габариты оборудования':['Размеры оборудования','Размеры машины','Размер машины'],
  'Габариты упаковки':['Размер упаковки','Габариты в упаковке'],
  'Модель':['Модель производителя']
};
const specKeys = new Map(Object.entries(specAliases).flatMap(([key,values])=>[key,...values].map(alias=>[alias.toLowerCase(),key])));
function specValue(value) {
  return String(value??'').trim().replace(/\.$/,'').replace(/(\d)\s*[xх×*]\s*(?=\d)/gi,'$1×')
    .replace(/(\d)\.(?=\d)/g,'$1,').replace(/(\d)\s*[-–]\s*(?=\d)/g,'$1–')
    .replace(/\s*°\s*[CС]/gi,' °C').replace(/(\d)\s*(?:секунд[а-я]*|sec|s)(?=$|\s|[.,;)])/gi,'$1 с');
}
function equivalentSpec(value) {
  return value.toLowerCase().replace(/ё/g,'е').replace(/[^\p{L}\p{N}×,]/gu,'');
}
function fieldSize(value) {
  const m=value.match(/^(\d+(?:,\d+)?)×(\d+(?:,\d+)?)\s*(мм|см)(?:\s|$|[/(])/i);
  return m ? m.slice(1,3).map(n=>Number(n.replace(',','.'))*(m[3]==='см'?10:1)).sort((a,b)=>a-b).join('x') : '';
}
function catalogProductContent(p) {
  const attrs=pickerAttributes(p), specs=new Map(), prose=[], seen=new Set();
  const article=String(p.sku||'').toLowerCase();
  function add(key,raw) {
    let value=specValue(raw);
    if (!value || /^не указан[аоы]?$/i.test(value)) return;
    if (key==='Упаковка' && /^\d+(?:,\d+)?×/.test(value)) key='Габариты упаковки';
    key=specKeys.get(key.toLowerCase())||key;
    if (/^(Модель|Артикул(?: производителя)?)$/.test(key) && equivalentSpec(value)===equivalentSpec(article)) return;
    if (/^(Бренд|Производитель)$/.test(key)) {
      const brands=String(p.brand||'').toLowerCase().split(/\s*\/\s*/);
      if (brands.includes(value.toLowerCase()) || (brands.includes('otter') && /^otter(?:pro|ultra)$/i.test(value) && p.title.toLowerCase().includes(value.toLowerCase()))) return;
    }
    if(key==='Рабочее поле' && p.category==='mug' && /^\d+(?:,\d+)?\s*oz$/i.test(value)) key='Объём кружки';
    const list=specs.get(key)||[];
    if(key==='Электропитание' && list.length){
      if(list.some(v=>v.startsWith(value+' ')||v.startsWith(value+',')))return;
      for(let i=list.length-1;i>=0;i--) if(value.startsWith(list[i]+' ')||value.startsWith(list[i]+',')) list.splice(i,1);
    }
    if(key==='Тип привода' && list.length && value.toLowerCase().startsWith(list[0].toLowerCase()+',')){
      add('Принцип работы',value.slice(value.indexOf(',')+1).trim());return;
    }
    // These T2B editions have verified net/gross weights in their structured fields.
    // https://www.eqdigital.com.ar/calandras/ and https://www.atrium.com.pl/kalander-artemis-ht-1220p-1720p/
    const supersededMass={
      'HT-1220P-T2B':{'Масса нетто':['390 кг','630 кг'],'Масса брутто':['480 кг','730 кг']},
      'HT-1720P-T2B':{'Масса нетто':['430 кг','820 кг'],'Масса брутто':['520 кг','860 кг']}
    }[p.sku]?.[key];
    if(supersededMass && list[0]===supersededMass[0] && value===supersededMass[1]) return;
    if((key==='Масса нетто'||key==='Масса брутто') && list.length && !list.includes(value)){
      const a=list[0], b=value;
      specs.set(key,[a+' (учётные данные каталога), '+b+' (техническое описание производителя) — требуется уточнение']);return;
    }
    if (key==='Рабочее поле' && fieldSize(value) && list.some(v=>fieldSize(v)===fieldSize(value))) return;
    if(key==='Рабочее поле' && list.length===1 && /^(?:[\d,]+×[\d,]+\s*\/\s*)+[\d,]+×[\d,]+ см$/.test(value) && value.split(/\s*\/\s*/)[0]+' см'===list[0]) list.length=0;
    if (!list.some(v=>equivalentSpec(v)===equivalentSpec(value))) list.push(value);
    specs.set(key,list);
  }
  if (attrs.size) add('Рабочее поле',attrs.size+' см');
  for (const [field,[label,options]] of Object.entries(facetLabels)) {
    if (attrs[field]) add(label,options?.[attrs[field]]||attrs[field]);
  }
  if(p.automatic===true) add('Автоматический режим','Да');
  if(p.wide===true) add('Широкоформатная модель','Да');
  if(p.net_weight_kg>0) add('Масса нетто',p.net_weight_kg+' кг');
  if(p.gross_weight_kg>0) add('Масса брутто',p.gross_weight_kg+' кг');
  for(const [key,value] of Object.entries(p.specifications||{})) add(key,value);
  const raw=String(p.description||'').replace(/<\s*br\s*\/?\s*>|<\/(p|div|li|h[1-6])>/gi,'\n').replace(/<[^>]+>/g,'')
    .replace(/&nbsp;/g,' ').replace(/&amp;/g,'&').replace(/&quot;/g,'"').replace(/&#39;/g,"'");
  let narrative=raw.replace(/(\d+\s*А)\s+(Температура:)/gi,'$1\n$2');
  narrative=narrative.replace(/Толщина (\d+ мм), термостойкость (до \d+ °C)\.\s*Максимальный размер цельного листа ([\d×хx]+ см)\.\s*/i,(_,thickness,heat,size)=>{
    add('Толщина',thickness);add('Термостойкость',heat);add('Максимальный размер листа',size);return '';
  }).replace(/\s*Цвет по этикетке — ([^.\n]+)\./gi,(_,v)=>{add('Цвет',v);return '';});
  for (const line of narrative.split(/\r?\n/)) {
    const trimmed=line.trim(), plain=trimmed.replace(/^[•▪]\s*/,'').trim();
    if (!plain) { if(prose.length && prose.at(-1)!=='') prose.push(''); continue; }
    if (/^(?:(?:основные |технические )?характеристики|техническое описание|технические параметры)\s*[:.]?$/i.test(plain)) continue;
    const technical = plain.match(/^([^:]{1,75}):\s+(.+)$/);
    if(technical && !/^(?:https?$|это |термопресс предназначен|перемотчик для |🔎|например|важно|при выборе|обратите внимание)/i.test(technical[1]) && !/[.!?]/.test(technical[1])) {
      const [,key,value]=technical;
      const weights=/^([\d.,]+)\s*\/\s*([\d.,]+)\s*кг\.?$/i.exec(value);
      const stations=/^(\d+);\s*нагревательных плит:\s*(\d+)\.?$/i.exec(value);
      if (/^(масса|вес) нетто\s*\/\s*брутто$/i.test(key) && weights) {
        add('Масса нетто',weights[1]+' кг');add('Масса брутто',weights[2]+' кг');
      } else if (/^рабочих столов$/i.test(key)&&stations) {
        add('Количество рабочих позиций',stations[1]);add('Количество термоплит',stations[2]);
      } else add(key,value);
      continue;
    }
    // Some printer records use a dash and put both facts on a single line.
    if (/^(Печатающие головки|Ширина печати)\s+—\s+/i.test(plain)) {
      const pieces=plain.split(/\.\s+(?=Ширина печати\s+—)/i);
      for (const piece of pieces) { const i=piece.indexOf('—');add(piece.slice(0,i).trim(),piece.slice(i+1)); }
      continue;
    }
    const fingerprint=equivalentSpec(plain);
    if(!seen.has(fingerprint)) { prose.push(trimmed);seen.add(fingerprint); }
  }
  if (specs.has('Исполнение')) {
    const sizes=[...(specs.get('Рабочее поле')||[]),...(specs.get('Объём кружки')||[])];
    const others=specs.get('Исполнение').filter(v=>!sizes.some(s=>s===v || (fieldSize(v)&&fieldSize(s)===fieldSize(v))));
    if(others.length) specs.set('Исполнение',others);else specs.delete('Исполнение');
  }
  if(specs.has('Совместимость') && specs.get('Совместимость').join()===specs.get('Совместимость по данным BestSub')?.join()) specs.delete('Совместимость по данным BestSub');
  if (p.model && !specs.has('Модель')) add('Модель',p.model);
  if (p.print_heads && !(specs.get('Печатающие головки')||[]).some(v=>new RegExp('^'+p.print_heads+'\\s*[×xх]').test(v))) add('Количество печатающих головок',p.print_heads);
  // Width in the range filter denotes the longer side for platens. For other
  // equipment it may mean transfer width, roller width, or rated format.
  if (Number(attrs.width)>0) {
    const width=Number(attrs.width);
    const withWidth=Array.from(specs.entries()).some(([key,vs])=>vs.some(v=>{
      if(key==='Рабочее поле') return fieldSize(v).split('x').includes(String(width));
      const m=v.match(/^(\d+(?:,\d+)?)\s*(мм|см)(?:\s|$|[/(])/i);
      return /ширина|ширину/i.test(key) && m && Math.abs(Number(m[1].replace(',','.'))*(m[2]==='см'?10:1)-width)<0.001;
    }));
    if(!withWidth) add('Ширина / сторона плиты',width/10+' см');
  }
  const headModels=Array.from(raw.matchAll(/^(Epson [a-z0-9-]+)\s+—\s+[\d ]+₽/gim),m=>m[1]);
  if(headModels.length) add('Модели головок',headModels.join(', '));
  if(!specs.size && /масляный каландр/i.test(raw)) add('Среда нагрева','Масло');
  if(!specs.size || ['transfer-media','print-inks','print-chem'].includes(p.category)){
    const unit=raw.match(/(?:цена\s+(?:[\d\s]+₽\s*—\s*)?за\s+(?:1\s+)?)(кг|рулон|бутылку|комплект|шт\.?)/i);
    if(unit) add('Единица продажи',({'бутылку':'бутылка','шт.':'штука','шт':'штука'})[unit[1]]||unit[1]);
    const technology=p.title.match(/(?:DTF|DTG|УФ|сублимаци[а-яё]*)/i);
    if(technology) add('Технология',/^сублимаци/i.test(technology[0])?'Сублимация':technology[0].toUpperCase());
  }
  // Drop empty source headings left when their entire list moved into the table.
  for(let i=prose.length-1;i>=0;i--){
    if(/:$/.test(prose[i]) && !prose.slice(i+1).find(line=>line)?.match(/^[•▪]| — /)) prose.splice(i,1);
  }
  const priority=['Тип оборудования','Конструкция оборудования','Модель','Исполнение','Рабочее поле','Тип привода','Количество рабочих позиций','Количество термоплит','Расположение столов','Выдвижной стол','Перемещение термоплиты','Автоматический режим','Рабочая ширина переноса','Ширина нагревательного вала','Диаметр нагревательного вала','Ширина печати','Мощность','Электропитание','Рабочая температура','Таймер'];
  const order=k=>priority.includes(k)?priority.indexOf(k):priority.length;
  const pairs=Array.from(specs).sort(([a],[b])=>order(a)-order(b)).map(([k,vs])=>[k,vs.join(' / ')]);
  return {description:prose.join('\n').replace(/\n{3,}/g,'\n\n').trim(),specifications:Object.fromEntries(pairs)};
}
function catalogContentHtml(p) {
  const content=catalogProductContent(p);
  const rows=Object.entries(content.specifications).map(([k,v])=>'<dt>'+esc(k)+'</dt><dd>'+esc(v)+'</dd>').join('');
  return (content.description?'<div class="fullDescription"><h3>Описание</h3><p>'+esc(content.description)+'</p></div>':'')+
    (rows?'<section class="catalogProductSpecs"><h3>Технические характеристики</h3><dl>'+rows+'</dl></section>':'');
}
if(typeof module!=='undefined' && module.exports) module.exports={catalogProductContent,pickerAttributes};
