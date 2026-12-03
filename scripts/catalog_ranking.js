const catalogNameOrder=new Intl.Collator('ru',{numeric:true});
let catalogViews=JSON.parse(document.getElementById('catalogViewsSnapshot').textContent);
function availabilityRank(product){
 if(product.stock_moscow===true)return 0;
 return isInTransitToMoscow(product)?1:2;
}
function compareCatalogProducts(a,b,sort){
 const priority=availabilityRank(a)-availabilityRank(b);
 if(priority)return priority;
 let chosen=0;
 if(sort==='priceUp')chosen=(a.price_rub||Infinity)-(b.price_rub||Infinity);
 else if(sort==='priceDown')chosen=(b.price_rub||-1)-(a.price_rub||-1);
 else if(sort==='brand')chosen=catalogNameOrder.compare(a.brand||'',b.brand||'');
 else if(sort==='name')chosen=catalogNameOrder.compare(a.title,b.title);
 return chosen || (catalogViews[b.sku]||0)-(catalogViews[a.sku]||0) || catalogNameOrder.compare(a.title,b.title) || catalogNameOrder.compare(a.sku,b.sku);
}
async function refreshCatalogViews(){
 try{
  const response=await fetch('/catalog/data/popularity.json',{cache:'no-cache'});
  if(!response.ok)return;
  const stats=await response.json();
  if(!stats.views || typeof stats.views!=='object' || Array.isArray(stats.views) ||
     !Object.values(stats.views).every(n=>Number.isSafeInteger(n)&&n>=0))return;
  catalogViews=stats.views;
  if(items.length)showProducts();
 }catch{ /* The embedded ranking remains available offline. */ }
}
