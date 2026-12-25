'use strict';
const $=s=>document.querySelector(s), money=n=>new Intl.NumberFormat('uk-UA',{maximumFractionDigits:2}).format(n)+' ₴', esc=x=>String(x??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c])), round=n=>Math.round(n*100)/100;
const hasRole=r=>role===r||role==='administrator';
const roles={administrator:'Адміністратор',manager:'Керуючий (ГІП)',engineerS:'ГІП · Саша',engineerO:'ГІП · Олег',pto:'ПТО',accountant:'Бухгалтер',foreman:'Прораб'}, people={};
const today=()=>new Date().toLocaleDateString('sv-SE',{timeZone:'Europe/Kyiv'}), now=()=>new Date().toISOString(), dateFmt=s=>s?new Intl.DateTimeFormat('uk-UA',{day:'2-digit',month:'2-digit',year:'numeric',timeZone:'Europe/Kyiv'}).format(new Date(s.length===10?s+'T12:00:00Z':s)):'—', timeFmt=s=>s?new Intl.DateTimeFormat('uk-UA',{day:'2-digit',month:'2-digit',year:'numeric',hour:'2-digit',minute:'2-digit',timeZone:'Europe/Kyiv'}).format(new Date(s)):'—', day=d=>String(d);
let projectCatalog=[],projects=[],requests=[],directory=[],members=[],currentUser=null,training=false;
const ENGINEERS=['Саша','Олег'];
const teamLabel=e=>e==='Олег'?'Олег Шалун':e==='Обидва'?'Обидві команди':e||'Не призначено';
















function requestPayload(action,r,fields={}){return {action,...(r?{id:r.id,version:r.version}:{}),...fields}}
const canManageProjects=()=>['administrator','manager','pto','engineerS','engineerO'].includes(role);
const activeEngineer=()=>role==='engineerS'?'Саша':role==='engineerO'?'Олег':null;
const teamClass=e=>e==='Саша'?'team-sasha':e==='Олег'?'team-oleg':'team-other';
const quantityFmt=n=>Number.isFinite(n)&&n>0?new Intl.NumberFormat('uk-UA',{maximumFractionDigits:12}).format(n):'—';
const WORK_LIMIT=15;
const isReceipt=r=>r?.kind==='receipt';
const RECEIPT_TYPES=Object.freeze({materials:'Відшкодування матеріалів',car:'Відшкодування заправки авто',generator:'Відшкодування витрат на генератор'});
const receiptLabel=r=>Object.hasOwn(RECEIPT_TYPES,r?.receiptType)?RECEIPT_TYPES[r.receiptType]:'Відшкодування чеків';
const postingEntries=r=>isReceipt(r)?(r.stage==='approved'?[r]:[]):r.reports.filter(x=>x.state==='accepted');
// An approved receipt claim itself is the report. One entry, independent of payment and 1C confirmation.
const reportEntries=r=>isReceipt(r)?(r.stage==='approved'?[{id:'receipt',amount:r.approved,date:r.review||'',review:r.review||'',state:'accepted',note:receiptLabel(r)+' · автоматичний звіт',comment:r.note||'',files:r.files||[],attachments:r.attachments||[],posting:r.posting}]:[]):r.reports;
const worksOf=r=>isReceipt(r)?[]:Array.isArray(r?.workItems)&&r.workItems.length?r.workItems:r?.title?[{title:r.title,unit:r.unit||'',quantity:r.quantity??null,price:null}]:[];
const lineAmount=w=>Number.isFinite(w.price)&&Number.isFinite(w.quantity)?Math.round(w.quantity*Math.round(w.price*100))/100:null;
const pricedTotal=items=>items.reduce((a,w)=>a+Math.round((lineAmount(w)??0)*100),0)/100;
const workVolume=r=>{if(isReceipt(r))return (r.receipts||[]).length+' чеків';const w=worksOf(r);return w.length>1?w.length+' позицій':w[0]?.unit&&Number.isFinite(w[0]?.quantity)&&w[0].quantity>0?quantityFmt(w[0].quantity)+' '+w[0].unit:'не вказано'};
const volumeLine=r=>'<p class="work-volume"><span>'+(isReceipt(r)?'Чеки:':worksOf(r).length>1?'Роботи:':'Обсяг:')+'</span> <b>'+esc(workVolume(r))+'</b></p>';
const workSummary=r=>isReceipt(r)?receiptLabel(r):worksOf(r).length>1?worksOf(r)[0].title+' та ще '+(worksOf(r).length-1):r.title;
const markedWork=(r,i)=>Array.isArray(r?.workFlags)&&r.workFlags.includes(i+1);
const workFlagSummary=r=>Array.isArray(r?.workFlags)&&r.workFlags.length?'Зауваження ПТО до робіт: '+r.workFlags.map(n=>'№'+n).join(', '):'';
function workReviewPicker(r){
 if(isReceipt(r)||!worksOf(r).length)return '';
 return '<fieldset class="work-review-picker"><legend>Роботи з зауваженнями</legend><p class="muted">Позначте рядки, яких стосується коментар. Інші залишаться без виділення.</p><div class="work-review-list">'+worksOf(r).map((w,i)=>'<label class="work-review-option"><input type="checkbox" name="workFlags" value="'+(i+1)+'" '+(markedWork(r,i)?'checked':'')+'><span class="work-review-name"><b>№'+(i+1)+' · '+esc(w.title)+'</b><small>'+quantityFmt(w.quantity)+' '+esc(w.unit||'')+(Number.isFinite(w.price)?' × '+money(w.price):'')+'</small></span><strong>'+(lineAmount(w)!==null?money(lineAmount(w)):'—')+'</strong></label>').join('')+'</div></fieldset>';
}
const readWorkFlags=f=>f.getAll('workFlags').map(Number);
function workDetails(r){if(isReceipt(r))return receiptDetails(r,true);const w=worksOf(r);return '<section class="work-detail"><h3>Перелік робіт ('+w.length+')</h3><div class="work-detail-scroll"><table><thead><tr><th>№</th><th>Назва роботи</th><th>Од. виміру</th><th>Кількість</th><th>Ціна за од.</th><th>Сума</th></tr></thead><tbody>'+w.map((x,i)=>'<tr'+(markedWork(r,i)?' class="work-flagged"':'')+'><td>'+ (i+1)+'</td><td>'+esc(x.title)+(markedWork(r,i)?'<div class="work-flag-label">Зауваження ПТО</div>':'')+'</td><td>'+esc(x.unit||'—')+'</td><td>'+quantityFmt(x.quantity)+'</td><td>'+(Number.isFinite(x.price)?money(x.price):'—')+'</td><td>'+(lineAmount(x)!==null?money(lineAmount(x)):'—')+'</td></tr>').join('')+'</tbody></table></div></section>'}
function workEditor(r){
 const existing=worksOf(r),count=Math.max(1,Math.min(existing.length,WORK_LIMIT));
 return '<div class="work-editor"><div class="work-editor-title"><h3>Перелік робіт</h3><span><span id="workCount">'+count+'</span> із 15</span></div><p class="muted">Вкажіть роботи на об’єкті. Суми розраховуються автоматично.</p><div class="work-table-head priced-head"><span>№</span><span>Найменування робіт</span><span>Од. виміру</span><span>Кількість</span><span>Ціна за од., грн</span><span>Сума, грн</span></div><datalist id="workUnits">'+['м²','м³','м.п.','м','шт.','год.','днів','зміна','комплект'].map(u=>'<option value="'+u+'">').join('')+'</datalist>'+Array.from({length:count},(_,i)=>workRow(r,existing,i)).join('')+'<button type="button" class="btn" id="addWork" style="width:100%;margin:12px 0;min-height:44px;'+(count>=WORK_LIMIT?'display:none':'')+'" '+(count>=WORK_LIMIT?'hidden disabled':'')+'>＋ Додати роботу</button><div class="request-total"><span>Загальна сума заявки</span><output id="requestTotal">0,00 ₴</output></div></div>';
}
function workRow(r,existing,i){const w=existing[i]||{},n=i+1;return '<div class="work-edit-row priced-row'+(markedWork(r,i)?' work-flagged':'')+'"><span class="work-row-num"'+(markedWork(r,i)?' title="Зауваження ПТО"':'')+'>'+n+'</span><label class="work-name"><span>Робота '+n+(markedWork(r,i)?' · Зауваження ПТО':'')+'</span><input aria-label="Назва роботи '+n+'" name="title'+n+'" value="'+esc(w.title||'')+'" type="text" maxlength="160" placeholder="Наприклад, штукатурення стін"></label><label class="work-unit"><span>Од. виміру</span><input aria-label="Одиниця виміру '+n+'" name="unit'+n+'" value="'+esc(w.unit||'')+'" maxlength="30" list="workUnits" placeholder="м²"></label><label class="work-quantity"><span>Кількість</span><input aria-label="Кількість '+n+'" name="quantity'+n+'" value="'+esc(w.quantity??'')+'" type="number" min="0.000001" step="any" inputmode="decimal" placeholder="0"></label><label class="work-price"><span>Ціна за од., грн</span><input aria-label="Ціна за одиницю '+n+'" name="price'+n+'" value="'+esc(w.price??'')+'" type="number" min="0" step="0.01" inputmode="decimal" placeholder="0.00"></label><div class="work-calc"><span>Сума</span><output id="line'+n+'">0,00 ₴</output></div></div>'}
function bindWorks(){
 const form=$('#actionForm'),add=$('#addWork');
 form.addEventListener('input',refreshTotals);
 refreshTotals();
 add.onclick=()=>{
  const i=form.querySelectorAll('.work-edit-row').length;
  if(i>=WORK_LIMIT)return;
  add.insertAdjacentHTML('beforebegin',workRow(null,[],i));
  $('#workCount').textContent=i+1;
  if(i+1===WORK_LIMIT)add.remove();
  form.elements.namedItem('title'+(i+1)).focus();
 };
}
function readWorks(f){const rows=[];for(let i=1;i<=WORK_LIMIT;i++){const title=String(f.get('title'+i)||'').trim(),unit=String(f.get('unit'+i)||'').trim(),raw=String(f.get('quantity'+i)??'').trim(),rawPrice=String(f.get('price'+i)??'').trim();if(!title&&!unit&&!raw&&!rawPrice)continue;const quantity=Number(raw),price=Number(rawPrice);if(!title||title.length>160||!unit||unit.length>30||!raw||!Number.isFinite(quantity)||quantity<=0||!rawPrice||!Number.isFinite(price)||price<0||!Number.isFinite(quantity*price))throw Error('Рядок '+i+': заповніть роботу, одиницю, кількість і ціну.');rows.push({title,unit,quantity,price:round(price)})}if(!rows.length)throw Error('Заповніть хоча б один рядок робіт.');return rows}
function refreshTotals(){let total=0;for(let i=1;i<=WORK_LIMIT;i++){const q=Number($('[name="quantity'+i+'"]')?.value),p=Number($('[name="price'+i+'"]')?.value),v=Number.isFinite(q*p)&&q>0&&p>=0?Math.round(q*Math.round(p*100))/100:0;const out=$('#line'+i);if(out)out.textContent=money(v);total+=v}if($('#requestTotal'))$('#requestTotal').textContent=money(round(total))}
const engineerOf=r=>r.engineer&&ENGINEERS.includes(r.engineer)?r.engineer:directory.find(x=>x.name===r.person)?.engineer||'Не призначено';
const employees=()=>[...new Set([...directory.map(x=>x.name),...requests.map(r=>r.person)])];
// Compare the visible original Excel number, not the database ID. Equal numbers use the ID as a deterministic tie breaker.
let numberOrder='';try{const saved=localStorage.getItem('budkontrolNumberOrder');if(['asc','desc'].includes(saved))numberOrder=saved}catch{}
const sortDirection=()=>numberOrder||(view==='payments'?'asc':'desc');
const requestNumberSort=(a,b)=>{const x=String(a.legacy?.sourceNumber??a.id),y=String(b.legacy?.sourceNumber??b.id),xn=Number(x),yn=Number(y);const diff=Number.isFinite(xn)&&Number.isFinite(yn)?xn-yn:x.localeCompare(y,'uk',{numeric:true});return (sortDirection()==='asc'?1:-1)*(diff||a.id-b.id)};
const teamSort=(a,b)=>{let ix=n=>{let i=directory.findIndex(x=>x.name===n);return i<0?9999:i};return ix(a.person)-ix(b.person)||a.person.localeCompare(b.person,'uk')||requestNumberSort(a,b)};
function numberSortControl(){return '<select id="numberSort" aria-label="Сортування за номером"><option value="asc" '+(sortDirection()==='asc'?'selected':'')+'>№ від меншого до більшого</option><option value="desc" '+(sortDirection()==='desc'?'selected':'')+'>№ від більшого до меншого</option></select>'}

const filterProjects=()=>[...new Set([...projects,...requests.map(r=>r.project)])].sort((a,b)=>a.localeCompare(b,'uk'));
const projectChoices=r=>[...new Set([...projects,...(r?.project?[r.project]:[])])];
let role='foreman',view='dashboard',projectFilter='',statusFilter='',personFilter='',engineerFilter='',query='',toastTimer;
let paymentDate=today(),paymentDrafts={};
const fullPayments=new Set();
function fullCheck(id,checked=false){
 return '<label class="full-check"><input type="checkbox" name="payFull" data-full="'+id+'" '+(checked?'checked':'')+'> Сплатити всю суму</label>'
}
document.addEventListener('change',e=>{
 const el=e.target,id=el.dataset?.full;if(!id)return;
 if(id==='modal'){
   const input=$('#f-amount');input.disabled=el.checked;input.closest('.form-field').hidden=el.checked;
 }else{
   const input=$('#pay-'+id);input.hidden=input.disabled=el.checked;
   if(el.checked)fullPayments.add(Number(id));else fullPayments.delete(Number(id));
 }
});

const requestNo=r=>r.legacy?r.legacy.sourceNumber+' · Excel':r.id;
const sum=a=>round(a.reduce((s,x)=>s+x,0)), paid=r=>sum(r.payments.map(x=>x.amount)), reported=r=>r.legacy?round(r.legacy.sourceReported+(r.legacy.reportAdjustment||0)+sum(r.reports.filter(x=>x.state==='accepted'&&!x.historical).map(x=>x.amount))):isReceipt(r)?(r.stage==='approved'?r.approved:0):sum(r.reports.filter(x=>x.state==='accepted').map(x=>x.amount)), pending=r=>sum(r.reports.filter(x=>x.state==='pending').map(x=>x.amount)), refunded=r=>sum(r.refunds.map(x=>x.amount)), outstanding=r=>r.legacy?round(r.legacy.sourceOutstanding+paid(r)-r.legacy.sourcePaid-(reported(r)-r.legacy.sourceReported)-refunded(r)):Math.max(0,round(paid(r)-reported(r)-refunded(r))), available=r=>r.legacy?.missingRequired?0:r.legacy?Math.max(0,round(Math.max(r.approved,paid(r))-reported(r)-pending(r)-refunded(r)-Math.max(0,r.legacy.sourcePaid-r.legacy.sourceReported-r.legacy.sourceOutstanding))):!isReceipt(r)&&r.stage==='approved'?Math.max(0,round(r.approved-reported(r)-pending(r)-refunded(r))):0, refundable=r=>r.legacy?.missingRequired?0:r.legacy?Math.max(0,round(outstanding(r)-pending(r))):!isReceipt(r)&&r.stage==='approved'?Math.max(0,round(paid(r)-reported(r)-pending(r)-refunded(r))):0, due=r=>r.legacy?round(r.legacy.sourceDue+(r.legacy.approvalAdjustment||0)+r.legacy.sourcePaid-paid(r)):round(r.approved-paid(r));
function status(r){if(r.stage==='cancelled')return 'cancelled';if(r.stage==='approved'&&(due(r)<0||reported(r)+pending(r)+refunded(r)>r.approved+0.001&&!r.legacy))return 'reconcile';if(r.legacy?.missingRequired||r.legacy&&(due(r)<0||outstanding(r)<0))return 'reconcile';if(r.stage==='new')return 'new';if(r.stage==='returned')return 'returned';if(pending(r)>0)return 'report';if(due(r)===0&&outstanding(r)===0&&paid(r)>0)return postingEntries(r).some(x=>!x.posting)?'oneC':'closed';if(paid(r)===0)return 'approved';if(due(r)>0)return 'partial';if(reported(r)>0||refunded(r)>0)return 'balance';return 'paid'}
const statuses={cancelled:'Відкликано',reconcile:'Потрібна звірка',new:'На погодженні',returned:'❗ На доопрацюванні',approved:'Очікує оплати',partial:'Частково оплачено',paid:'Оплачено · під звітом',report:'Звіт на перевірці',balance:'Залишок під звітом',closed:'Закрито',oneC:'Оплачено · очікує 1С'};
const badge=r=>(training?'<span class="test-tag">ТЕСТ</span> ':'')+'<span class="badge '+status(r)+'">'+statuses[status(r)]+'</span>'+(status(r)==='oneC'?'':postingBadge(r));
const scoped=()=>requests.filter(r=>r.stage!=='cancelled');
const canForemanEdit=r=>role==='foreman'&&r.own&&['new','returned'].includes(r.stage)&&r.approved===0&&!r.payments.length&&!r.reports.length&&!r.refunds.length&&!r.posting;
function foremanDraftActions(r,mini=false){if(!canForemanEdit(r))return '';const c=mini?' mini':'';return '<button class="btn primary'+c+'" data-act="edit" data-id="'+r.id+'">'+(r.stage==='returned'?'Виправити':'Редагувати')+'</button><button class="btn danger'+c+'" data-act="cancelRequest" data-id="'+r.id+'">Видалити</button>'}
const filtered=arr=>arr.filter(r=>(!projectFilter||r.project===projectFilter)&&(!statusFilter||status(r)===statusFilter)&&(!personFilter||r.person===personFilter)&&(!engineerFilter||engineerOf(r)===engineerFilter)&&(!query||[r.id,requestNo(r),r.project,r.title,r.person,...worksOf(r).flatMap(w=>[w.title,w.unit])].some(v=>String(v).toLowerCase().includes(query.toLowerCase()))));
const icons={dashboard:'<rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/><rect x="14" y="14" width="7" height="7" rx="1"/>',registry:'<rect x="4" y="3" width="16" height="18" rx="2"/><path d="M8 8h8M8 12h8M8 16h6"/>',queue:'<path d="M9 11l2 2 4-4M4 5h16v15H4zM8 3v4m8-4v4"/>',payments:'<rect x="3" y="5" width="18" height="15" rx="2"/><path d="M3 9h18m-5 6h2"/>',issued:'<rect x="3" y="5" width="18" height="15" rx="2"/><path d="M3 9h18m-5 6h2"/>',reported:'<path d="M5 3h10l4 4v14H5zM14 3v5h5M8 12h8m-8 4h6"/>',reports:'<path d="M5 3h10l4 4v14H5zM14 3v5h5M8 12h8m-8 4h6"/>',history:'<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',projects:'<path d="M3 21V7l9-4v18M12 9h9v12M6 10h3m-3 4h3m-3 4h3m6-5h3m-3 4h3"/>',teams:'<path d="M3 21v-4a4 4 0 0 1 4-4h10a4 4 0 0 1 4 4v4M12 3a4 4 0 1 0 0 8 4 4 0 0 0 0-8"/>',backup:'<rect x="4" y="3" width="16" height="18" rx="2"/><path d="M8 7h8M8 16h8m-4-7v5"/>',help:'<circle cx="12" cy="12" r="9"/><path d="M9 9a3 3 0 1 1 3 3v2m0 3h.01"/>'};
icons.posting=icons.reported;icons.closed=icons.registry;
const headings={dashboard:'Огляд',registry:'Реєстр заявок',closed:'Закриті заявки',queue:'Погодження заявок',payments:'Оплата для бухгалтерії',issued:'Видано',reported:'Відзвітовано',reports:'Погодження звітів',posting:'Звіти · 1С',history:'Історія операцій',projects:'Об’єкти',teams:'Працівники та доступ',backup:'Резервні копії',help:'Довідка'};
let staff=[];
const staffRoles={...roles,pending:'Очікує погодження',blocked:'Заблоковано'};
function teamPage(){
 return heading('Працівники','Доступ до робочої системи')+'<section class="panel staff-list">'+staff.map(p=>
 '<div class="staff-row"><div><strong>'+esc(p.name)+'</strong><div class="muted">Telegram ID '+p.id+'</div></div><div>'+
 (p.admin?'<b>Адміністратор</b> · ':'')+esc(staffRoles[p.role]||'Тестовий кабінет')+
 (p.role==='foreman'?' · '+esc(p.engineer):'')+(p.requested?' · Запит: '+esc(staffRoles[p.requested]||p.requested):'')+
 '</div>'+(p.locked?'<small>Захищено</small>':'<button class="btn mini" data-act="staff" data-id="'+p.id+'">'+(p.role==='pending'?'Розглянути':'Змінити доступ')+'</button>')+'</div>').join('')+'</section>'
}
function staffForm(p){
 if(!p||p.locked||role!=='administrator')return;
 const choices={keep:'Залишити поточну роль',manager:roles.manager,engineerS:roles.engineerS,engineerO:roles.engineerO,pto:roles.pto,accountant:roles.accountant,foreman:roles.foreman,blocked:'Заблокувати доступ'};
 const own=p.id===currentUser.tg_id;
 if(own)delete choices.blocked;
 openModal(own?'Моя робоча роль':'Змінити доступ',form('<p>Telegram ID '+p.id+' · '+esc(staffRoles[p.role]||'Тестовий кабінет')+'</p>'+field('ПІБ працівника','staffName','text',p.name,'required maxlength="100"')+'<div class="form-field"><label for="staffRole">Робоча роль</label><select required name="next" id="staffRole">'+Object.entries(choices).map(([v,n])=>'<option value="'+v+'">'+n+'</option>').join('')+'</select></div><div id="engineerField" class="form-field" style="display:none"><label for="staffEngineer">Головний інженер</label><select disabled required name="engineer" id="staffEngineer"><option value="">Оберіть інженера</option>'+ENGINEERS.map(n=>'<option '+(p.engineer===n?'selected':'')+'>'+esc(n)+'</option>').join('')+'</select></div><p>'+(own?'Після зміни ролі відкриється вибраний кабінет. Повернення до адміністратора через /admin res.':'Повторний вхід потрібен лише після зміни ролі чи команди.')+'</p>','Застосувати'));
 $('#staffRole').onchange=()=>{
   const show=$('#staffRole').value==='foreman';
   $('#engineerField').style.display=show?'':'none';
   $('#staffEngineer').disabled=!show;
 };
 attachForm(f=>{
   const v=f.get('next'),engineer=f.get('engineer')||'';
   if(v==='foreman'&&!ENGINEERS.includes(engineer))throw Error('Оберіть головного інженера');
   const newName=String(f.get('staffName')||'').trim().replace(/\s+/g,' ');
   if(!newName)throw Error('Введіть ПІБ працівника.');
   if(v==='keep'&&newName===p.name)throw Error('Змініть ПІБ або виберіть роль.');
   if(!choices[v]||!confirm((p.name===newName?p.name:p.name+' → '+newName)+' · '+choices[v]+(engineer?' · Головний інженер: '+engineer:'')+'?'))return;
   send({action:'staff',id:p.id,oldName:p.name,newName,oldRole:p.role,oldEngineer:p.engineer,newRole:v,engineer})
 })
}
function navItems(){return role==='foreman'?['dashboard','registry','reports','closed','help']:['dashboard','registry','closed',...(hasRole('pto')?['queue','reports']:[]),...(hasRole('accountant')?['payments']:[]),'posting','issued','reported','history',...(canManageProjects()?['projects']:[]),...(role==='administrator'?['teams']:[]),...(hasRole('manager')?['backup']:[]),'help']}
function renderNav(){const counts={closed:scoped().filter(r=>status(r)==='closed').length,posting:scoped().flatMap(postingEntries).filter(p=>!p.posting).length+scoped().flatMap(r=>r.corrections||[]).filter(c=>!c.posting).length,queue:scoped().filter(r=>r.stage==='new').length,payments:scoped().filter(r=>r.stage==='approved'&&due(r)>0).length,reports:scoped().filter(r=>hasRole('pto')?pending(r)>0:hasRole('accountant')?refundable(r)>0:role==='foreman'?(role!=='foreman'||r.own)&&available(r)>0:outstanding(r)>0).length};$('#nav').innerHTML=navItems().map(v=>'<button class="nav-btn '+(view===v?'active':'')+'" data-view="'+v+'"><svg viewBox="0 0 24 24">'+icons[v]+'</svg>'+ (role==='foreman'&&v==='registry'?''+(training?'Спільні тестові заявки':'Мої заявки')+'':role==='foreman'&&v==='reports'?'Відзвітуватися':role==='foreman'&&v==='dashboard'?'Головна':headings[v])+(counts[v]?' <span class="count">'+counts[v]+'</span>':'')+'</button>').join('');
$('#crumb').textContent=role==='foreman'?'Кабінет прораба':headings[view];$('#avatar').textContent=roles[role][0];document.body.dataset.role=role;const person=$('#foremanAccount');if(person){person.hidden=true;person.disabled=true;person.innerHTML=employees().map(n=>'<option '+(n===people.foreman?'selected':'')+'>'+esc(n)+'</option>').join('')}}
const stat=(label,value,small,icon,warn=false)=>'<div class="stat '+(warn?'warn':'')+'"><div class="stat-label">'+label+'<span class="stat-icon">'+icon+'</span></div><div class="stat-value">'+value+'</div><small>'+small+'</small></div>';
const heading=(title,desc,btn='')=>'<div class="heading"><div><h1>'+title+'</h1><p>'+desc+'</p></div>'+btn+'</div>';
const newBtn=()=>role==='foreman'&&view!=='closed'?'<button class="btn primary" data-act="newWorks">＋ Заявка на роботи</button>':'';
const coreMeasures=[['Отримав',paid,'received'],['Треба отримати',due,'need-receive'],['Відзвітував',reported,'reported'],['Треба відзвітувати',outstanding,'need-report']];
const coreValue=(r,fn)=>fn===due&&r.stage!=='approved'?'—':money(fn(r));
function coreSummary(r){return '<div class="core-summary">'+coreMeasures.map(([label,fn,key])=>'<div class="core-cell '+key+'"><span>'+label+'</span><strong>'+coreValue(r,fn)+'</strong></div>').join('')+'</div>'}
function metrics(arr){return '<div class="cards core-metrics">'+coreMeasures.map(([l,fn,key],i)=>'<div class="stat core-stat '+key+'"><div class="stat-label">'+l+'</div><div class="stat-value">'+money(sum(arr.map(fn)))+'</div><small>'+(['Усі фактичні видачі','Лише погоджені заявки','Погоджені звіти','Незакритий залишок'][i])+'</small></div>').join('')+'</div><div class="two-col"><section class="panel"><h2>Фінанси по об’єктах</h2><p class="sub">Отримано та залишок до звітування</p>'+projects.map(p=>{const a=arr.filter(r=>r.project===p),pv=sum(a.map(paid)),closed=pv-sum(a.map(outstanding)),max=Math.max(1,...projects.map(p=>sum(arr.filter(r=>r.project===p).map(paid))));return '<div class="bar-group"><div class="bar-top"><span>'+esc(p)+'</span><b>'+money(pv)+'</b></div><div class="bar-track"><i style="width:'+closed/max*100+'%"></i><i class="pending" style="width:'+(pv-closed)/max*100+'%"></i></div></div>'}).join('')+'<div class="legend"><span>Закрито</span><span>Треба відзвітувати</span></div></section><section class="panel"><h2>Стан роботи</h2><p class="sub">Поточні завдання та контроль</p>'+[['На погодженні',arr.filter(r=>r.stage==='new').length,'▤'],['До оплати',money(sum(arr.map(due))),'₴'],['Звіти на перевірці',arr.reduce((s,r)=>s+r.reports.filter(x=>x.state==='pending').length,0),'◷']].map(x=>'<div class="progress-line"><span class="progress-icon">'+x[2]+'</span><span>'+x[0]+'</span><b>'+x[1]+'</b></div>').join('')+'</section></div>'}
function filters(){return '<div class="filters">'+(!['issued','reported'].includes(view)?numberSortControl():'')+'<input id="search" placeholder="Пошук за номером, назвою, прорабом" aria-label="Пошук" value="'+esc(query)+'"><select id="objectFilter" aria-label="Об’єкт"><option value="">Всі об’єкти</option>'+filterProjects().map(p=>'<option '+(p===projectFilter?'selected':'')+'>'+esc(p)+'</option>').join('')+'</select><select id="statusFilter" aria-label="Статус"><option value="">Всі статуси</option>'+Object.entries(statuses).filter(([k])=>k!=='cancelled').map(([k,v])=>'<option value="'+k+'" '+(k===statusFilter?'selected':'')+'>'+v+'</option>').join('')+'</select>'+(role!=='foreman'?'<select id="personFilter" aria-label="Прораб"><option value="">Всі прораби</option>'+[...new Set(scoped().map(r=>r.person))].map(p=>'<option '+(p===personFilter?'selected':'')+'>'+esc(p)+'</option>').join('')+'</select><select id="engineerFilter" aria-label="Головний інженер"><option value="">Всі інженери</option>'+[...ENGINEERS,'Не призначено'].map(n=>'<option '+(engineerFilter===n?'selected':'')+'>'+esc(n)+'</option>').join('')+'</select>':'')+'</div>'}
function approvalQueueRows(arr){return '<div class="approval-queue">'+arr.map(r=>'<article class="approval-card"><div class="approval-card-main"><div class="approval-card-meta"><span class="req-id">№'+esc(requestNo(r))+'</span><span class="muted">'+dateFmt(r.created)+'</span>'+badge(r)+'</div><h3>'+esc(r.project)+'</h3><p class="muted">'+esc(r.person)+(isReceipt(r)?'':' · Виконавець: '+esc(r.executor||'—'))+'</p><p class="approval-work">'+esc(workSummary(r))+' · '+esc(workVolume(r))+'</p>'+receiptDuplicateHint(r)+'</div><div class="approval-decision"><span class="muted">Запитано</span><strong>'+money(r.amount)+'</strong><div class="action-list"><button class="btn primary" data-act="approve" data-id="'+r.id+'">Погодити</button><button class="btn danger" data-act="return" data-id="'+r.id+'">На доопрацювання</button><button class="btn" data-open="'+r.id+'">'+(isReceipt(r)?'Переглянути чеки':'Переглянути роботи')+'</button></div></div></article>').join('')+'</div>'}
function requestQuickActions(r){return (role==='foreman'?(canForemanEdit(r)?foremanDraftActions(r,true):(role!=='foreman'||r.own)&&available(r)>0?'<button class="btn primary mini" data-act="report" data-id="'+r.id+'">Подати звіт</button>':''):'')+(hasRole('pto')&&r.stage==='new'?'<button class="btn primary mini" data-act="approve" data-id="'+r.id+'">Погодити</button><button class="btn danger mini" data-act="return" data-id="'+r.id+'">Доопрацювання</button>':'')+'<button class="btn mini" data-open="'+r.id+'">Деталі</button>'}
function tableBody(arr){
 if(!arr.length)return '<div class="empty">Немає заявок за вибраними умовами.</div>';
 if(role==='foreman'&&requestLayout==='cards')return layoutSwitch()+foremanList(arr);if(hasRole('pto')&&view==='queue')return approvalQueueRows(arr);
 return (role==='foreman'?layoutSwitch():'')+'<div class="scroll compact-register-scroll"><table class="compact-register"><thead><tr><th>Заявка / дата</th><th>Прораб / об’єкт</th><th>Роботи / чеки</th>'+coreMeasures.map(([l,f,k])=>'<th class="'+k+'">'+l+'</th>').join('')+'<th>Статус</th></tr></thead><tbody>'+arr.map(r=>'<tr><td><button class="link-button" data-open="'+r.id+'">№'+esc(requestNo(r))+'</button><div class="muted">'+dateFmt(r.created)+'</div><span class="small-request-sum">Заявка: '+money(r.amount)+'</span><div class="compact-row-actions">'+requestQuickActions(r)+'</div></td><td class="compact-person"><b>'+esc(r.person)+'</b><div class="muted">'+esc(r.project)+'</div></td><td class="compact-work">'+esc(workSummary(r))+'<div class="muted">'+esc(workVolume(r))+'</div></td>'+coreMeasures.map(([l,fn,k])=>'<td class="money '+k+'">'+coreValue(r,fn)+(fn===paid&&r.payments.length?'<div class="muted">'+dateFmt(r.payments.at(-1).date)+'</div>':fn===reported&&reported(r)>0?'<div class="muted">'+dateFmt(isReceipt(r)?r.review:r.reports.filter(x=>x.state==='accepted').at(-1)?.review)+'</div>':'')+'</td>').join('')+'<td>'+badge(r)+'</td></tr>').join('')+'</tbody><tfoot><tr><td colspan="3">ВСЬОГО · '+arr.length+' заявок</td>'+coreMeasures.map(([l,fn,k])=>'<td class="'+k+'">'+money(sum(arr.map(fn)))+'</td>').join('')+'<td></td></tr></tfoot></table></div><div class="mobile-list">'+arr.map(r=>'<article class="mobile-card"><div class="row"><span class="req-id">№'+esc(requestNo(r))+' · '+dateFmt(r.created)+'</span>'+badge(r)+'</div><h3>'+esc(r.project)+'</h3><p class="muted">'+esc(r.person)+' · '+esc(workSummary(r))+'</p>'+coreSummary(r)+'<div class="mobile-actions">'+requestQuickActions(r)+'</div></article>').join('')+'</div>'
}
let requestLayout='cards';try{requestLayout=localStorage.getItem('budkontrolRequestLayout')==='list'?'list':'cards'}catch{}
function layoutSwitch(){return '<div class="action-list" style="padding:8px 0"><button class="btn mini '+(requestLayout==='cards'?'primary':'')+'" data-layout="cards" aria-pressed="'+(requestLayout==='cards')+'">Картки</button><button class="btn mini '+(requestLayout==='list'?'primary':'')+'" data-layout="list" aria-pressed="'+(requestLayout==='list')+'">Список</button></div>'}
function foremanList(arr){if(requestLayout==='list')return tableBody(arr);return (view==='dashboard'?layoutSwitch():'')+'<div class="foreman-list">'+arr.map(r=>'<article class="foreman-request" data-foreman-request="'+r.id+'"><div class="fr-top"><span class="req-id">№'+esc(requestNo(r))+' · '+dateFmt(r.created)+'</span>'+badge(r)+'</div><h3><button class="foreman-card-title" '+((role!=='foreman'||r.own)&&available(r)>0?'data-act="report" data-id="'+r.id+'"':'data-open="'+r.id+'"')+'>'+esc(workSummary(r))+'</button></h3>'+volumeLine(r)+'<p>'+(training?esc(r.person)+' · ':'')+esc(r.project)+'</p>'+ (r.stage==='returned'?'<div class="foreman-return"><b>'+esc(workFlagSummary(r)||'Що виправити:')+'</b> '+esc(r.note)+'</div>':'')+coreSummary(r)+(view==='reports'&&(role!=='foreman'||r.own)&&available(r)>0?'<p class="muted">Доступно для звітування: <b>'+money(available(r))+'</b></p>':'')+'<div class="fr-actions">'+(canForemanEdit(r)?foremanDraftActions(r):(role!=='foreman'||r.own)&&available(r)>0?'<button class="btn primary" data-act="report" data-id="'+r.id+'">Подати звіт</button>':'')+'<button class="btn" data-open="'+r.id+'">Деталі</button></div></article>').join('')+'</div>'}
function foremanHome(arr){
 const reportable=arr.filter(r=>(role!=='foreman'||r.own)&&available(r)>0),revise=arr.filter(r=>r.own&&r.stage==='returned');
 return '<section class="foreman-welcome"><div class="welcome-text"><p>Кабінет прораба</p><h1>Вітаємо, '+esc(people.foreman.split(' ')[0])+'!</h1><p>Оберіть, що потрібно зробити.</p></div><div class="foreman-total"><small>Потрібно відзвітувати</small><strong>'+money(sum(arr.filter(r=>role!=='foreman'||r.own).map(outstanding)))+'</strong><span>За всіма вашими заявками</span></div></section><div class="foreman-shortcuts foreman-create-grid"><button class="shortcut main-shortcut" data-act="newWorks"><span class="shortcut-icon">＋</span><strong>Подати заявку</strong><small>Тільки роботи</small></button>'+receiptShortcuts()+'</div><div class="foreman-shortcuts foreman-nav-grid"><button class="shortcut" data-view="reports"><span class="shortcut-icon">✓</span><strong>Відзвітуватися по заявці</strong><small>'+reportable.length+' заявок, доступних для звітування</small></button><button class="shortcut" data-view="registry"><span class="shortcut-icon">▤</span><strong>'+(training?'Спільні тестові заявки':'Мої заявки')+'</strong><small>Перевірити статус та оплату</small></button></div>'+(revise.length?'<section class="panel foreman-attention"><h2>Потрібно виправити</h2>'+foremanList(revise)+'</section>':'')+'<section class="panel foreman-recent"><div class="fr-head"><h2>Останні заявки</h2><button class="btn mini" data-view="registry">Всі заявки</button></div>'+foremanList(arr.filter(r=>status(r)!=='closed').sort((a,b)=>b.id-a.id).slice(0,3))+'</section>'
}
function foremanReports(arr){
 const ready=arr.filter(r=>(role!=='foreman'||r.own)&&available(r)>0).sort(requestNumberSort);
 return heading('Відзвітуватися по заявці','Натисніть на потрібну заявку.')+'<section class="panel foreman-report-panel"><div class="fr-head"><h2>Доступні заявки</h2><span class="muted">'+ready.length+'</span></div><div class="filters">'+numberSortControl()+'</div>'+(ready.length?'<div class="report-pick-list">'+ready.map(r=>'<button type="button" class="report-pick" data-act="report" data-id="'+r.id+'"><span class="report-pick-main"><span class="muted">№'+esc(requestNo(r))+' · '+dateFmt(r.created)+'</span><strong>'+esc(r.project)+'</strong><span>'+esc(workSummary(r))+'</span></span><span class="report-pick-amount"><small>Можна відзвітувати</small><b>'+money(available(r))+'</b><span class="report-pick-action">Подати звіт</span></span></button>').join('')+'</div>':'<div class="empty">Немає заявок, доступних для звітування.</div>')+'</section>';
}
function viewRequests(){let a=scoped();if(view==='closed')a=a.filter(r=>status(r)==='closed');else if(view==='registry'||view==='dashboard')a=a.filter(r=>status(r)!=='closed');if(view==='queue')a=a.filter(r=>r.stage==='new');if(view==='payments')a=a.filter(r=>r.stage==='approved'&&due(r)>0);if(view==='reports')a=a.filter(r=>paid(r)>0);return [...a].sort(requestNumberSort)}
function groupedRows(arr){if(role==='foreman')return tableBody(arr);const groups=[...ENGINEERS,'Не призначено'].map(e=>[e,arr.filter(r=>engineerOf(r)===e).sort(requestNumberSort)]).filter(([e,a])=>a.length||ENGINEERS.includes(e)&&(!engineerFilter||engineerFilter===e)&&(!activeEngineer()||e===activeEngineer()));return groups.map(([e,a])=>'<section class="engineer-block '+teamClass(e)+'"><div class="engineer-heading"><h3>Головний інженер: '+esc(e)+'</h3><span>'+a.length+' заявок'+(view==='queue'?'':' · Треба отримати '+money(sum(a.map(due))))+'</span></div>'+tableBody(a)+'</section>').join('')||'<div class="empty">Немає заявок.</div>'}
const payableGroups=arr=>[...ENGINEERS,'Не призначено'].filter(e=>!engineerFilter||engineerFilter===e).map(e=>({engineer:e,items:arr.filter(r=>engineerOf(r)===e).sort(teamSort)})).filter(g=>g.items.length||ENGINEERS.includes(g.engineer));
function paymentOverview(arr){return payableGroups(arr).map(({engineer:e,items:a})=>'<section class="pay-overview-card '+teamClass(e)+'"><div class="pay-overview-title"><div><span>Всього по '+esc(e)+'</span><small>Треба отримати</small></div><strong>'+money(sum(a.map(due)))+'</strong></div>'+([...new Set([...(projectFilter||query||statusFilter?[]:directory.filter(x=>x.engineer===e&&(!personFilter||personFilter===x.name)).map(x=>x.name)),...a.map(r=>r.person)])].map(n=>'<div class="pay-overview-person"><span>'+esc(n)+'</span><b>'+money(sum(a.filter(r=>r.person===n).map(due)))+'</b></div>').join('')||'<p class="muted">Немає сум до видачі</p>')+'</section>').join('')}
function paymentRows(arr){return payableGroups(arr).map(({engineer:e,items:a})=>'<section class="pay-engineer '+teamClass(e)+'"><div class="engineer-heading"><h2>Головний інженер: '+esc(e)+'</h2><div class="pay-total-heading"><small>Всього по '+esc(e)+' · до видачі</small><strong>'+money(sum(a.map(due)))+'</strong></div></div>'+(a.length?[...new Set(a.map(r=>r.person))].map(n=>{const b=a.filter(r=>r.person===n);return '<div class="pay-person"><h3>'+esc(n)+' <small>Всього до видачі: <b>'+money(sum(b.map(due)))+'</b></small></h3><div class="payment-scroll"><table class="payment-table payment-table-simple"><thead><tr><th>№ заявки</th><th>Об’єкт / роботи</th><th>Сума заявки</th><th>Отримав</th><th>Треба отримати</th><th>Видано зараз, грн</th><th>Дія</th></tr></thead><tbody>'+b.map(r=>'<tr><td><button class="link-button" data-open="'+r.id+'">№'+esc(requestNo(r))+'</button><div class="muted">'+dateFmt(r.created)+'</div></td><td class="desc-cell"><b>'+esc(r.project)+'</b><div class="muted">'+esc(workSummary(r))+'</div>'+postingBadge(r)+'</td><td class="request-amount money"><b>'+money(r.amount)+'</b>'+(r.approved!==r.amount?'<div class="approval-amount">Погоджено: '+money(r.approved)+'</div>':'')+'</td><td class="received">'+money(paid(r))+'</td><td class="need-receive money">'+money(due(r))+'</td><td class="payment-input-cell">'+fullCheck(r.id,fullPayments.has(r.id))+'<input '+(fullPayments.has(r.id)?'hidden disabled ':'')+'class="inline-pay"  data-pay="'+r.id+'" id="pay-'+r.id+'" aria-label="Видано за заявкою '+r.id+'" type="number" min="0.01" step="0.01" max="'+due(r)+'" value="'+esc(paymentDrafts[r.id]||'')+'" placeholder="0,00"></td><td><button class="btn primary mini" data-act="inlinePay" data-id="'+r.id+'">Записати</button></td></tr>').join('')+'</tbody><tfoot><tr><td colspan="2">Всього по '+esc(n)+'</td><td class="request-amount money">'+money(sum(b.map(r=>r.amount)))+'</td><td class="received">'+money(sum(b.map(paid)))+'</td><td class="need-receive">'+money(sum(b.map(due)))+'</td><td colspan="2"></td></tr></tfoot></table></div></div>'}).join(''):'<div class="empty">Немає погоджених неоплачених заявок.</div>')+'<div class="engineer-total"><span>Всього по '+esc(e)+' · треба отримати <small class="engineer-request-total">Сума заявок: '+money(sum(a.map(r=>r.amount)))+'</small></span><strong>'+money(sum(a.map(due)))+'</strong></div></section>').join('')}
function paymentPage(){const arr=filtered(viewRequests());return heading('Список оплат','Головний інженер → прораб → заявки за номером. Введіть суму або виберіть весь залишок і натисніть «Записати».')+'<section class="panel pay-toolbar"><div><span class="muted">Всього до видачі</span><h2 id="paymentTotal">'+money(sum(arr.map(due)))+'</h2></div><label>Дата видачі <input id="paymentDate" type="date" max="'+today()+'" value="'+esc(paymentDate)+'"></label></section><section class="panel pay-summary-panel"><h2>Підсумки поточного списку</h2><p class="sub">Треба отримати за погодженими заявками; суми зменшуються після видачі.</p><div id="payOverview" class="pay-overview-grid">'+paymentOverview(arr)+'</div></section><section class="panel table-panel"><div class="table-top"><h2>Черга на видачу</h2><p id="rowCount" class="sub">'+arr.length+' заявок</p></div>'+filters()+'<div id="rows">'+paymentRows(arr)+'</div></section>'}
async function saveInlinePayment(r){if(!hasRole('accountant')||!r||r.stage!=='approved'||due(r)<=0)return;const a=fullPayments.has(r.id)?due(r):round(Number($('#pay-'+r.id)?.value));if(!Number.isFinite(a)||a<=0||a>due(r)){notify('Вкажіть суму від 0,01 до '+money(due(r)));return}const result=await perform('/api/operation',requestPayload('pay',r,{amount:a,date:paymentDate,method:'Не вказано',note:'Видача за списком бухгалтерії'}),null,'Записано видачу за заявкою №'+esc(requestNo(r)));if(result){fullPayments.delete(r.id);delete paymentDrafts[r.id];render();$('.inline-pay:not([hidden])')?.focus?.()}}
function projectTeamOptions(value=''){return '<option value="" disabled '+(!value?'selected':'')+'>Оберіть інженера</option>'+[...ENGINEERS,'Обидва'].map(e=>'<option value="'+esc(e)+'" '+(e===value?'selected':'')+'>'+esc(teamLabel(e))+'</option>').join('')}
function projectsPage(){
 const own=activeEngineer(),manage=['administrator','manager','pto'].includes(role);
 const groups=(own?[own,'Обидва']:['Саша','Олег','Обидва','']).map(e=>({e,items:projectCatalog.filter(p=>(p.engineer||'')===e)}));
 return heading('Об’єкти будівництва','Об’єкти доступні прорабам лише їхньої команди.')+'<section class="panel project-add-panel"><h2>Додати об’єкт</h2><form id="addProjectForm" class="project-add"><label for="projectName">Назва об’єкта<input id="projectName" name="name" required maxlength="160" placeholder="Наприклад, реконструкція ліцею"></label>'+(own?'<label>Головний інженер<input value="'+esc(teamLabel(own))+'" disabled></label>':'<label>Головний інженер<select name="engineer" required>'+projectTeamOptions()+'</select></label>')+'<button class="btn primary" type="submit">Додати об’єкт</button></form></section>'+groups.map(({e,items})=>'<section class="panel table-panel project-team-section"><div class="engineer-heading '+teamClass(e)+'"><h2>'+esc(e?teamLabel(e):'Без інженера')+'</h2><span>'+items.length+' об’єктів</span></div>'+(!e&&items.length?'<p class="notice project-assignment-note">Призначте інженера існуючим об’єктам, щоб прораби могли подавати нові заявки.</p>':'')+(items.length?'<div class="project-grid">'+items.map(p=>{const a=scoped().filter(r=>r.project===p.name);return '<article class="project-card"><div><h3>'+esc(p.name)+'</h3><div class="project-stat"><span>Заявок: <b>'+a.length+'</b></span><span>Видано: <b>'+money(sum(a.map(paid)))+'</b></span></div>'+(manage?'<form class="project-assign" data-project-assign="'+esc(p.name)+'"><label>Команда<select name="engineer" required>'+projectTeamOptions(p.engineer||'')+'</select></label><button class="btn mini" type="submit">Зберегти</button></form>':'')+'</div></article>'}).join('')+'</div>':'<div class="empty">Немає об’єктів.</div>')+'</section>').join('');
}
function setupProjectForm(){
 if(view!=='projects')return;
 const f=$('#addProjectForm');if(f)f.addEventListener('submit',e=>{e.preventDefault();const fd=new FormData(f);perform('/api/project',{name:fd.get('name'),engineer:activeEngineer()||fd.get('engineer')},null,'Об’єкт додано.')});
 document.querySelectorAll('form[data-project-assign]').forEach(form=>form.addEventListener('submit',e=>{e.preventDefault();const fd=new FormData(form);perform('/api/project',{action:'assign',name:form.dataset.projectAssign,previous:projectCatalog.find(p=>p.name===form.dataset.projectAssign)?.engineer,engineer:fd.get('engineer')},null,'Команду об’єкта збережено.')}));
}


function registry(title){const a=filtered(viewRequests());return (view==='payments'?'<section class="panel payment-summary"><h2>Підсумки по прорабах</h2><p class="sub">До видачі за погодженими заявками</p><div class="pay-summary-grid">'+[...new Set(a.map(r=>r.person))].map(p=>'<div class="pay-sum"><span>'+esc(p)+'</span><b>'+money(sum(a.filter(r=>r.person===p).map(due)))+'</b></div>').join('')+'<div class="pay-sum total"><span>Всього</span><b>'+money(sum(a.map(due)))+'</b></div></div></section>':'')+'<section class="panel table-panel"><div class="table-top"><div><h2>'+title+'</h2><p class="sub" id="rowCount">'+a.length+' заявок</p></div>'+(role==='foreman'?'':'<button class="btn mini" data-act="export">Експорт CSV</button>')+'</div>'+filters()+'<div id="rows">'+groupedRows(a)+'</div></section>'}
function ledger(type,arr){
 let rows=arr.flatMap(r=>(type==='issued'?r.payments:reportEntries(r).filter(x=>x.state==='accepted')).map(x=>({r,x}))).sort((a,b)=>b.x.date.localeCompare(a.x.date));
 return heading(type==='issued'?'Видано коштів':'Відзвітовано коштів',type==='issued'?'Окремі фактичні видачі коштів за заявками':'Погоджені ПТО звіти, включно з відшкодуваннями чеків до оплати')+'<section class="panel table-panel"><div class="table-top"><div><h2>'+ (type==='issued'?'Журнал видач':'Журнал звітів')+'</h2><p class="sub" id="rowCount">'+rows.length+' операцій</p></div><button class="btn mini" data-act="exportLedger">Експорт CSV</button></div>'+filters()+'<div id="rows">'+ledgerBody(type,rows)+'</div></section>';
}
function ledgerRows(type){return filtered(scoped()).flatMap(r=>(type==='issued'?r.payments:reportEntries(r).filter(x=>x.state==='accepted')).map(x=>({r,x}))).sort((a,b)=>b.x.date.localeCompare(a.x.date))}
function ledgerBody(type,rows){
 if(!rows.length)return '<div class="empty">Немає операцій.</div>';
 return '<div class="ledger-scroll"><table><thead><tr><th>Дата</th><th>№ заявки</th><th>Прораб</th><th>Назва об’єкта</th><th>'+ (type==='issued'?'Сума видана':'Сума')+'</th><th>'+(type==='issued'?'Примітка':'Кому / за що')+'</th><th>'+(type==='issued'?'Залишок до видачі':'Залишок до закриття')+' (поточний)</th>'+(type==='reported'?'<th>Примітка ПТО</th><th>Дата погодження</th>':'')+'<th>Дія</th></tr></thead><tbody>'+rows.map(({r,x})=>'<tr><td>'+dateFmt(x.date)+'</td><td class="req-id">№'+esc(requestNo(r))+'</td><td>'+esc(r.person)+'</td><td>'+esc(r.project)+'</td><td class="money">'+money(x.amount)+'</td><td class="desc-cell">'+esc(x.note||'—')+'</td><td>'+money(type==='issued'?due(r):outstanding(r))+'</td>'+(type==='reported'?'<td>'+esc(x.comment||'—')+'</td><td>'+dateFmt(x.review)+'</td>':'')+'<td><button class="btn mini" data-open="'+r.id+'">Деталі</button></td></tr>').join('')+'</tbody><tfoot><tr><td colspan="4">ВСЬОГО</td><td>'+money(sum(rows.map(({x})=>x.amount)))+'</td><td colspan="'+(type==='issued'?3:5)+'"></td></tr></tfoot></table></div>'
}
function operationHistory(arr){const entries=arr.flatMap(r=>r.history.map(h=>({...h,id:requestNo(r),title:r.title,project:r.project}))).sort((a,b)=>b.date.localeCompare(a.date));return '<section class="panel table-panel"><div class="table-top"><div><h2>Журнал дій</h2><p class="sub">Хто, коли і яку операцію виконав</p></div></div><div class="history-list">'+entries.map(h=>'<div class="history-item"><span class="progress-icon">◷</span><div><b>'+esc(h.action)+'</b><p>№'+h.id+' · '+esc(h.title)+' · '+esc(h.actor)+' ('+esc(h.role)+')</p></div><time>'+timeFmt(h.date)+'</time></div>').join('')+'</div></section>'}
function help(){return '<section class="panel"><h2>Порядок роботи</h2><ol style="line-height:1.9"><li>Прораб подає заявку на роботи або відшкодування чеків (сума та фото кожного чека).</li><li>ПТО погоджує суму або повертає заявку.</li><li>Бухгалтерія записує фактичні оплати. Прораб може подати звіт за погодженою заявкою ще до оплати.</li><li>ПТО погоджує звіт. Бухгалтерія проводить погоджені чеки та звіти в 1С і підтверджує проведення в окремій вкладці.</li></ol><div class="notice">Кожен користувач входить своїм обліковим записом ChatGPT. Доступ до сайту надається за приватним запрошенням власника, а роль та команда призначаються у профілі працівника. Сама система не здійснює банківських платежів, а обліковує їх.</div></section>'}
function render(){document.body.classList.toggle('foreman-mode',role==='foreman');document.body.classList.toggle('request-list-mode',role==='foreman'&&requestLayout==='list');renderNav();const a=scoped(), titles={administrator:'Робочі заявки',manager:'Фінансовий контроль',foreman:'Мій робочий кабінет',pto:'Кабінет ПТО',accountant:'Кабінет бухгалтерії',engineerS:'Головний інженер · Саша',engineerO:'Головний інженер · Олег Шалун'}, desc={administrator:'Заявки, об’єкти, оплати та працівники',manager:'Загальний стан фінансів та заявок по об’єктах',foreman:'Заявки, оплати та звітування за отримані кошти',pto:'Перевірка заявок і звітів прорабів',accountant:'Контроль фактичних видач і залишків до оплати',engineerS:'Заявки вашої команди та об’єкти',engineerO:'Заявки вашої команди та об’єкти'};$('#content').innerHTML='<div class="banner"><div><strong>'+esc(currentUser?.name||'')+' · '+esc(roles[role])+(role==='foreman'&&currentUser?.owner?' · '+esc(currentUser.engineer):'')+'</strong> · '+(currentUser?.ownerMode?(role==='foreman'?'Режим власника — ви дієте від імені обраного прораба, автор дії — керівник':'Режим власника — дії записуються від вашого імені'):(training?'Тестовий реєстр':'Робочий реєстр'))+'</div><button id="refreshState">Оновити дані</button></div>'+ (view==='projects'&&canManageProjects()?projectsPage():view==='payments'&&hasRole('accountant')?paymentPage():view==='teams'&&role==='administrator'?teamPage():view==='posting'&&role!=='foreman'?postingPage(filtered(a)):view==='reports'&&hasRole('pto')?ptoReportsPage(filtered(a)):view==='backup'&&hasRole('manager')?backupPage():role==='foreman'&&view==='dashboard'?foremanHome(a):role==='foreman'&&view==='reports'?foremanReports(a):view==='issued'||view==='reported'?ledger(view,filtered(a)):view==='dashboard'?heading(titles[role],desc[role],newBtn())+metrics(a)+registry(role==='foreman'?''+(training?'Спільні тестові заявки':'Мої заявки')+'':'Загальний реєстр заявок'):view==='history'?heading(headings[view],'Повна історія доступних операцій')+operationHistory(requests):view==='help'?heading(headings[view],'Правила користування системою')+help():heading(view==='registry'&&role==='foreman'?''+(training?'Спільні тестові заявки':'Мої заявки')+'':headings[view],view==='closed'?'Повністю оплачені та закриті заявки':view==='queue'?'Нові заявки, що потребують рішення ПТО':view==='payments'?'Погоджені заявки та фактичні платежі':view==='reports'?'Звіти та залишки до звітування':'Фінансові операції за об’єктами',newBtn())+registry(view==='closed'?'Закриті заявки':'Заявки'));
 $('#numberSort')?.addEventListener('change',e=>{if(!['asc','desc'].includes(e.target.value))return;numberOrder=e.target.value;try{localStorage.setItem('budkontrolNumberOrder',numberOrder)}catch{}if(role==='foreman'&&view==='reports')render();else refreshRows()});$('#search')?.addEventListener('input',e=>{query=e.target.value;refreshRows()});$('#objectFilter')?.addEventListener('change',e=>{projectFilter=e.target.value;refreshRows()});$('#statusFilter')?.addEventListener('change',e=>{statusFilter=e.target.value;refreshRows()});$('#personFilter')?.addEventListener('change',e=>{personFilter=e.target.value;refreshRows()});$('#engineerFilter')?.addEventListener('change',e=>{engineerFilter=e.target.value;refreshRows()});$('#paymentDate')?.addEventListener('change',e=>{paymentDate=e.target.value});$('#refreshState')?.addEventListener('click',async()=>{if(busy)return;try{await refresh(true);notify('Дані оновлено.')}catch(e){notify(e.message)}});setupProjectForm();
}
function refreshRows(){if(view==='posting'){refreshPostingRows(filtered(scoped()));return}if(view==='reports'&&hasRole('pto')){$('#rows').innerHTML=postingGroups(filtered(scoped()).flatMap(r=>r.reports.filter(p=>p.state==='pending').map(p=>({r,p}))),true);return}if(view==='issued'||view==='reported'){const rows=ledgerRows(view);$('#rows').innerHTML=ledgerBody(view,rows);$('#rowCount').textContent=rows.length+' операцій';return}let a=filtered(viewRequests());if(view==='payments'&&hasRole('accountant')){$('#rows').innerHTML=paymentRows(a);$('#rowCount').textContent=a.length+' заявок';$('#paymentTotal').textContent=money(sum(a.map(due)));$('#payOverview').innerHTML=paymentOverview(a);return}if(view==='payments'&&$('.pay-summary-grid')){$('.pay-summary-grid').innerHTML=[...new Set(a.map(r=>r.person))].map(p=>'<div class="pay-sum"><span>'+esc(p)+'</span><b>'+money(sum(a.filter(r=>r.person===p).map(due)))+'</b></div>').join('')+'<div class="pay-sum total"><span>Всього</span><b>'+money(sum(a.map(due)))+'</b></div>';}$('#rows').innerHTML=groupedRows(a);$('#rowCount').textContent=a.length+' заявок'}
function notify(message){$('#toast').textContent=message;$('#toast').classList.add('show');clearTimeout(toastTimer);toastTimer=setTimeout(()=>$('#toast').classList.remove('show'),3500)}
function go(v){view=navItems().includes(v)?v:'dashboard';projectFilter=statusFilter=personFilter=engineerFilter=query='';$('.sidebar').classList.remove('open');render()}
function log(r,action){r.history.push({date:now(),actor:people[role],role:roles[role],action})}
function openModal(title,body,wide=false){clearReceiptPreviews();$('#dialog').classList.toggle('wide-work-modal',wide);$('#modal').innerHTML='<div class="modal-head"><h2>'+(training?'<span class="test-tag">ТЕСТ</span> ':'')+title+'</h2><button class="close" aria-label="Закрити" data-act="close">×</button></div>'+body;if(!$('#dialog').open)$('#dialog').showModal()}
function field(label,name,type='text',value='',extra=''){return '<div class="form-field"><label for="f-'+name+'">'+label+'</label><input id="f-'+name+'" name="'+name+'" type="'+type+'" value="'+esc(value)+'" '+extra+'></div>'}
function textField(label,name,val='',required=false){return '<div class="form-field"><label for="f-'+name+'">'+label+'</label><textarea id="f-'+name+'" name="'+name+'" '+(required?'required':'')+'>'+esc(val)+'</textarea></div>'}
function selectField(label,name,options,val=''){return '<div class="form-field"><label for="f-'+name+'">'+label+'</label><select id="f-'+name+'" name="'+name+'">'+options.map(x=>'<option '+(x===val?'selected':'')+'>'+esc(x)+'</option>').join('')+'</select></div>'}
function form(content,submit,handler){return '<form id="actionForm">'+content+'<p class="error" id="formError" role="alert"></p><div class="form-actions"><button type="button" class="btn" data-act="close">Скасувати</button><button type="submit" class="btn primary">'+submit+'</button></div></form>'}
function reviewForm(content,submit,details=''){return '<form id="actionForm">'+content+'<p class="error" id="formError" role="alert"></p><div class="form-actions review-actions"><button type="button" class="btn" data-act="close">Скасувати</button><button type="submit" class="btn primary">'+submit+'</button></div>'+details+'</form>'}
function attachForm(handler){$('#actionForm').addEventListener('submit',async e=>{e.preventDefault();if(busy)return;const f=new FormData(e.target);try{
 if([...e.target.querySelectorAll('[data-photos],[data-receipt-row]')].some(b=>b.reading))throw Error('Дочекайтеся завершення обробки фото.');
 for(const file of e.target.querySelector('[data-photos]')?.photos||[])f.append('files',file);
 await handler(f)}catch(err){const el=$('#formError');if(el)el.textContent=err.message}})}
function filesField(){return '<div class="form-field" data-photos>'+photoControls(true)+'<small class="error" role="status" data-photo-status></small><div class="receipt-photo-grid" data-previews></div><label class="btn photo-picker">Додати документ (PDF, Excel, Word)<input type="file" multiple name="files" accept=".pdf,.xlsx,.docx"></label><small data-docnames></small></div>'}
function files(f){return f.getAll('files').filter(x=>x.name).map(x=>x.name)}
function finish(){throw Error('Використовуйте серверну операцію.')}
function workPhotos(r,edit=false){
 const photos=(r?.attachments||[]).filter(f=>f.imageType);
 if(!photos.length)return '';
 return '<section class="receipt-detail"><h3>Фото заявки</h3><div class="receipt-photo-grid">'+photos.map(f=>'<div>'+photoLink(r,f,f.name)+(edit?'<label class="btn mini danger"><input type="checkbox" style="width:auto" name="removePhoto" value="'+esc(f.key)+'"> Видалити фото</label>':'')+'</div>').join('')+'</div>'+(edit?'<small>Позначені фото буде вилучено після збереження.</small>':'')+'</section>';
}
function requestForm(r){
 if(isReceipt(r))return receiptForm(r);
 if(role!=='foreman'||(r&&!canForemanEdit(r)))return;
 if(!projectChoices(r).length){notify('ПТО або головний інженер має спочатку закріпити об’єкт за вашою командою.');return}const id=r?.id||'після подання',clientId=crypto.randomUUID();openModal(r?(r.stage==='returned'?'Доопрацювання заявки №':'Редагування заявки №')+id:'Нова заявка на роботи',form('<div class="auto-fields">'+[['№ заявки',(r?'№'+id:'Присвоюється сервером')],['ПІБ прораба',people.foreman],['Дата подання',dateFmt(r?.created||now())],['Головний інженер',currentUser?.engineer||engineerOf({person:people.foreman})]].map(([l,v])=>'<div><span>'+l+'</span><b>'+esc(v)+'</b></div>').join('')+'</div>'+selectField('Об’єкт','project',projectChoices(r),r?.project)+field('Виконавець','executor','text',r?.executor||'','required maxlength="100" placeholder="ПІБ або назва бригади"')+(r?.note?'<div class="foreman-return"><b>'+esc(workFlagSummary(r)||'Коментар ПТО')+'</b><p>'+esc(r.note)+'</p></div>':'')+workPhotos(r,true)+workEditor(r)+'<details class="optional-details"'+(r?' open':'')+'><summary>Додаткова інформація (необов’язково)</summary>'+field('Необхідна дата оплати','due','date',r?.due||today(),'required')+textField('Додатковий коментар','description',r?.description||'')+filesField()+'</details>',r?(r.stage==='returned'?'Подати повторно':'Зберегти зміни'):'Подати заявку'),true);
 bindWorks();attachForm(async f=>{const workItems=readWorks(f),executor=String(f.get('executor')||'').trim();if(!executor)throw Error('Вкажіть виконавця.');await perform('/api/operation',requestPayload(r?'edit':'new',r,{clientId,project:f.get('project'),executor,workItems,removePhotos:f.getAll('removePhoto'),description:f.get('description'),due:f.get('due')}),f,'Заявку передано на погодження ПТО.',true)})
}
function detail(r){
 const isOwn=role==='foreman'&&r.own,actions=[];
 if(isOwn){if(canForemanEdit(r))actions.push(['edit',r.stage==='returned'?'Виправити заявку':'Редагувати заявку','primary'],['cancelRequest','Видалити заявку','danger']);if((role!=='foreman'||r.own)&&available(r)>0)actions.push(['report','Подати звіт','primary'])}
 if(hasRole('pto'))actions.push(['ptoEdit','Редагувати заявку',''],['cancelRequest','Видалити заявку','danger']);
 if(hasRole('pto')&&r.stage==='new')actions.push(['approve','Погодити','primary'],['return','На доопрацювання','danger']);
 if(hasRole('accountant')&&r.stage==='approved'&&due(r)>0)actions.push(['pay','Зафіксувати оплату','primary']);
 if(hasRole('accountant')&&refundable(r)>0)actions.push(['refund','Повернення залишку','']);
 if(hasRole('accountant')&&isReceipt(r)&&r.stage==='approved'&&!r.posting)actions.push(['post1c','Проведено в 1С','primary']);
 const buttons=actions.length?'<div class="compact-detail-actions">'+actions.map(x=>'<button class="btn '+x[2]+'" data-act="'+x[0]+'" data-id="'+r.id+'"'+(x[0]==='post1c'?' data-report="receipt"':'')+'>'+x[1]+'</button>').join('')+'</div>':'';
 const records=(arr,formatter)=>arr.length?arr.map(formatter).join(''):'<p class="muted">Немає операцій.</p>';
 const documentLinks=arr=>(arr||[]).map(f=>'<a class="link-button" href="/api/file?id='+r.id+'&amp;key='+encodeURIComponent(f.key)+'">'+esc(f.name)+'</a>').join(' · ');
 const reportRecord=p=>'<div class="entry"><div class="row"><b>'+money(p.amount)+'</b><span class="badge '+(p.state==='accepted'?'closed':p.state==='rejected'?'returned':'report')+'">'+({accepted:'Погоджено',rejected:'На доопрацюванні',pending:'На перевірці',moved:'Перенесено'}[p.state])+'</span>'+(p.state==='accepted'?'<span class="posting-status '+(p.posting?'posted':'waiting')+'">'+(p.posting?'1С: проведено':'1С: очікує')+'</span>':'')+'</div><p>'+esc(p.note||'—')+'</p><p class="muted">Подано '+dateFmt(p.date)+(p.review?' · Рішення '+dateFmt(p.review):'')+'</p>'+(p.files.length?'<p class="muted">Документи: '+(documentLinks(p.attachments)||p.files.map(esc).join(', '))+'</p>':'')+(p.comment?'<p>'+esc(p.comment)+'</p>':'')+(hasRole('pto')&&p.state==='pending'?'<div class="action-list"><button class="btn primary mini" data-act="acceptReport" data-id="'+r.id+'" data-report="'+p.id+'">Погодити звіт</button><button class="btn mini danger" data-act="rejectReport" data-id="'+r.id+'" data-report="'+p.id+'">Доопрацювання</button></div>':'')+(hasRole('accountant')&&!isReceipt(r)&&p.state==='accepted'&&!p.posting?'<button class="btn primary mini" data-act="post1c" data-id="'+r.id+'" data-report="'+esc(p.id)+'">Проведено в 1С</button>':'')+(hasRole('pto')&&!isReceipt(r)&&p.state!=='moved'?'<div class="action-list"><button class="btn mini" data-act="editReport" data-id="'+r.id+'" data-report="'+esc(p.id)+'">Редагувати розписку</button>'+(['accepted','pending'].includes(p.state)?'<button class="btn mini primary" data-act="transferReport" data-id="'+r.id+'" data-report="'+esc(p.id)+'">Перенести розписку</button>':'')+'</div>':'')+'</div>';
 const review=hasRole('pto')?r.reports.filter(p=>p.state==='pending'):[];
 const reportHistory=reportEntries(r).filter(p=>!review.includes(p));
 openModal('Заявка №'+esc(requestNo(r)),
 '<div class="compact-detail-intro"><div><h3>'+esc(r.project)+'</h3><p class="muted">'+esc(r.person)+' · '+esc(engineerOf(r))+' · '+dateFmt(r.created)+'</p><p class="muted">'+esc(workSummary(r))+(isReceipt(r)?'':' · Виконавець: '+esc(r.executor||'—'))+'</p></div>'+badge(r)+'</div>'
 +'<div class="compact-request-amount"><span>Сума заявки <b>'+money(r.amount)+'</b></span>'+(r.stage==='approved'?'<span>Погоджено <b>'+money(r.approved)+'</b></span>':'')+'</div>'
 +buttons+coreSummary(r)
 +(r.legacy?'<div class="notice"><b>Історія Excel</b> · Початковий № '+esc(r.legacy.sourceNumber)+(r.legacy.missingRequired?' · У джерелі бракує даних; потрібна звірка.':'')+(r.legacy.reportDifference?' · Звіт за реєстром: '+money(r.legacy.sourceReported)+'; детальний журнал: '+money(r.legacy.sourceReportDetailTotal)+'. Відмінність збережено.':'')+'</div>':'')
 +(r.note?'<div class="notice'+(workFlagSummary(r)?' work-flag-notice':'')+'">'+(workFlagSummary(r)?'<b>'+esc(workFlagSummary(r))+'</b><p>':'')+esc(r.note)+(workFlagSummary(r)?'</p>':'')+'</div>':'')
 +(!isReceipt(r)?workPhotos(r):'')
 +(review.length?'<section class="pending-review"><h3>Звіти на погодженні</h3>'+review.map(reportRecord).join('')+'</section>':'')
 +(isReceipt(r)?receiptDetails(r,true):'<details class="compact-fold"'+(workFlagSummary(r)?' open':'')+'><summary>Перелік робіт <span>'+worksOf(r).length+' поз.</span></summary>'+workDetails(r)+'</details>')
 +'<details class="compact-fold"><summary>Видачі коштів <span>'+r.payments.length+'</span></summary>'+records(r.payments,p=>'<div class="entry"><div class="row"><span>'+dateFmt(p.date)+'</span><b>'+money(p.amount)+'</b></div><p class="muted">'+esc(p.note||'')+'</p></div>')+'</details>'
 +'<details class="compact-fold"'+(hasRole('pto')&&reportHistory.length?' open':'')+'><summary>Звіти / розписки <span>'+reportHistory.length+'</span></summary>'+records(reportHistory,reportRecord)+'</details>'
 +'<details class="compact-fold"><summary>Додаткова інформація</summary><p class="muted">Потрібна оплата до '+dateFmt(r.due)+'</p>'+(r.description?'<p>'+esc(r.description)+'</p>':'')+(r.files.length?'<p>Документи: '+(documentLinks(r.attachments)||r.files.map(esc).join(', '))+'</p>':'')+'</details>'
 +'<details class="compact-fold"><summary>Історія операцій <span>'+r.history.length+'</span></summary>'+r.history.slice().reverse().map(h=>'<div class="entry"><b>'+esc(h.action)+'</b><p class="muted">'+esc(h.actor)+' · '+timeFmt(h.date)+'</p></div>').join('')+'</details>');
}
function cancelRequestForm(r){
 if(!hasRole('pto')&&!canForemanEdit(r))return;
 const warning=r.stage==='approved'?'<div class="notice"><b>Заявку вже погоджено.</b> Видачі: '+money(paid(r))+'. Звіти: '+money(reported(r))+'. Заявка зникне з робочих підсумків. Видалення не скасовує платежів чи проведень у 1С.</div>':'';
 openModal('Видалити заявку №'+esc(requestNo(r)),form('<div class="notice"><b>'+esc(r.project)+'</b><p>'+esc(workSummary(r))+' · '+money(r.amount)+'</p></div><p>Заявка зникне з робочого реєстру та черги ПТО. Історія операцій збережеться.</p>'+warning,'Видалити заявку'));
 const submit=$('#actionForm button[type="submit"]');if(submit)submit.classList.add('danger');
 attachForm(()=>perform('/api/operation',requestPayload('cancelRequest',r),null,'Заявку видалено.'));
}
function ptoEditForm(r){
 if(!hasRole('pto'))return;
 const legacySimple=r.legacy&&!r.workItems?.length;
 const basic=selectField('Об’єкт','project',[...new Set([r.project,...projects])],r.project)+selectField('Прораб','person',[...new Set([r.person,...members.filter(x=>x.role==='foreman'&&x.active).map(x=>x.name)])],r.person)+field('Дата заявки','created','date',String(r.created||'').slice(0,10))+field('Виконавець','executor','text',r.executor||'')+field('Потрібна оплата до','due','date',r.due||'');
 let items=isReceipt(r)?('<div class="form-field"><label>Категорія</label><select name="receiptType">'+Object.entries(RECEIPT_TYPES).map(([v,l])=>'<option value="'+esc(v)+'" '+(v===r.receiptType?'selected':'')+'>'+esc(l)+'</option>').join('')+'</select></div>')+(r.receipts||[]).map((x,i)=>'<div class="entry"><b>Чек '+(i+1)+'</b> '+(x.photo?'<a href="'+fileUrl(r,x.photo)+'">Фото</a>':'')+field('Сума, грн','receiptAmount'+i,'number',x.amount,'min="0.01" step="0.01" required')+field('Примітка','receiptNote'+i,'text',x.note||'')+'</div>').join(''):legacySimple?field('Назва робіт','title','text',r.title,'required')+field('Сума заявки','amount','number',r.amount,'min="0.01" step="0.01" required'):workEditor(r);
 openModal('Редагування №'+esc(requestNo(r)),form('<div class="notice">Зміни зберігаються в історії. Для погоджених заявок бухгалтерія отримає завдання на звірку в 1С.</div>'+basic+items+(r.stage==='approved'&&!isReceipt(r)?field('Погоджена сума','approved','number',r.approved,'required min="0.01" step="0.01"'):'')+textField('Опис','description',r.description||'')+textField('Примітка ПТО','note',r.note||'')+textField('Причина виправлення','reason','',true),'Зберегти зміни'),true);
 if(!isReceipt(r)&&!legacySimple){bindWorks();}
 attachForm(f=>perform('/api/operation',requestPayload('ptoEdit',r,{project:f.get('project'),person:f.get('person'),created:f.get('created'),due:f.get('due'),executor:f.get('executor'),description:f.get('description'),note:f.get('note'),reason:f.get('reason'),approved:Number(f.get('approved')), ...(isReceipt(r)?{receiptType:f.get('receiptType'),receipts:r.receipts.map((x,i)=>({amount:Number(f.get('receiptAmount'+i)),note:f.get('receiptNote'+i)}))}:legacySimple?{title:f.get('title'),amount:Number(f.get('amount'))}:{workItems:readWorks(f)})}),null,'Зміни збережено.',true));
}
function reportEditForm(r,id){
 const p=r.reports.find(x=>x.id===id);if(!hasRole('pto')||!p||p.state==='moved')return;
 openModal('Виправити розписку · №'+esc(requestNo(r)),form('<div class="notice">Попередні дані зберігаються. Якщо звіт погоджено, бухгалтерія отримає завдання на звірку.</div>'+field('Сума розписки','amount','number',p.amount,'required min="0.01" step="0.01"')+field('Дата розписки','date','date',String(p.date||'').slice(0,10))+textField('Примітка','note',p.note||'')+textField('Причина виправлення','reason','',true),'Зберегти'));
 attachForm(f=>perform('/api/operation',requestPayload('editReport',r,{reportId:id,amount:Number(f.get('amount')),date:f.get('date'),note:f.get('note'),reason:f.get('reason')}),null,'Розписку виправлено.',true));
}
function transferForm(r,id){
 const p=r.reports.find(x=>x.id===id);if(!hasRole('pto')||!p||!['accepted','pending'].includes(p.state))return;
 const candidates=requests.filter(x=>x.id!==r.id&&!isReceipt(x)&&x.stage==='approved'&&!x.legacy?.missingRequired).sort((a,b)=>(a.person!==r.person)-(b.person!==r.person)||teamSort(a,b));
 if(!candidates.length){notify('Немає інших погоджених заявок.');return}
 let count=2;
 function rows(){return Array.from({length:count},(_,i)=>'<div class="entry"><label>Заявка '+(i+1)+'<select name="target'+i+'" aria-label="Заявка '+(i+1)+'"><option value="">Не вибрано</option>'+candidates.map(x=>'<option value="'+x.id+'">№'+esc(requestNo(x))+' · '+esc(x.person)+' · '+esc(x.project)+' · '+esc(workSummary(x))+'</option>').join('')+'</select></label>'+field('Сума, грн','part'+i,'number','','min="0.01" step="0.01"')+'</div>').join('')}
 openModal('Перенести розписку · №'+esc(requestNo(r)),form('<div class="notice"><b>Сума: '+money(p.amount)+'</b> · Дата '+dateFmt(p.date)+'<p>Розподіліть повну суму між однією або кількома заявками. Бухгалтерія отримає завдання на коригування в 1С.</p></div><div id="transferRows">'+rows()+'</div><button class="btn mini" type="button" id="addAllocation">+ Додати заявку</button><p><label><input type="checkbox" name="crossForeman"> Дозволяю перенести документи до іншого прораба</label></p>'+textField('Причина перенесення','reason','',true),'Перенести'),true);
 $('#addAllocation').addEventListener('click',()=>{if(count>=10)return;const old=new FormData($('#actionForm'));count++;$('#transferRows').innerHTML=rows();for(let i=0;i<count-1;i++){const a=$('[name="target'+i+'"]'),b=$('[name="part'+i+'"]');if(a)a.value=old.get('target'+i)||'';if(b)b.value=old.get('part'+i)||'';}});
 attachForm(f=>{const targets=[];for(let i=0;i<count;i++){const raw=f.get('target'+i),val=f.get('part'+i);if(!raw&&!val)continue;const x=candidates.find(t=>t.id===Number(raw));if(!x||!(Number(val)>0))throw Error('Заповніть заявку та суму.');targets.push({id:x.id,version:x.version,amount:Number(val)});}if(round(sum(targets.map(x=>x.amount)))!==round(p.amount))throw Error('Розподіл має точно дорівнювати '+money(p.amount));return perform('/api/operation',requestPayload('transferReport',r,{reportId:id,targets,reason:f.get('reason'),crossForeman:f.get('crossForeman')==='on'}),null,'Розписку перенесено. Бухгалтерію повідомлено.',true)});
}
function correct1cForm(r,id){const c=(r.corrections||[]).find(x=>x.id===id);if(!hasRole('accountant')||!c||c.posting)return;openModal('Підтвердити коригування в 1С',form('<div class="notice">'+esc(c.detail)+'</div><p>'+esc(c.reason)+'</p>'+field('Номер документа 1С (необов’язково)','reference','text','','maxlength="120"'),'Підтвердити'));attachForm(f=>perform('/api/operation',requestPayload('correct1c',r,{correctionId:id,reference:f.get('reference')}),null,'Коригування в 1С підтверджено.'));}
function actForm(action,r,pid){const isOwn=role==='foreman'&&r.own, p=r.reports.find(x=>x.id===pid);let title,fields,submit,handler;
 const amt=(label,max,value=max)=>field(label,'amount','number',value,'required min="0.01" step="0.01" max="'+max+'"');const getAmount=(f,max)=>{const a=round(Number(f.get('amount')));if(!(a>0&&a<=max))throw Error('Сума має бути від 0,01 до '+money(max));return a};
 if(action==='approve'&&hasRole('pto')&&r.stage==='new'){title='Погодження заявки';fields=(isReceipt(r)?'<div class="notice">Погодження всіх '+r.receipts.length+' чеків на <b>'+money(r.amount)+'</b>. Після погодження звіт буде створено автоматично та передано в бухгалтерію для проведення в 1С. Якщо суми не збігаються — поверніть заявку.</div>':amt('Погоджена сума, грн',r.amount))+textField('Коментар ПТО','note')+workReviewPicker(r);submit=isReceipt(r)?'Погодити чеки':'Погодити';handler=f=>perform('/api/operation',requestPayload('approve',r,{amount:isReceipt(r)?r.amount:getAmount(f,r.amount),note:f.get('note'),workFlags:readWorkFlags(f)}),null,isReceipt(r)?'Чеки погоджено. Передано до бухгалтерії та 1С.':'Заявку передано на оплату.',true)}
 else if(action==='return'&&hasRole('pto')&&r.stage==='new'){title='❗ Повернення заявки';fields=textField('Що потрібно виправити?','note','',true)+workReviewPicker(r);submit='Повернути прорабу';handler=f=>perform('/api/operation',requestPayload('return',r,{note:f.get('note'),workFlags:readWorkFlags(f)}),null,'Заявку повернуто прорабу.',true)}
 else if(action==='pay'&&hasRole('accountant')&&r.stage==='approved'&&due(r)>0){title='Фіксація оплати';fields='<div class="notice">Залишок до оплати: '+money(due(r))+'</div>'+fullCheck('modal')+amt('Фактична сума оплати, грн',due(r))+field('Дата оплати','date','date',today(),'required max="'+today()+'"')+selectField('Спосіб оплати','method',['Безготівково','Готівка'])+textField('Коментар / номер документа','note');submit='Зберегти оплату';handler=f=>perform('/api/operation',requestPayload('pay',r,{amount:f.has('payFull')?due(r):getAmount(f,due(r)),date:f.get('date'),method:f.get('method'),note:f.get('note')}),null,'Оплату зафіксовано.',true)}
 else if(action==='report'&&isOwn&&(role!=='foreman'||r.own)&&available(r)>0){title='Новий звіт по заявці';fields='<div class="notice">Доступно для звітування: '+money(available(r))+'<br>Отримав: '+money(paid(r))+(due(r)>0?'<br>Звіт можна подати до оплати.':'')+'</div>'+amt('Фактично витрачено, грн',available(r))+textField('Коментар (необов’язково)','note')+filesField();submit='Передати звіт у ПТО';handler=f=>perform('/api/operation',requestPayload('report',r,{amount:getAmount(f,available(r)),note:f.get('note')}),f,'Звіт передано на перевірку.')}
 else if((action==='acceptReport'||action==='rejectReport')&&hasRole('pto')&&p?.state==='pending'){let accept=action==='acceptReport';title=accept?'Погодження звіту':'Повернення звіту';fields='<div class="notice">Сума звіту: '+money(p.amount)+'</div>'+textField('Коментар ПТО','note','',!accept);submit=accept?'Погодити звіт':'Повернути звіт';handler=f=>perform('/api/operation',requestPayload(action,r,{reportId:p.id,note:f.get('note')}),null,accept?'Звіт погоджено.':'Звіт повернуто.',true)}
 else if(action==='refund'&&hasRole('accountant')&&refundable(r)>0){title='Повернення залишку';fields=amt('Сума повернених коштів',refundable(r))+field('Дата повернення','date','date',today(),'required max="'+today()+'"')+textField('Підстава','note','',true);submit='Зафіксувати повернення';handler=f=>perform('/api/operation',requestPayload('refund',r,{amount:getAmount(f,refundable(r)),date:f.get('date'),note:f.get('note')}),null,'Повернення зафіксовано.',true)}
 if(!handler)return;const reviewDetails=isReceipt(r)?receiptDetails(r,true):['approve','return'].includes(action)?'':p&&['acceptReport','rejectReport'].includes(action)?'<section class="receipt-detail"><h3>Документи звіту</h3>'+((p.attachments||[]).map(x=>'<a class="btn mini" href="'+fileUrl(r,x)+'">'+esc(x.name)+'</a>').join(' ')||'<p class="muted">Немає документів.</p>')+(p.note?'<p>'+esc(p.note)+'</p>':'')+'</section>':'<details class="review-works"><summary>Переглянути '+worksOf(r).length+' позицій робіт</summary>'+workDetails(r)+'</details>';openModal(title,reviewForm('<div class="compact-op"><b>№'+esc(requestNo(r))+' · '+esc(r.project)+'</b><div class="muted">'+esc(r.person)+' · '+esc(workSummary(r))+'</div></div>'+fields,submit,reviewDetails),isReceipt(r)||['approve','return'].includes(action));attachForm(handler)
}
function exportCSV(){const rows=[['№ заявки','Головний інженер','Прораб','Виконавець','Назва об’єкта','Дата заявки','Тип заявки','Назва роботи / чеки','Одиниця виміру','Кількість','Ціна за од.','Сума за роботу','Сума заявки','Погоджено','Отримав','Дата останньої видачі','Треба отримати','Відзвітував','Дата погодження останнього звіту','Треба відзвітувати','Статус','Проведення 1С'],...filtered(viewRequests()).map(r=>[requestNo(r),engineerOf(r),r.person,r.executor||'',r.project,dateFmt(r.created),isReceipt(r)?receiptLabel(r):'Роботи',isReceipt(r)?(r.receipts||[]).length+' чеків':worksOf(r).map(w=>w.title).join(' | '),worksOf(r).map(w=>w.unit||'').join(' | '),worksOf(r).map(w=>w.quantity??'').join(' | '),worksOf(r).map(w=>w.price??'').join(' | '),worksOf(r).map(w=>lineAmount(w)??'').join(' | '),r.amount,r.approved,paid(r),dateFmt(r.payments.at(-1)?.date),r.stage==='approved'?due(r):'',reported(r),dateFmt(isReceipt(r)?r.review:r.reports.filter(x=>x.state==='accepted').at(-1)?.review),outstanding(r),statuses[status(r)],postingEntries(r).length?(postingEntries(r).every(p=>p.posting)?'Проведено':'Очікує'):''])];let csv='\ufeff'+rows.map(row=>row.map(v=>{let s=String(v);if(/^[=+\-@\t\r]/.test(s))s="'"+s;return '"'+s.replaceAll('"','""')+'"'}).join(';')).join('\r\n');let url=URL.createObjectURL(new Blob([csv],{type:'text/csv;charset=utf-8'})),a=document.createElement('a');a.href=url;a.download='budkontrol-reiestr.csv';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);notify('Реєстр експортовано у CSV.')}
function exportLedger(){const type=view,rows=ledgerRows(type),data=[['Дата','№ заявки','Прораб','Назва об’єкта','Сума','Примітка / кому за що','Поточний залишок'],...rows.map(({r,x})=>[dateFmt(x.date),requestNo(r),r.person,r.project,x.amount,x.note,type==='issued'?due(r):outstanding(r)])];const csv='\ufeff'+data.map(row=>row.map(v=>{let s=String(v??'');if(/^[=+\-@\t\r]/.test(s))s="'"+s;return '"'+s.replaceAll('"','""')+'"'}).join(';')).join('\r\n');let url=URL.createObjectURL(new Blob([csv],{type:'text/csv;charset=utf-8'})),a=document.createElement('a');a.href=url;a.download='budkontrol-'+type+'.csv';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);notify('Журнал експортовано у CSV.')}
document.addEventListener('click',e=>{
 const layout=e.target.closest('button[data-layout]');if(layout){requestLayout=layout.dataset.layout;try{localStorage.setItem('budkontrolRequestLayout',requestLayout)}catch{}render();return}
 const mode=e.target.closest('button[data-posting-mode]');if(mode&&currentUser){postingMode=mode.dataset.postingMode;render();return}

 const b=e.target.closest('button[data-view],button[data-act],button[data-open]');if(!currentUser)return;
 if(!b){const card=role==='foreman'&&e.target.closest('[data-foreman-request]');if(card&&!busy){const r=scoped().find(r=>r.id===Number(card.dataset.foremanRequest));if(r){if((role!=='foreman'||r.own)&&available(r)>0)actForm('report',r);else detail(r);}}return}
 if(b.dataset.view){go(b.dataset.view);return}if(b.dataset.open){let r=scoped().find(r=>r.id===Number(b.dataset.open));if(r)detail(r);return}
 const a=b.dataset.act,r=scoped().find(r=>r.id===Number(b.dataset.id));if(a==='staff')staffForm(staff.find(p=>p.id===Number(b.dataset.id)));else if(a==='close')$('#dialog').close();else if(a==='new'||a==='newWorks')requestForm();else if(a==='newReceipt')receiptForm(null,b.dataset.receiptType);else if(a==='edit'&&r)requestForm(r);else if(a==='cancelRequest'&&r)cancelRequestForm(r);else if(a==='ptoEdit'&&r)ptoEditForm(r);else if(a==='editReport'&&r)reportEditForm(r,b.dataset.report);else if(a==='transferReport'&&r)transferForm(r,b.dataset.report);else if(a==='correct1c'&&r)correct1cForm(r,b.dataset.report);else if(a==='postingDetail'&&r)postingDetail(r,b.dataset.report);else if(a==='post1c'&&r)confirmPosting(r,b.dataset.report);else if(a==='inlinePay'&&r)saveInlinePayment(r);else if(a==='backupJson'&&hasRole('manager'))downloadBackupJson();else if(a==='backupExcel'&&hasRole('manager'))downloadBackupExcel();else if(a==='backupNow'&&hasRole('manager'))createBackup();else if(a==='export')exportCSV();else if(a==='exportLedger')exportLedger();else if(r)actForm(a,r,b.dataset.report)
});
document.addEventListener('input',e=>{if(e.target.dataset?.pay)paymentDrafts[e.target.dataset.pay]=e.target.value});
$('#menuToggle').addEventListener('click',()=>$('.sidebar').classList.toggle('open'));$('#dialog').addEventListener('click',e=>{if(e.target===$('#dialog'))$('#dialog').close()});$('#dialog').addEventListener('close',clearReceiptPreviews);
let editing=null;
let token=sessionStorage.getItem('bkSession'),last='',busy=false,seq=0;
function clearSession(){sessionStorage.removeItem('bkPreviousTest');sessionStorage.removeItem('bkSession');sessionStorage.removeItem('bkRole');location.reload()}
async function api(url,data){
 const res=await fetch(url,{method:data?'POST':'GET',cache:'no-store',headers:{'X-Web-Session':token||'','X-Test-Role':sessionStorage.getItem('bkRole')||'','Content-Type':'application/json'},body:JSON.stringify(data)});
 if(res.status===403&&url==='/api/office'&&sessionStorage.getItem('bkRole')){clearSession();throw Error('Тестовий доступ завершено')}
 if(res.status===401&&token){clearSession();throw Error('Сесія завершена')}
 const obj=await res.json();if(!res.ok)throw Object.assign(Error(obj.error||'Помилка сервера'),{status:res.status});return obj
}
document.addEventListener('click',openAdminChat);
function openAdminChat(e){
 const link=e.target.closest?.('a[data-admin-chat]');
 const app=window.Telegram?.WebApp;
 if(link&&link.href.startsWith('https://t.me/')&&app?.openTelegramLink){
  try{app.openTelegramLink(link.href);e.preventDefault()}catch{}
 }
}
async function refresh(force=false){
 const n=++seq,x=await api('/api/office');
 if(seq!==n)return;
 const key=JSON.stringify([x.user,x.requests,x.projects,x.directory,x.staff,x.members,x.contacts]);
 if(last&&role!==x.user.role){location.reload();return}
 if(!force&&(busy||editing||fullPayments.size||$('#dialog').open||document.activeElement.matches('input,textarea,select')||Array.from(document.querySelectorAll('[data-pay]')).some(el=>el.value)))return;
 if(force||last!==key){
 if(last&&role!==x.user.role){location.reload();return}
 training=!!x.user.tester;
 document.body.classList.toggle('training',training);
 role=x.user.role;people[role]=x.user.name;
 $('#problem').onclick=()=>openModal('Сповістити про проблему','<p>Оберіть адміністратора, щоб відкрити чат у Telegram.</p><div style="display:grid;gap:10px">'+((x.contacts||[]).map(c=>{
   const handle=/^[a-zA-Z0-9_]{1,32}$/.test(c.username)?c.username:'';
   const url=handle?'https://t.me/'+handle:'tg://user?id='+encodeURIComponent(c.id);
   return '<a data-admin-chat class="btn" style="text-decoration:none;padding:14px;justify-content:space-between" href="'+url+'">'+esc(c.name)+' <span>'+(handle?'@'+handle:'Telegram')+' ↗</span></a>'
 }).join('')||'Немає доступних адміністраторів.')+'</div>');
 currentUser=x.user;members=x.members||[];staff=x.staff||[];requests=x.requests;directory=x.directory;projectCatalog=x.projects;projects=x.projects.map(p=>p.name);

 const picker=$('#role'),testPicker=$('#testRole'),admin=x.user.office_admin;
 const showRoles=!!admin&&!training&&role==='administrator';
 const enterAdmin=$('#enterAdmin');
 enterAdmin.style.display=admin&&!showRoles?'flex':'none';
 enterAdmin.onclick=()=>{if(admin)switchMode('administrator')};
 picker.hidden=picker.disabled=!admin;
 testPicker.hidden=testPicker.disabled=!showRoles;
 picker.innerHTML=admin?((training?'<option disabled value="training">Тест · '+esc(roles[role])+'</option>':'')+(!training&&role!=='administrator'&&role!=='pto'?'<option disabled value="working">'+esc(roles[role])+'</option>':'')+'<option value="officePto">ПТО</option><option value="administrator">Адміністратор</option><option value="selfRole">Змінити мою роль…</option>'):'';
 testPicker.innerHTML=showRoles?'<option value="">Тестова роль</option>'+Object.entries(roles).filter(([v])=>v!=='administrator').map(([v,n])=>'<option value="'+v+'">Тест · '+n+'</option>').join(''):'';
 function resetMenus(){
   picker.value=training?'training':role==='pto'?'officePto':role==='administrator'?'administrator':'working';
   testPicker.value='';
 }
 resetMenus();
 function switchMode(next,editSelf=false){
   if(busy||((fullPayments.size||[...document.querySelectorAll('[data-pay]')].some(el=>el.value))&&!confirm('Незбережені суми буде втрачено. Змінити роль?'))){resetMenus();return}
   if(training)sessionStorage.setItem('bkPreviousTest',role);
   if(editSelf)sessionStorage.setItem('bkOpenSelf',String(currentUser.tg_id));
   sessionStorage.setItem('bkRole',next);location.reload();
 }
 picker.onchange=()=>{
   if(picker.value!=='selfRole')return switchMode(picker.value);
   resetMenus();if(!showRoles)return switchMode('administrator',true);staffForm(staff.find(p=>p.id===currentUser.tg_id));
 };
 testPicker.onchange=()=>{if(testPicker.value)switchMode(testPicker.value)};
 const mode=$('#registerMode'),toggle=$('#switchRegister');
 mode.hidden=!showRoles&&!(training&&(admin||!x.user.training_only));
 mode.dataset.live=String(!training);
 $('#modeInfo').textContent=training?'Тестові заявки':roles[role]+' · Робочі дані';
 toggle.textContent=training?'Повернутися до роботи':'До тестових заявок';
 toggle.onclick=()=>switchMode(training?(admin?'administrator':''):sessionStorage.getItem('bkPreviousTest')||'foreman');
 $('#who').textContent=(x.user.tester?'🟥 ТЕСТ · ':'')+x.user.name+' · '+roles[role];
 render();last=key;
 if(showRoles&&sessionStorage.getItem('bkOpenSelf')===String(currentUser.tg_id)){
  sessionStorage.removeItem('bkOpenSelf');
  staffForm(staff.find(p=>p.id===currentUser.tg_id));
 }

 $('#login').hidden=true;$('.shell').style.display='';
 }
 $('#sync').textContent='Оновлено '+new Date().toLocaleTimeString('uk-UA')
}
async function send(body,url='/api/action'){
 if(busy)return;busy=true;seq++;
 try{
 const result=await api(url,body);
 if(body.action==='staff'&&body.newRole!=='keep'&&body.id===currentUser.tg_id){sessionStorage.removeItem('bkRole');location.reload();return}
 $('#dialog').close();paymentDrafts={};last='';
 try{await refresh(true);notify(result.id?'Заявка №'+result.id+' збережена':'Збережено')}catch{notify('Збережено. Оновіть сторінку.')}
 }catch(e){if($('#dialog').open&&$('#formError'))$('#formError').textContent=e.message;else notify(e.message)}
 finally{busy=false}
}
$('#login').onsubmit=async e=>{
 e.preventDefault();
 try{token=(await api('/api/login',{code:$('#code').value.trim()})).token;for(const k of ['bkRole','bkPreviousTest','miniStamp'])sessionStorage.removeItem(k);sessionStorage.setItem('bkSession',token);$('#code').value='';await refresh(true)}
 catch(e){$('#error').textContent=e.message}
};
$('#logout').onclick=async()=>{try{await api('/api/logout',{})}finally{
 if(inMini){for(const k of ['bkSession','bkRole','bkPreviousTest','miniStamp'])sessionStorage.removeItem(k);location.replace('/');window.Telegram?.WebApp?.close()}else clearSession()
}};
function poll(){if(token&&!busy&&!document.hidden)refresh().catch(()=>{$('#sync').textContent='Зв’язок втрачено';$('#error').textContent='Сервер недоступний'})}
const initData=typeof location==='undefined'?'':new URLSearchParams(location.hash.slice(1)).get('tgWebAppData');
const inMini=!!initData;
function fillBrowserLogin(){
 if(typeof location==='undefined'||!location.hash.startsWith('#login='))return false;
 const code=location.hash.slice(7);
 history.replaceState(null,'',location.pathname+location.search);
 if(!/^[a-f0-9]{16}$/.test(code))return false;
 token=null;
 $('#code').value=code;
 $('#login').hidden=false;
 return true;
}
async function startMini(){
 document.body.classList.add('in-mini');
 $('#login').hidden=true;
 const stamp=new URLSearchParams(initData).get('hash');
 if(!token||!stamp||sessionStorage.getItem('miniStamp')!==stamp){
  token=null;
  for(const k of ['bkSession','bkRole','bkPreviousTest','miniStamp'])sessionStorage.removeItem(k);
  const x=await api('/api/mini',{initData});
  token=x.token;sessionStorage.setItem('bkSession',token);sessionStorage.setItem('miniStamp',stamp);
 }
 await refresh(true);
}
if(inMini)startMini().catch(e=>{$('#login').hidden=false;$('#error').textContent=e.message});else if(!fillBrowserLogin())poll();
setInterval(poll,10000);document.addEventListener('visibilitychange',poll);

function requestHeaders(){return {'X-Web-Session':token||'','X-Test-Role':sessionStorage.getItem('bkRole')||''}}
async function perform(path,p,fd,message,open=false){
 if(busy)return;
 busy=true;seq++;
 try{
  const files=fd?.getAll('files').filter(f=>f.size&&f.name)||[];
  if(files.length>15||files.some(f=>f.size>8000000)||sum(files.map(f=>f.size))>30000000)throw Error('До 15 файлів, 8 МБ кожен і 30 МБ разом.');
  p._uploads=await Promise.all(files.map(f=>new Promise((resolve,reject)=>{
    const reader=new FileReader();reader.onload=()=>resolve({name:f.name,data:reader.result.split(',')[1]});reader.onerror=()=>reject(Error('Не вдалося прочитати файл'));reader.readAsDataURL(f)
  })));
  const result=await api(path,p);
  endEdit();
  $('#dialog').close();last='';delete paymentDrafts[p.id];
  try{await refresh(true);if(open&&result.id){const r=scoped().find(r=>r.id===result.id);if(r)detail(r)}notify(message)}
  catch{notify('Збережено. Оновіть сторінку.')}
  return result
 }catch(e){
  if(e.status===409){$('#dialog').close();await refresh(true).catch(()=>{})}
  if($('#formError'))$('#formError').textContent=e.message;notify(e.message)
 }finally{busy=false}
}
async function documentBlob(url){
 const response=await fetch(url,{headers:requestHeaders(),cache:'no-store'});
 if(!response.ok)throw Error('Файл недоступний');
 return response.blob()
}
document.addEventListener('click',async e=>{
 const link=e.target.closest('a[href^="/api/file?"]');
 const local=e.target.closest('[data-previews] img,.receipt-file-state img');
 if(!link&&!local)return;
 e.preventDefault();
 const viewer=document.createElement('dialog');
 viewer.className='photo-screen';
 viewer.setAttribute('aria-label','Перегляд фото');
 viewer.innerHTML='<div class="photo-canvas"><p role="status">Завантаження…</p></div><button type="button" autofocus><span aria-hidden="true">×</span> Закрити</button>';
 const pane=viewer.querySelector('.photo-canvas');
 let objectUrl;
 viewer.querySelector('button').onclick=()=>viewer.close();
 viewer.onclose=()=>{if(objectUrl)URL.revokeObjectURL(objectUrl);viewer.remove()};
 document.body.append(viewer);viewer.showModal();
 try{
  const blob=link?await documentBlob(link.href):null;
  if(!viewer.open)return;
  if(blob&&!blob.type.startsWith('image/')){
   viewer.close();fileDownload(blob,link.textContent.trim()||'Документ');return
  }
  const img=document.createElement('img');
  img.alt='Фото';
  img.onerror=()=>{pane.textContent='Не вдалося відкрити фото.'};
  img.onload=()=>{if(viewer.open){pane.replaceChildren(img);enablePhotoZoom(pane,img)}};
  img.src=blob?(objectUrl=URL.createObjectURL(blob)):local.src;
 }catch(err){if(viewer.open)pane.textContent=err.message}
});
if(typeof MutationObserver!=='undefined')new MutationObserver(()=>{
 for(const img of document.querySelectorAll('img[data-private]')){
  const path=img.dataset.private;delete img.dataset.private;
  documentBlob(path).then(blob=>{
   if(!img.isConnected)return;
   img.src=URL.createObjectURL(blob);receiptPreviewUrls.add(img.src)
  }).catch(()=>{img.alt='Фото недоступне'})
 }
}).observe(document.body,{childList:true,subtree:true});

// Only announce active editors. Viewing a request never marks it as being edited.
function announceEdit(kind,id,host){
 if(!host||!id||!token)return;
 if(editing?.host===host&&editing.id===id)return;
 endEdit();
 const banner=document.createElement('div');
 banner.className='notice';banner.hidden=true;banner.setAttribute('role','status');
 banner.style.cssText='background:#fff3cd;color:#794800;border:1px solid #e6bb55;padding:9px;border-radius:8px;white-space:normal';
 host.prepend(banner);
 const state=editing={host,id,banner,data:{kind,id,tab:crypto.randomUUID()}};
 const check=async()=>{
  if(editing!==state)return;
  if(!host.isConnected||host.closest('dialog:not([open])'))return endEdit();
  if(state.pending)return;
  state.pending=true;
  try{
   const res=await fetch('/api/editors',{method:'POST',headers:requestHeaders(),body:JSON.stringify(state.data)});
   if(!res.ok)throw Error();
   const {names}=await res.json();
   if(state!==editing)return;
   banner.textContent=names.length?'⚠️ Зараз '+(names.length===1?'редагує':'редагують')+': '+names.join(', ')+'. Перед збереженням узгодьте зміни.':'';
   banner.hidden=!names.length;
  }catch{banner.textContent='Не вдалося перевірити, хто ще редагує запис.';banner.hidden=false}
  finally{state.pending=false}
 };
 state.timer=setInterval(check,5000);check();
}
function endEdit(){
 const old=editing;if(!old)return;
 editing=null;clearInterval(old.timer);old.banner.remove();
 fetch('/api/editors',{method:'POST',headers:requestHeaders(),body:JSON.stringify({...old.data,leave:true}),keepalive:true}).catch(()=>{});
}
if(typeof window!=='undefined'){
 window.addEventListener('pagehide',endEdit);
 $('#dialog').addEventListener('close',endEdit);
 document.addEventListener('click',e=>{
  const btn=e.target.closest('button[data-act][data-id]');
  if(btn&&['edit','cancelRequest','ptoEdit','editReport','transferReport','correct1c','post1c','approve','return','report','acceptReport','rejectReport','refund','pay'].includes(btn.dataset.act)&&$('#dialog').open)
   announceEdit('request',Number(btn.dataset.id),$('#dialog #actionForm'));
  if(editing&&!editing.host.isConnected)endEdit();
 });
 document.addEventListener('focusin',e=>{
  const form=e.target.closest('form[data-project-assign]');
  const id=Number(e.target.dataset.pay||e.target.dataset.full);
  if(form)announceEdit('project',form.dataset.projectAssign,form.parentElement);
  else if(id)announceEdit('request',id,e.target.closest('td'));
  else if(editing&&!editing.host.closest('dialog')&&!editing.host.contains(e.target))endEdit();
 });
}

function enablePhotoZoom(pane,img){
 const points=new Map();
 let zoom=1,x=0,y=0,tap=null;
 img.draggable=false;
 function draw(){
  const w=pane.clientWidth,h=pane.clientHeight;
  const fit=Math.min(w/img.naturalWidth,h/img.naturalHeight);
  const bound=(v,limit)=>Math.max(-limit,Math.min(limit,v));
  x=bound(x,Math.max(0,(img.naturalWidth*fit*zoom-w)/2));
  y=bound(y,Math.max(0,(img.naturalHeight*fit*zoom-h)/2));
  img.style.transform='translate('+x+'px,'+y+'px) scale('+zoom+')';
  pane.classList.toggle('zoom',zoom>1);
 }
 function gesture(){
  const [a,b]=points.values(),rect=pane.getBoundingClientRect();
  return {x:(a.x+b.x)/2-rect.left-rect.width/2,y:(a.y+b.y)/2-rect.top-rect.height/2,d:Math.max(1,Math.hypot(a.x-b.x,a.y-b.y))};
 }
 function scaleAt(from,to,next){
  next=Math.max(1,Math.min(6,next));
  x=to.x+(x-from.x)*next/zoom;
  y=to.y+(y-from.y)*next/zoom;
  zoom=next;draw();
 }
 pane.onpointerdown=e=>{
  if(e.button!==0||points.size>=2)return;
  pane.setPointerCapture(e.pointerId);
  const p={x:e.clientX,y:e.clientY};
  points.set(e.pointerId,p);
  tap=points.size===1?p:null;
 };
 pane.onpointermove=e=>{
  const old=points.get(e.pointerId);if(!old)return;
  const before=points.size===2?gesture():null;
  const p={x:e.clientX,y:e.clientY};
  points.set(e.pointerId,p);
  if(tap&&Math.hypot(p.x-tap.x,p.y-tap.y)>6)tap=null;
  if(before){
   const after=gesture();
   scaleAt(before,after,zoom*after.d/before.d);
  }else if(zoom>1){x+=p.x-old.x;y+=p.y-old.y;draw()}
 };
 pane.onpointerup=pane.onpointercancel=pane.onlostpointercapture=e=>{
  if(!points.delete(e.pointerId))return;
  if(tap&&e.type==='pointerup'){
   const rect=pane.getBoundingClientRect();
   const center={x:tap.x-rect.left-rect.width/2,y:tap.y-rect.top-rect.height/2};
   scaleAt(center,center,zoom>1?1:2);
  }
  tap=null;
 };
 if(typeof ResizeObserver!=='undefined'){
  const observer=new ResizeObserver(draw);
  observer.observe(pane);
  pane.closest('dialog').addEventListener('close',()=>observer.disconnect(),{once:true});
 }
}
