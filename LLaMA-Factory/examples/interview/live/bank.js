let state, submitted=[];
const storageKey=()=>'bank-materials-v1-'+$('company').value;
function lock(on){for(const id of ['company','submit','reset'])$(id).disabled=on}
function fillExample(){
  const type=$('type').value, doc=state.documents[type];
  $('owner').value=state.customer.name;
  $('num').value=state.customer.id+'-'+type.toUpperCase()+'-'+String(submitted.length+2).padStart(2,'0');
  $('fieldLabel').textContent=doc.label;$('value').value=doc.example;$('signed').checked=true;
}
function render(){
  const {customer,products,receipts,documents:docs}=state;
  $('title').textContent=customer.name;
  $('profile').textContent=customer.industry+'　·　关注事项　'+customer.risk_flags.join('、');
  const latest=receipts.at(-1);
  $('verdict').textContent=!submitted.length?'初始档案已核对。左侧载入了可编辑的示例材料。':
    latest.issues.length?'本次退回　'+latest.issues.join('；'):
    '已接收「'+docs[latest.type].name+'」　·　'+(products.some(p=>p.after.length>p.before.length)?'相关产品的缺口已更新':'既有材料记录已更新，覆盖项数相同');
  $('verdict').className=submitted.length&&latest.issues.length?'error':'good';
  $('products').replaceChildren(...products.map(p=>{
    const card=node('article',null,'card'), summary=node('div',null,'statusline');
    summary.append(node('h3',p.title),node('span',(p.after.length===p.items.length?'资料已齐':'待补 '+(p.items.length-p.after.length)+' 项'),'tag'));
    card.append(summary,node('div',p.before.length+' → '+p.after.length+' / '+p.items.length,'metrics'),node('small','上次核对 → 当前已覆盖项数'));
    const list=node('ul',null,'list');
    for(const type of p.items){
      const seen=p.after.includes(type), newItem=seen&&!p.before.includes(type);
      list.append(node('li',(newItem?'本次补齐':seen?'已收齐':'待补交')+'　'+docs[type].name,newItem?'good':''));
    }
    const details=node('details');details.append(node('summary','产品核对依据'),node('p',p.clause),node('small',p.id+' · '+p.source));
    card.append(list,details);return card;
  }));
  $('receipts').replaceChildren(...receipts.slice().reverse().map(r=>{
    const item=node('div',null,'receipt');
    item.append(node('strong',docs[r.type].name+' · '+(r.issues.length?'退回':'已接收')),
      node('p',r.source+'　'+r.owner+'　'+r.number),
      node('small',docs[r.type].label+'　'+(r.value||'空')+'　·　'+(r.signed?'已签章':'无签章')));
    if(r.issues.length)item.append(node('p',r.issues.join('；'),'error'));
    return item;
  }));
  $('full').textContent=state.workflowList.join('、');
}
async function openCompany(reset=false){
  lock(true);$('error').textContent='';
  try{
    const raw=reset?null:sessionStorage.getItem(storageKey());
    const records=raw?JSON.parse(raw):[];
    const result=await api('/api/bank/assess',{company:$('company').value,submissions:records});
    state=result;submitted=records;
    sessionStorage.setItem('bank-active-company',state.customer.id);
    if(reset)sessionStorage.removeItem(storageKey());
    $('type').replaceChildren(...Object.entries(state.documents).map(([k,d])=>new Option(d.name,k)));
    const missing=state.products.flatMap(p=>p.items.filter(t=>!p.after.includes(t)));
    if(missing.length)$('type').value=missing[0];
    fillExample();render();
  }catch(err){$('error').textContent=err.message;state=null;$('products').replaceChildren();$('receipts').replaceChildren();$('verdict').textContent='';$('title').textContent='档案加载失败';$('profile').textContent='';$('full').textContent=''}
  finally{lock(false);$('submit').disabled=!state}
}
$('type').onchange=fillExample;
$('company').onchange=()=>openCompany();
$('reset').onclick=()=>{if(!submitted.length||confirm('清除这家企业在当前标签页的补件，回到初始档案？'))openCompany(true)};
$('intake').onsubmit=async e=>{
  e.preventDefault();lock(true);$('error').textContent='';
  const doc={type:$('type').value,owner:$('owner').value,number:$('num').value,value:$('value').value,signed:$('signed').checked};
  try{
    const records=[...submitted,doc];
    state=await api('/api/bank/assess',{company:$('company').value,submissions:records});
    submitted=records;sessionStorage.setItem(storageKey(),JSON.stringify(records));render();
  }catch(err){$('error').textContent=err.message}finally{lock(false)}
};
(async()=>{try{
  const companies=await api('/api/bank/companies');
  for(const c of companies)$('company').add(new Option(c.name,c.id));
  const saved=sessionStorage.getItem('bank-active-company');
  if(companies.some(c=>c.id===saved))$('company').value=saved;
  await openCompany();
}catch(err){$('error').textContent=err.message}})();
