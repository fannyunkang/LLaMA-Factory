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
    if(submitted.length){
      const applies=p.items.includes(latest.type);
      const msg=!applies?'该材料不在本产品清单中':latest.issues.length?'退回 · '+latest.issues.join('；'):
        p.before.includes(latest.type)?'已接收 · 原有覆盖项继续有效':'本次补齐 · '+docs[latest.type].name;
      card.append(node('p',msg,applies&&latest.issues.length?'error':'muted'));
    }
    const details=node('details');details.open=!!submitted.length && p.items.includes(latest.type);details.append(node('summary','产品手册条款依据'),node('p',p.clause),node('small',p.id+' · '+p.source));
    card.append(list,details);return card;
  }));
  $('receipts').replaceChildren(...receipts.slice().reverse().map(r=>{
    const item=node('div',null,'receipt');
    item.append(node('strong',docs[r.type].name+' · '+(r.issues.length?'退回':'已接收')),
      node('p',r.source+'　'+r.owner+'　'+r.number),
      node('small',docs[r.type].label+'　'+(r.value||'空')+'　·　'+(r.signed?'已签章':'无签章')));
    if(r.issues.length)item.append(node('p','演示收件规则 · '+r.issues.join('；'),'error'));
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
  const requested=new URLSearchParams(location.search).get('company');
  const saved=companies.some(c=>c.id===requested)?requested:sessionStorage.getItem('bank-active-company');
  if(companies.some(c=>c.id===saved))$('company').value=saved;
  await openCompany();
}catch(err){$('error').textContent=err.message}})();

const batch = JSON.parse($('bank-report').textContent);
function reportTab() {
  const reporting=location.hash==='#acceptance';
  $('desk').hidden=reporting;
  $('acceptance').hidden=!reporting;
  for(const a of document.querySelectorAll('.bank-tabs a')){
    if(a.hash===(reporting?'#acceptance':'#desk'))a.setAttribute('aria-current','page');
    else a.removeAttribute('aria-current');
  }
}
const docNames={order:'采购订单',contract:'销售／采购合同',aging:'应收账款账龄明细',collection:'回款流水',confirmation:'应收账款确权函',pledge:'质押登记查询回执',invoice:'交易发票',delivery:'物流／验收单据',deposit:'保证金来源说明',schedule:'项目进度说明',guarantee:'保证责任条款'};
function materialList(items){return items?.map(k=>docNames[k]||k).join('、')||'无';}
function caseDetails(){
  const rows=batch.rows.filter(r=>r.case===$('sequence').value);
  $('caseSteps').replaceChildren();
  for(const r of rows){
    const detail=node('details',null,'case-detail');detail.open=r.step===1;
    detail.append(node('summary','第 '+r.step+' 次 · '+r.scenario+' · '+r.docName+' · '+(r.passed?'断言通过':'有差异')),
      node('p',r.document.owner+'　|　编号 '+r.document.number+'　|　字段 '+r.document.value+'　|　'+(r.document.signed?'已签章':'缺签章')),
      node('p','独立标注：'+(r.valid?'接收':'退回')+'　·　实测：'+(r.accepted?'接收':'退回')),
      node('p','预期原因：'+(r.expectedReasons.join('、')||'无')+'　·　实际原因：'+(r.issues.join('、')||'无')));
    const pair=node('div',null,'bank-grid');
    for(const p of r.products){
      const c=node('div',null,'clause');
      c.append(node('b',p.title||p.id),node('p','补件前　'+materialList(p.before)),
        node('p','补件后　'+materialList(p.after)),node('small','标注预期　'+materialList(p.expectedBefore)+' → '+materialList(p.expectedAfter)),
        node('p','实际手册原文　'+(p.clause||'未返回')),node('small',p.id+' · '+(p.source||'来源缺失')));
      pair.append(c);
    }
    detail.append(pair,node('p',Object.entries(r.checks).map(([k,v])=>(v?'✓ ':'× ')+k).join('　'),'checks'));
    $('caseSteps').append(detail);
  }
}
function displayBatch(){
  const s=batch.summary;
  $('batchInfo').textContent=new Date(batch.utc).toLocaleString('zh-CN')+' · '+batch.mode+' 实跑 · '+batch.cases+' 条序列 · '+s.total+' 次提交';
  for(const [label,value,num,den] of [['错误接受率',s.FAR,s.FP,s.invalid],['错误拒绝率',s.FRR,s.FN,s.valid]]){
    const c=node('div',null,'rate');
    c.append(node('span',label),node('b',value==null?'无样本':(100*value).toFixed(1)+'%'),
      node('small',num+' / '+den+(label==='错误接受率'?' 份标注无效材料':' 份标注有效材料')));
    $('rates').append(c);
  }
  const t=node('table');
  for(const [i,row] of [['独立标注','实际接收','实际退回'],['有效材料',s.TP,s.FN],['无效材料',s.FP,s.TN]].entries()){
    const tr=node('tr');for(const [j,cell] of row.entries())tr.append(node(i===0||j===0?'th':'td',cell));t.append(tr);
  }
  $('matrix').append(t);
  $('coverage').textContent='全项通过 '+s.passed+'/'+s.total+' · 标注版本 '+batch.version+' · SHA-256 '+batch.labelHash.slice(0,12);
  const scenarios=new Map(), sequences=new Map();
  for(const r of batch.rows){
    sequences.set(r.case,r.companyName+' · '+r.docName);
    const n=scenarios.get(r.scenario)||{pass:0,count:0};n.pass+=Number(r.passed);n.count++;scenarios.set(r.scenario,n);
  }
  for(const [name,n] of scenarios){
    const row=node('div',null,'scenario'),bar=node('progress');
    bar.max=n.count;bar.value=n.pass;bar.setAttribute('aria-label',name+' 全项通过数');
    row.append(node('span',name),bar,node('span',n.pass+' / '+n.count));$('scenarioBars').append(row);
  }
  for(const [id,name] of sequences)$('sequence').add(new Option(id+' · '+name,id));
  $('sequence').onchange=caseDetails;caseDetails();
}
if(batch.summary)displayBatch();
window.addEventListener('hashchange',reportTab);
reportTab();
