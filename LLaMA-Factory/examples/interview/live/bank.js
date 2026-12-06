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

const smokeQuery = new URLSearchParams(location.search);
let batch = JSON.parse($('bank-report').textContent);
function reportTab() {
  const reporting=location.hash==='#acceptance';
  const testing=location.hash==='#testing';
  $('desk').hidden=reporting || testing;
  $('acceptance').hidden=!reporting;
  $('testing').hidden=!testing;
  for(const a of document.querySelectorAll('.bank-tabs a')){
    if(a.hash===(testing?'#testing':reporting?'#acceptance':'#desk'))a.setAttribute('aria-current','page');
    else a.removeAttribute('aria-current');
  }
}
const docNames={order:'采购订单',contract:'销售／采购合同',aging:'应收账款账龄明细',collection:'回款流水',confirmation:'应收账款确权函',pledge:'质押登记查询回执',invoice:'交易发票',delivery:'物流／验收单据',deposit:'保证金来源说明',schedule:'项目进度说明',guarantee:'保证责任条款'};
function materialList(items){return items?.map(k=>docNames[k]||k).join('、')||'无';}
function caseDetails(){
  const rows=batch.rows.filter(r=>r.case===$('sequence').value);
  $('caseSteps').replaceChildren();
  for(const r of rows){
    const detail=node('details',null,'case-detail');detail.open=r.step===(r.case===smokeQuery.get("case") ? Number(smokeQuery.get("step")) : 1);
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
    if(r.receipt){const raw=node('details');raw.append(node('summary','接口原始回执'),node('pre',JSON.stringify(r.receipt,null,2)));detail.append(raw);}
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
if(smokeQuery.has('smoke')){
  const id=smokeQuery.get('smoke');
  if(/^[0-9a-f]{32}$/.test(id)){
    api('/smoke-runs/'+id+'/bank.json').then(report=>{
      batch=report;displayBatch();$('sequence').value=smokeQuery.get('case');caseDetails();
    }).catch(err=>{$('batchInfo').textContent='无法读取本次银行回执 · '+err.message;});
  }else $('batchInfo').textContent='无效的冒烟批次';
}else if(batch.summary)displayBatch();
window.addEventListener('hashchange',reportTab);
reportTab();

// Use the frozen Skill labels for expectations and the HTTP service for every actual receipt.
(() => {
  const labels=JSON.parse($('bank-cases').textContent);
  const sessions=new Map();
  const keys=['type','owner','number','value','signed'];
  let current, session, busy=false, initialized=false, selectedReceipt=-1;
  const option=(v,text)=>new Option(text,v);
  const initial=c=>labels.companies[c.company];
  function spec(c,index) {
    const s=c.steps[index], p=initial(c);
    const document={type:c.type,owner:s.owner ?? p.name,number:s.number ?? c.number,value:s.value,signed:s.signed};
    const before=Object.fromEntries(Object.entries(p.initial).map(([id,items])=>[id,new Set(items)]));
    for(const prior of c.steps.slice(0,index)) for(const id of prior.gain) before[id].add(c.type);
    const products=Object.fromEntries(Object.entries(before).map(([id,items])=>[id,{
      before:[...items],after:[...new Set([...items,...(s.gain.includes(id)?[c.type]:[])])],
      source:labels.productEvidence[id][0],quote:labels.productEvidence[id][1]
    }]));
    return {case:c.id,step:index+1,scenario:s.scenario,valid:s.valid,reasons:s.reasons,document,products};
  }
  function sameSet(a,b){
    if(!Array.isArray(a)||a.length!==b.length)return false;
    const sorted=[...b].sort();
    return [...a].sort().every((v,i)=>v===sorted[i]);
  }
  const sameDoc=(a,b)=>keys.every(k=>a[k]===b[k]);
  function verify(c,docs,result,expected) {
    const receipt=result.receipts.at(-1);
    if(result.customer.id!==c.company || result.count!==docs.length || !receipt ||
       !sameDoc(receipt,docs.at(-1)) || !Array.isArray(receipt.issues)) throw Error('接口回执与本次提交不匹配');
    const accepted=receipt.issues.length===0;
    if(!expected) return {accepted,receipt,products:result.products};
    const reasons=Object.entries(labels.reasonText).filter(([,v])=>receipt.issues.some(t=>t.includes(v))).map(([k])=>k);
    const checks={'材料判定':accepted===expected.valid,
      '退回原因':sameSet(reasons,expected.reasons)&&receipt.issues.every(s=>Object.values(labels.reasonText).some(v=>s.includes(v))),
      '双产品身份':sameSet(result.products.map(p=>p.id),Object.keys(expected.products))};
    for(const [id,ref] of Object.entries(expected.products)){
      const actual=result.products.find(p=>p.id===id);
      checks[id+' 状态']=!!actual && sameSet(actual.before,ref.before) && sameSet(actual.after,ref.after);
      checks[id+' 条款']=!!actual && actual.source===ref.source && actual.clause.includes(ref.quote);
    }
    return {accepted,receipt,products:result.products,expected,checks,passed:Object.values(checks).every(Boolean)};
  }
  function dl(pairs){
    const d=node('dl'); for(const [k,v] of pairs)d.append(node('dt',k),node('dd',v));return d;
  }
  function detail(title,child){
    const d=node('details');d.append(node('summary',title),child);return d;
  }
  function setBusy(value){
    busy=value;
    for(const id of ['testCompany','testCase','testStep','testRun'])$(id).disabled=value;
    for(const id of ['testInputs','testRestore','testReset'])$(id).disabled=value||!session?.initial;
    $('testNext').disabled=value||!session?.initial||Number($('testStep').value)>=current.steps.length-1;
  }
  function draft(){
    return {type:$('testType').value,owner:$('testOwner').value.trim(),number:$('testNumber').value.trim(),
      value:$('testValue').value.trim(),signed:$('testSigned').checked};
  }
  function nextExpected(doc){
    const n=session.records.length;
    if(n>=current.steps.length || session.records.some(r=>!r.expected))return null;
    const expected=spec(current,n);
    return sameDoc(doc,expected.document)?expected:null;
  }
  function showDraftMatch(){
    const doc=draft(),next=nextExpected(doc),last=session.records.at(-1);
    const selected=Number($('testStep').value)+1;
    if(last?.expected?.step===selected && sameDoc(doc,last.doc)){
      $('testMatch').textContent='第 '+selected+' 步已核对。'+(selected<current.steps.length?'可以载入下一步，也可以修改后再次提交。':'本条原用例已完成。');
    }else{
      $('testMatch').textContent=next?'提交将按原序列第 '+next.step+' 步核验。':'当前字段或提交顺序与原序列不同，将作为自定义补件保存实际回执。';
    }
    $('testField').textContent=session.initial.documents[$('testType').value].label;
  }
  function loadStep(){
    const x=spec(current,Number($('testStep').value)), d=x.document;
    $('testType').value=d.type;$('testOwner').value=d.owner;$('testNumber').value=d.number;
    $('testValue').value=d.value;$('testSigned').checked=d.signed;
    $('testContext').textContent=current.id+' · 第 '+x.step+' / '+current.steps.length+' 步 · '+x.scenario;
    const target=$('testExpected');target.replaceChildren(dl([['材料',docNames[d.type]],['预期判定',x.valid?'接收':'退回'],
      ['预期原因',x.reasons.join('、')||'无'],['标注版本',labels.version]]));
    for(const [id,p] of Object.entries(x.products)){
      const title=session.initial.products.find(v=>v.id===id)?.title || id;
      target.append(node('p',title+'　'+materialList(p.before)+' → '+materialList(p.after)));
    }
    $('testJson').textContent=JSON.stringify(x,null,2);showDraftMatch();setBusy(busy);
  }
  function cards(container,products,reference){
    container.replaceChildren();
    for(const p of products){
      const block=node('article',null,'card'), before=p.before||[],after=p.after||[],ref=reference?.[p.id];
      block.append(node('h3',p.title || p.id),dl([['补件前已收',materialList(before)],['补件后已收',materialList(after)],
        ['本次新增',materialList(after.filter(x=>!before.includes(x)))],
        ...(p.items?[['仍待补交',materialList(p.items.filter(x=>!after.includes(x)))]]:[])]));
      if(ref)block.append(node('p','预期已收　'+materialList(ref.before)+' → '+materialList(ref.after)));
      block.append(node('small',p.id+' · '+(p.source||'未返回来源')),node('blockquote',p.clause||'未返回条款'));
      if(ref)block.append(node('small','独立标注摘录　'+ref.quote));
      container.append(block);
    }
  }
  function showReceipt(){
    const records=session.records, entry=records[selectedReceipt], bar=$('testHistory');
    bar.replaceChildren(...records.map((r,i)=>{
      const b=node('button',(i+1)+' · '+(r.accepted?'接收':'退回'));
      b.setAttribute('aria-pressed',String(i===selectedReceipt));b.onclick=()=>{selectedReceipt=i;showReceipt();};return b;
    }));
    $('testChecks').replaceChildren();
    if(!entry){
      $('testReceipt').textContent='初始档案 · 本用例尚无现场提交';
      cards($('testProducts'),session.initial.products);return;
    }
    const r=entry.receipt;
    $('testReceipt').textContent='第 '+(selectedReceipt+1)+' 份 · '+docNames[r.type]+' · '+(entry.accepted?'接收':'退回')+
      '　'+(entry.expected?'原用例第 '+entry.expected.step+' 步 · '+(entry.passed?'全项通过':'存在差异'):'自定义提交 · 无独立标注')+
      (r.issues.length?'\n退回原因　'+r.issues.join('；'):'');
    $('testChecks').append(detail('实际回执与断言',node('pre',JSON.stringify({receipt:r,checks:entry.checks??null},null,2))));
    cards($('testProducts'),entry.products,entry.expected?.products);
  }
  const assess=(c,docs)=>api('/api/bank/assess',{company:c.company,submissions:docs});
  async function chooseCase(){
    current=labels.cases.find(c=>c.id===$('testCase').value);
    session=sessions.get(current.id);setBusy(true);$('testError').textContent='';
    $('testProducts').replaceChildren();$('testReceipt').textContent='读取企业初始档案…';
    $('testChecks').replaceChildren();$('testHistory').replaceChildren();$('testExpected').replaceChildren();
    $('testStep').replaceChildren(...current.steps.map((s,i)=>option(i,(i+1)+' · '+s.scenario)));
    try{
      if(!session){session={initial:await assess(current,[]),records:[],step:0};sessions.set(current.id,session);}
      $('testType').replaceChildren(...Object.entries(session.initial.documents).map(([id,d])=>option(id,d.name)));
      $('testStep').value=session.step;selectedReceipt=session.records.length-1;loadStep();showReceipt();
      const u=new URL(location.href);u.searchParams.set('company',current.company);u.searchParams.set('case',current.id);
      history.replaceState(null,'',u);
    }catch(err){$('testError').textContent=err.message;$('testReceipt').textContent='未加载档案，可重新选择用例。';}
    finally{setBusy(false);}
  }
  function chooseCompany(preferred){
    const cases=labels.cases.filter(c=>c.company===$('testCompany').value);
    $('testCase').replaceChildren(...cases.map(c=>option(c.id,c.id+' · '+docNames[c.type])));
    if(cases.some(c=>c.id===preferred))$('testCase').value=preferred;return chooseCase();
  }
  $('testCompany').onchange=()=>chooseCompany();
  $('testCase').onchange=chooseCase;
  $('testStep').onchange=()=>{if(session?.initial){session.step=Number($('testStep').value);loadStep();}};
  $('testRestore').onclick=loadStep;
  $('testNext').onclick=()=>{$('testStep').selectedIndex++;$('testStep').onchange();};
  $('testReset').onclick=()=>{session.records=[];session.step=0;$('testStep').value='0';selectedReceipt=-1;loadStep();showReceipt();};
  $('testForm').oninput=showDraftMatch;
  $('testForm').onsubmit=async e=>{
    e.preventDefault();if(busy || !session?.initial)return;
    const doc=draft(),docs=[...session.records.map(r=>r.doc),doc],expected=nextExpected(doc);
    setBusy(true);$('testError').textContent='';
    try{
      const result=await assess(current,docs);
      session.records.push({...verify(current,docs,result,expected),doc});
      selectedReceipt=session.records.length-1;showReceipt();showDraftMatch();
    }catch(err){$('testError').textContent=err.message;}
    finally{setBusy(false);}
  };
  function rates(rows){
    const s={FP:0,TN:0,FN:0,TP:0,passed:0};
    for(const r of rows){s[r.valid?(r.accepted?'TP':'FN'):(r.accepted?'FP':'TN')]++;if(r.passed)s.passed++;}
    return s;
  }
  function showBatch(rows,caption,total){
    const s=rates(rows), target=$('testMetrics');target.replaceChildren();
    for(const [name,wrong,den] of [['错误接受率 FAR',s.FP,s.FP+s.TN],['错误拒绝率 FRR',s.FN,s.FN+s.TP]]){
      const card=node('div',null,'rate');card.append(node('span',name),node('b',den?(100*wrong/den).toFixed(1)+'%':'暂无样本'),node('small',wrong+' / '+den));target.append(card);
    }
    $('testBatch').textContent=caption+' · '+rows.length+' / '+total+' 份提交';
    $('testProgress').max=total;$('testProgress').value=rows.length;
    $('testTotals').textContent='全项通过 '+s.passed+'/'+rows.length+'　·　正确接收 '+s.TP+'　正确退回 '+s.TN+'　误收 '+s.FP+'　误拒 '+s.FN;
    $('testRows').replaceChildren(...rows.map(r=>detail(r.case+' / '+r.step+' · '+r.scenario+' · '+(r.passed?'通过':'失败'),
      node('pre',JSON.stringify(r,null,2)))));
  }
  $('testRun').onclick=async()=>{
    if(busy)return;setBusy(true);$('testError').textContent='';
    const rows=[],total=labels.cases.reduce((n,c)=>n+c.steps.length,0);
    try{
      showBatch(rows,'正在执行',total);
      for(const c of labels.cases){
        const docs=[];
        for(let i=0;i<c.steps.length;i++){
          const exp=spec(c,i);docs.push(exp.document);
          const res=verify(c,docs,await assess(c,docs),exp);
          rows.push({case:c.id,step:i+1,scenario:exp.scenario,valid:exp.valid,accepted:res.accepted,
            passed:res.passed,checks:res.checks,receipt:res.receipt,expected:exp,products:res.products});
          showBatch(rows,'现场执行 · '+c.id,total);
        }
      }
      showBatch(rows,'本次现场实测完成',total);
    }catch(err){showBatch(rows,'本批中断',total);$('testError').textContent=err.message;}
    finally{setBusy(false);}
  };
  function init(){
    if(initialized || location.hash!=='#testing')return;initialized=true;
    const params=new URLSearchParams(location.search);
    $('testCompany').replaceChildren(...Object.entries(labels.companies).map(([id,p])=>option(id,p.name)));
    if(Object.hasOwn(labels.companies,params.get('company')))$('testCompany').value=params.get('company');
    showBatch(batch.rows,'归档 HTTP 实测 · '+new Date(batch.utc).toLocaleString(),batch.rows.length);
    chooseCompany(params.get('case'));
  }
  window.addEventListener('hashchange',init);init();
})();
