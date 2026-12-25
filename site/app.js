
'use strict';
const $=s=>document.querySelector(s), money=n=>new Intl.NumberFormat('uk-UA',{maximumFractionDigits:2}).format(n)+' ₴', esc=x=>String(x??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c])), round=n=>Math.round(n*100)/100;
const roles={administrator:'Адміністратор',foreman:'Прораб',pto:'ПТО',accountant:'Бухгалтерія',manager:'Керівник',engineerS:'Гол. інженер · Саша',engineerO:'Гол. інженер · Олег'}, people={};
const today=()=>new Date().toLocaleDateString('sv-SE',{timeZone:'Europe/Kyiv'}), now=()=>new Date().toISOString(), dateFmt=s=>s?new Intl.DateTimeFormat('uk-UA',{day:'2-digit',month:'2-digit',year:'numeric',timeZone:'Europe/Kyiv'}).format(new Date(s.length===10?s+'T12:00:00Z':s)):'—', timeFmt=s=>new Intl.DateTimeFormat('uk-UA',{day:'2-digit',month:'2-digit',year:'numeric',hour:'2-digit',minute:'2-digit',timeZone:'Europe/Kyiv'}).format(new Date(s)), day=(d)=>'2026-12-'+String(d).padStart(2,'0')+'T09:00:00Z';
const storeKey='budkontrol-demo-v1',projectKey='budkontrol-projects-v1';
let projectCatalog=[], requests=[], directory=[];
let projects=projectCatalog.map(p=>p.name);
const canManageProjects=()=>['manager','pto','engineerS','engineerO'].includes(role);
const activeEngineer=()=>role==='engineerS'?'Саша':role==='engineerO'?'Олег':null;
const teamClass=e=>e==='Саша'?'team-sasha':e==='Олег'?'team-oleg':'team-other';
const quantityFmt=n=>Number.isFinite(n)&&n>0?new Intl.NumberFormat('uk-UA',{maximumFractionDigits:12}).format(n):'—';
const WORK_LIMIT=15;
const worksOf=r=>Array.isArray(r?.workItems)&&r.workItems.length?r.workItems:r?.title?[{title:r.title,unit:r.unit||'',quantity:r.quantity??null,price:null}]:[];
const lineAmount=w=>Number.isFinite(w.price)&&Number.isFinite(w.quantity)?Math.round(w.quantity*Math.round(w.price*100))/100:null;
const pricedTotal=items=>items.reduce((a,w)=>a+Math.round((lineAmount(w)??0)*100),0)/100;
const workVolume=r=>{const w=worksOf(r);return w.length>1?w.length+' позицій':w[0]?.unit&&Number.isFinite(w[0]?.quantity)&&w[0].quantity>0?quantityFmt(w[0].quantity)+' '+w[0].unit:'не вказано'};
const volumeLine=r=>'<p class="work-volume"><span>'+(worksOf(r).length>1?'Роботи:':'Обсяг:')+'</span> <b>'+esc(workVolume(r))+'</b></p>';
const workSummary=r=>worksOf(r).length>1?worksOf(r)[0].title+' та ще '+(worksOf(r).length-1):r.title;
function workDetails(r){const w=worksOf(r);return '<section class="work-detail"><h3>Перелік робіт ('+w.length+')</h3><div class="work-detail-scroll"><table><thead><tr><th>№</th><th>Назва роботи</th><th>Од. виміру</th><th>Кількість</th><th>Ціна за од.</th><th>Сума</th></tr></thead><tbody>'+w.map((x,i)=>'<tr><td>'+ (i+1)+'</td><td>'+esc(x.title)+'</td><td>'+esc(x.unit||'—')+'</td><td>'+quantityFmt(x.quantity)+'</td><td>'+(Number.isFinite(x.price)?money(x.price):'—')+'</td><td>'+(lineAmount(x)!==null?money(lineAmount(x)):'—')+'</td></tr>').join('')+'</tbody></table></div></section>'}
function workEditor(r){
 const existing=worksOf(r);
 return '<div class="work-editor"><div class="work-editor-title"><h3>Перелік робіт</h3><span>15 рядків</span></div><p class="muted">Вкажіть роботи на об’єкті. Суми розраховуються автоматично.</p><div class="work-table-head priced-head"><span>№</span><span>Найменування робіт</span><span>Од. виміру</span><span>Кількість</span><span>Ціна за од., грн</span><span>Сума, грн</span></div><datalist id="workUnits">'+['м²','м³','м.п.','м','шт.','год.','днів','зміна','комплект'].map(u=>'<option value="'+u+'">').join('')+'</datalist>'+Array.from({length:WORK_LIMIT},(_,i)=>{const w=existing[i]||{},n=i+1;return '<div class="work-edit-row priced-row"><span class="work-row-num">'+n+'</span><label class="work-name"><span>Робота '+n+'</span><input aria-label="Назва роботи '+n+'" name="title'+n+'" value="'+esc(w.title||'')+'" type="text" maxlength="160" placeholder="Наприклад, штукатурення стін"></label><label class="work-unit"><span>Од. виміру</span><input aria-label="Одиниця виміру '+n+'" name="unit'+n+'" value="'+esc(w.unit||'')+'" maxlength="30" list="workUnits" placeholder="м²"></label><label class="work-quantity"><span>Кількість</span><input aria-label="Кількість '+n+'" name="quantity'+n+'" value="'+esc(w.quantity??'')+'" type="number" min="0.000001" step="any" inputmode="decimal" placeholder="0"></label><label class="work-price"><span>Ціна за од., грн</span><input aria-label="Ціна за одиницю '+n+'" name="price'+n+'" value="'+esc(w.price??'')+'" type="number" min="0" step="0.01" inputmode="decimal" placeholder="0.00"></label><div class="work-calc"><span>Сума</span><output id="line'+n+'">0,00 ₴</output></div></div>'}).join('')+'<div class="request-total"><span>Загальна сума заявки</span><output id="requestTotal">0,00 ₴</output></div></div>';
}
function readWorks(f){const rows=[];for(let i=1;i<=WORK_LIMIT;i++){const title=String(f.get('title'+i)||'').trim(),unit=String(f.get('unit'+i)||'').trim(),raw=String(f.get('quantity'+i)??'').trim(),rawPrice=String(f.get('price'+i)??'').trim();if(!title&&!unit&&!raw&&!rawPrice)continue;const quantity=Number(raw),price=Number(rawPrice);if(!title||title.length>160||!unit||unit.length>30||!raw||!Number.isFinite(quantity)||quantity<=0||!rawPrice||!Number.isFinite(price)||price<0||!Number.isFinite(quantity*price))throw Error('Рядок '+i+': заповніть роботу, одиницю, кількість і ціну.');rows.push({title,unit,quantity,price:round(price)})}if(!rows.length)throw Error('Заповніть хоча б один рядок робіт.');return rows}
function refreshTotals(){let total=0;for(let i=1;i<=WORK_LIMIT;i++){const q=Number($('[name="quantity'+i+'"]')?.value),p=Number($('[name="price'+i+'"]')?.value),v=Number.isFinite(q*p)&&q>0&&p>=0?Math.round(q*Math.round(p*100))/100:0;const out=$('#line'+i);if(out)out.textContent=money(v);total+=v}if($('#requestTotal'))$('#requestTotal').textContent=money(round(total))}































const ENGINEERS=['Саша','Олег'];
const directoryKey='budkontrol-directory-v1';


const engineerOf=r=>r.engineer&&ENGINEERS.includes(r.engineer)?r.engineer:directory.find(x=>x.name===r.person)?.engineer||'Не призначено';
const employees=()=>[...new Set([...directory.map(x=>x.name),...requests.map(r=>r.person)])];
const teamSort=(a,b)=>{let ix=n=>{let i=directory.findIndex(x=>x.name===n);return i<0?9999:i};return ix(a.person)-ix(b.person)||a.person.localeCompare(b.person,'uk')||a.id-b.id};
for(const r of requests)if(!projects.includes(r.project)){projects.push(r.project);projectCatalog.push({name:r.project,addedBy:'З попередньої заявки',date:null})}
let training=false,role='manager',view='dashboard',projectFilter='',statusFilter='',personFilter='',engineerFilter='',query='',toastTimer;
let paymentDate=today(),paymentDrafts={};
const nextRequestId=()=>Math.max(1046,...requests.map(x=>x.id))+1;


const sum=a=>round(a.reduce((s,x)=>s+x,0)), paid=r=>sum(r.payments.map(x=>x.amount)), reported=r=>sum(r.reports.filter(x=>x.state==='accepted').map(x=>x.amount)), pending=r=>sum(r.reports.filter(x=>x.state==='pending').map(x=>x.amount)), refunded=r=>sum(r.refunds.map(x=>x.amount)), outstanding=r=>round(paid(r)-reported(r)-refunded(r)), available=r=>round(outstanding(r)-pending(r)), due=r=>round(r.approved-paid(r));
function status(r){if(r.stage==='new')return 'new';if(r.stage==='returned')return 'returned';if(pending(r)>0)return 'report';if(due(r)===0&&outstanding(r)===0&&paid(r)>0)return 'closed';if(paid(r)===0)return 'approved';if(due(r)>0)return 'partial';if(reported(r)>0||refunded(r)>0)return 'balance';return 'paid'}
const statuses={new:'На погодженні',returned:'На доопрацюванні',approved:'Очікує оплати',partial:'Частково оплачено',paid:'Оплачено · під звітом',report:'Звіт на перевірці',balance:'Залишок під звітом',closed:'Закрито'};
const badge=r=>(training?'<span class="test-tag">ТЕСТ</span> ':'')+'<span class="badge '+status(r)+'">'+statuses[status(r)]+'</span>';
const scoped=()=>requests;
const filtered=arr=>arr.filter(r=>(!projectFilter||r.project===projectFilter)&&(!statusFilter||status(r)===statusFilter)&&(!personFilter||r.person===personFilter)&&(!engineerFilter||engineerOf(r)===engineerFilter)&&(!query||[r.id,r.project,r.title,r.person,...worksOf(r).flatMap(w=>[w.title,w.unit])].some(v=>String(v).toLowerCase().includes(query.toLowerCase()))));
const icons={dashboard:'<rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/><rect x="14" y="14" width="7" height="7" rx="1"/>',registry:'<rect x="4" y="3" width="16" height="18" rx="2"/><path d="M8 8h8M8 12h8M8 16h6"/>',queue:'<path d="M9 11l2 2 4-4M4 5h16v15H4zM8 3v4m8-4v4"/>',payments:'<rect x="3" y="5" width="18" height="15" rx="2"/><path d="M3 9h18m-5 6h2"/>',issued:'<rect x="3" y="5" width="18" height="15" rx="2"/><path d="M3 9h18m-5 6h2"/>',reported:'<path d="M5 3h10l4 4v14H5zM14 3v5h5M8 12h8m-8 4h6"/>',reports:'<path d="M5 3h10l4 4v14H5zM14 3v5h5M8 12h8m-8 4h6"/>',history:'<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',projects:'<path d="M3 21V7l9-4v18M12 9h9v12M6 10h3m-3 4h3m-3 4h3m6-5h3m-3 4h3"/>',teams:'<path d="M3 21v-4a4 4 0 0 1 4-4h10a4 4 0 0 1 4 4v4M12 3a4 4 0 1 0 0 8 4 4 0 0 0 0-8"/>',backup:'<rect x="4" y="3" width="16" height="18" rx="2"/><path d="M8 7h8M8 16h8m-4-7v5"/>',help:'<circle cx="12" cy="12" r="9"/><path d="M9 9a3 3 0 1 1 3 3v2m0 3h.01"/>'};
const headings={dashboard:'Огляд',registry:'Реєстр заявок',queue:'Погодження заявок',payments:'Оплата для бухгалтерії',issued:'Видано',reported:'Відзвітовано',reports:'Звіти',history:'Історія операцій',projects:'Об’єкти',teams:'Працівники',backup:'Резервні копії',help:'Про демоверсію'};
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
 const choices={foremanS:'Прораб · Саша',foremanO:'Прораб · Олег',pto:'ПТО',accountant:'Бухгалтерія',engineerS:roles.engineerS,engineerO:roles.engineerO,manager:'Керівник',blocked:'Заблокувати доступ'};
 openModal('Змінити доступ',form('<p><b>'+esc(p.name)+'</b> · '+p.id+'</p><div class="form-field"><label for="staffRole">Нова робоча роль</label><select required name="next" id="staffRole"><option value="">Вибрати дію</option>'+Object.entries(choices).map(([v,n])=>'<option value="'+v+'">'+n+'</option>').join('')+'</select></div><p>Після зміни працівнику потрібно знову увійти на сайт.</p>','Застосувати'));
 attachForm(f=>{
   const v=f.get('next');
   if(!choices[v]||!confirm(p.name+' · '+choices[v]+'?'))return;
   send({action:'staff',id:p.id,oldRole:p.role,oldEngineer:p.engineer,newRole:v.startsWith('foreman')?'foreman':v,engineer:v==='foremanS'?'Саша':'Олег'})
 })
}
function navItems(){return role==='administrator'?['dashboard','teams','registry','issued','reported','history']:role==='foreman'?['dashboard','registry','reports']:['dashboard','registry',...(role==='pto'?['queue','reports']:role==='accountant'?['payments','reports']:[]),'issued','reported','history',...(canManageProjects()?['projects']:[]),...(role==='manager'?['backup']:[])]}
function renderNav(){const counts={queue:scoped().filter(r=>r.stage==='new').length,payments:scoped().filter(r=>r.stage==='approved'&&due(r)>0).length,reports:scoped().filter(r=>role==='pto'?pending(r)>0:role==='accountant'?available(r)>0:outstanding(r)>0).length};$('#nav').innerHTML=navItems().map(v=>'<button class="nav-btn '+(view===v?'active':'')+'" data-view="'+v+'"><svg viewBox="0 0 24 24">'+icons[v]+'</svg>'+ (role==='foreman'&&v==='registry'?''+(training?'Спільні тестові заявки':'Мої заявки')+'':role==='foreman'&&v==='reports'?'Відзвітуватися':role==='foreman'&&v==='dashboard'?'Головна':headings[v])+(counts[v]?' <span class="count">'+counts[v]+'</span>':'')+'</button>').join('');
$('#crumb').textContent=role==='foreman'?'Кабінет прораба':headings[view];$('#role').value=$('#role').dataset.mode==='work'?'':role;$('#avatar').textContent=roles[role][0];document.body.dataset.role=role;const person=$('#foremanAccount');if(person){person.hidden=true;person.disabled=true;person.innerHTML=employees().map(n=>'<option '+(n===people.foreman?'selected':'')+'>'+esc(n)+'</option>').join('')}}
const stat=(label,value,small,icon,warn=false)=>'<div class="stat '+(warn?'warn':'')+'"><div class="stat-label">'+label+'<span class="stat-icon">'+icon+'</span></div><div class="stat-value">'+value+'</div><small>'+small+'</small></div>';
const heading=(title,desc,btn='')=>'<div class="heading"><div><h1>'+title+'</h1><p>'+desc+'</p></div>'+btn+'</div>';
const newBtn=()=>role==='foreman'?'<button class="btn primary" data-act="new">＋ Нова заявка</button>':'';
const coreMeasures=[['Отримав',paid,'received'],['Треба отримати',due,'need-receive'],['Відзвітував',reported,'reported'],['Треба відзвітувати',outstanding,'need-report']];
const coreValue=(r,fn)=>fn===due&&r.stage!=='approved'?'—':money(fn(r));
function coreSummary(r){return '<div class="core-summary">'+coreMeasures.map(([label,fn,key])=>'<div class="core-cell '+key+'"><span>'+label+'</span><strong>'+coreValue(r,fn)+'</strong></div>').join('')+'</div>'}
function metrics(arr){return '<div class="cards core-metrics">'+coreMeasures.map(([l,fn,key],i)=>'<div class="stat core-stat '+key+'"><div class="stat-label">'+l+'</div><div class="stat-value">'+money(sum(arr.map(fn)))+'</div><small>'+(['Усі фактичні видачі','Лише погоджені заявки','Погоджені звіти','Незакритий залишок'][i])+'</small></div>').join('')+'</div><div class="two-col"><section class="panel"><h2>Фінанси по об’єктах</h2><p class="sub">Отримано та залишок до звітування</p>'+projects.map(p=>{const a=arr.filter(r=>r.project===p),pv=sum(a.map(paid)),closed=pv-sum(a.map(outstanding)),max=Math.max(1,...projects.map(p=>sum(arr.filter(r=>r.project===p).map(paid))));return '<div class="bar-group"><div class="bar-top"><span>'+esc(p)+'</span><b>'+money(pv)+'</b></div><div class="bar-track"><i style="width:'+closed/max*100+'%"></i><i class="pending" style="width:'+(pv-closed)/max*100+'%"></i></div></div>'}).join('')+'<div class="legend"><span>Закрито</span><span>Треба відзвітувати</span></div></section><section class="panel"><h2>Стан роботи</h2><p class="sub">Поточні завдання та контроль</p>'+[['На погодженні',arr.filter(r=>r.stage==='new').length,'▤'],['До оплати',money(sum(arr.map(due))),'₴'],['Звіти на перевірці',arr.reduce((s,r)=>s+r.reports.filter(x=>x.state==='pending').length,0),'◷']].map(x=>'<div class="progress-line"><span class="progress-icon">'+x[2]+'</span><span>'+x[0]+'</span><b>'+x[1]+'</b></div>').join('')+'</section></div>'}
function filters(){return '<div class="filters"><input id="search" placeholder="Пошук за номером, назвою, прорабом" aria-label="Пошук" value="'+esc(query)+'"><select id="objectFilter" aria-label="Об’єкт"><option value="">Всі об’єкти</option>'+projects.map(p=>'<option '+(p===projectFilter?'selected':'')+'>'+esc(p)+'</option>').join('')+'</select><select id="statusFilter" aria-label="Статус"><option value="">Всі статуси</option>'+Object.entries(statuses).map(([k,v])=>'<option value="'+k+'" '+(k===statusFilter?'selected':'')+'>'+v+'</option>').join('')+'</select>'+(role!=='foreman'?'<select id="personFilter" aria-label="Прораб"><option value="">Всі прораби</option>'+[...new Set(scoped().map(r=>r.person))].map(p=>'<option '+(p===personFilter?'selected':'')+'>'+esc(p)+'</option>').join('')+'</select><select id="engineerFilter" aria-label="Головний інженер"><option value="">Всі інженери</option>'+[...ENGINEERS,'Не призначено'].map(n=>'<option '+(engineerFilter===n?'selected':'')+'>'+esc(n)+'</option>').join('')+'</select>':'')+'</div>'}
function approvalQueueRows(arr){return '<div class="approval-queue">'+arr.map(r=>'<article class="approval-card"><div class="approval-card-main"><div class="approval-card-meta"><span class="req-id">№'+r.id+'</span><span class="muted">'+dateFmt(r.created)+'</span>'+badge(r)+'</div><h3>'+esc(r.project)+'</h3><p class="muted">'+esc(r.person)+' · Виконавець: '+esc(r.executor||'—')+'</p><p class="approval-work">'+esc(workSummary(r))+' · '+esc(workVolume(r))+'</p></div><div class="approval-decision"><span class="muted">Запитано</span><strong>'+money(r.amount)+'</strong><div class="action-list"><button class="btn primary" data-act="approve" data-id="'+r.id+'">Погодити</button><button class="btn danger" data-act="return" data-id="'+r.id+'">На доопрацювання</button><button class="btn" data-open="'+r.id+'">Переглянути роботи</button></div></div></article>').join('')+'</div>'}
function requestQuickActions(r){return (role==='pto'&&r.stage==='new'?'<button class="btn primary mini" data-act="approve" data-id="'+r.id+'">Погодити</button><button class="btn danger mini" data-act="return" data-id="'+r.id+'">Доопрацювання</button>':'')+'<button class="btn mini" data-open="'+r.id+'">Деталі</button>'}
function tableBody(arr){
 if(!arr.length)return '<div class="empty">Немає заявок за вибраними умовами.</div>';
 if(role==='foreman')return foremanList(arr);if(role==='pto'&&view==='queue')return approvalQueueRows(arr);
 return '<div class="scroll compact-register-scroll"><table class="compact-register"><thead><tr><th>Заявка / дата</th><th>Прораб / об’єкт</th><th>Роботи</th>'+coreMeasures.map(([l,f,k])=>'<th class="'+k+'">'+l+'</th>').join('')+'<th>Статус</th></tr></thead><tbody>'+arr.map(r=>'<tr><td><button class="link-button" data-open="'+r.id+'">№'+r.id+'</button><div class="muted">'+dateFmt(r.created)+'</div><span class="small-request-sum">Заявка: '+money(r.amount)+'</span><div class="compact-row-actions">'+requestQuickActions(r)+'</div></td><td class="compact-person"><b>'+esc(r.person)+'</b><div class="muted">'+esc(r.project)+'</div></td><td class="compact-work">'+esc(workSummary(r))+'<div class="muted">'+esc(workVolume(r))+'</div></td>'+coreMeasures.map(([l,fn,k])=>'<td class="money '+k+'">'+coreValue(r,fn)+(fn===paid&&r.payments.length?'<div class="muted">'+dateFmt(r.payments.at(-1).date)+'</div>':fn===reported&&reported(r)>0?'<div class="muted">'+dateFmt(r.reports.filter(x=>x.state==='accepted').at(-1)?.review)+'</div>':'')+'</td>').join('')+'<td>'+badge(r)+'</td></tr>').join('')+'</tbody><tfoot><tr><td colspan="3">ВСЬОГО · '+arr.length+' заявок</td>'+coreMeasures.map(([l,fn,k])=>'<td class="'+k+'">'+money(sum(arr.map(fn)))+'</td>').join('')+'<td></td></tr></tfoot></table></div><div class="mobile-list">'+arr.map(r=>'<article class="mobile-card"><div class="row"><span class="req-id">№'+r.id+' · '+dateFmt(r.created)+'</span>'+badge(r)+'</div><h3>'+esc(r.project)+'</h3><p class="muted">'+esc(r.person)+' · '+esc(workSummary(r))+'</p>'+coreSummary(r)+'<div class="mobile-actions">'+requestQuickActions(r)+'</div></article>').join('')+'</div>'
}
function foremanList(arr){return '<div class="foreman-list">'+arr.map(r=>'<article class="foreman-request"><div class="fr-top"><span class="req-id">№'+r.id+' · '+dateFmt(r.created)+'</span>'+badge(r)+'</div><h3>'+esc(r.title)+'</h3>'+volumeLine(r)+'<p>'+(training?esc(r.person)+' · ':'')+esc(r.project)+'</p>'+ (r.stage==='returned'?'<div class="foreman-return"><b>Що виправити:</b> '+esc(r.note)+'</div>':'')+coreSummary(r)+'<div class="fr-actions">'+(!r.own?'':r.stage==='returned'?'<button class="btn primary" data-act="edit" data-id="'+r.id+'">Виправити заявку</button>':available(r)>0?'<button class="btn primary" data-act="report" data-id="'+r.id+'">Подати звіт</button>':'')+'<button class="btn" data-open="'+r.id+'">Деталі</button></div></article>').join('')+'</div>'}
function foremanHome(arr){
 const reportable=arr.filter(r=>r.own&&available(r)>0),revise=arr.filter(r=>r.own&&r.stage==='returned');
 return '<section class="foreman-welcome"><div class="welcome-text"><p>Кабінет прораба</p><h1>Вітаємо, '+esc(people.foreman.split(' ')[0])+'!</h1><p>Оберіть, що потрібно зробити.</p></div><div class="foreman-total"><small>Потрібно відзвітувати</small><strong>'+money(sum(arr.filter(r=>r.own).map(outstanding)))+'</strong><span>За всіма вашими заявками</span></div></section><div class="foreman-shortcuts"><button class="shortcut main-shortcut" data-act="new"><span class="shortcut-icon">＋</span><strong>Подати заявку</strong><small>Запросити кошти</small></button><button class="shortcut" data-view="reports"><span class="shortcut-icon">✓</span><strong>Відзвітуватися по заявці</strong><small>'+reportable.length+' заявок, доступних для звітування</small></button><button class="shortcut" data-view="registry"><span class="shortcut-icon">▤</span><strong>'+(training?'Спільні тестові заявки':'Мої заявки')+'</strong><small>Перевірити статус та оплату</small></button></div>'+(revise.length?'<section class="panel foreman-attention"><h2>Потрібно виправити</h2>'+foremanList(revise)+'</section>':'')+'<section class="panel foreman-recent"><div class="fr-head"><h2>Останні заявки</h2><button class="btn mini" data-view="registry">Всі заявки</button></div>'+foremanList(arr.slice().sort((a,b)=>b.id-a.id).slice(0,3))+'</section>'
}
function foremanReports(arr){return heading('Відзвітуватися по заявці','Введіть номер заявки — об’єкт і прораб підтягнуться автоматично.')+'<section class="panel foreman-report-panel"><form id="quickReportForm">'+field('Номер заявки','reportNumber','text','','required inputmode="numeric" placeholder="Наприклад, 1045"')+'<div id="reportLookup" class="notice">Вкажіть номер вашої заявки.</div>'+field('Сума звіту, грн','reportAmount','number','','required min="0.01" step="0.01" placeholder="0,00"')+textField('Коментар (необов’язково)','note')+filesField()+'<button class="btn primary" type="submit">Подати звіт</button></form></section><section class="panel foreman-report-panel"><h2>Доступні заявки</h2><p class="sub">Сума, за яку ще можна звітувати</p>'+foremanList(arr.filter(r=>r.own&&available(r)>0))+'</section>'}
function findOwnReport(number){return scoped().find(r=>r.own&&r.id===Number(String(number).trim().replace(/^№\s*/,'')))}
function setupQuickReport(){const f=$('#quickReportForm');if(!f)return;const n=$('#f-reportNumber'),out=$('#reportLookup'),amount=$('#f-reportAmount');n.addEventListener('input',()=>{let r=findOwnReport(n.value);if(!r){out.textContent='Заявку не знайдено серед ваших заявок.';amount.removeAttribute('max');return}out.innerHTML='<b>'+esc(r.project)+'</b><br>Прораб: '+esc(r.person)+' · Головний інженер: '+esc(engineerOf(r))+'<br>Доступно для звітування: <b>'+money(available(r))+'</b>';amount.max=available(r)});f.addEventListener('submit',e=>{e.preventDefault();const fd=new FormData(f),r=findOwnReport(fd.get('reportNumber')),amount=round(Number(fd.get('reportAmount')));if(!r||!Number.isFinite(amount)||amount<=0||amount>available(r)){notify('Перевірте номер заявки та доступну суму.');return}send({action:'report',id:r.id,amount,note:fd.get('note')})})}
function viewRequests(){let a=scoped();if(view==='queue')a=a.filter(r=>r.stage==='new');if(view==='payments')a=a.filter(r=>r.stage==='approved'&&due(r)>0);if(view==='reports')a=a.filter(r=>paid(r)>0);return [...a].sort((a,b)=>b.id-a.id)}
function groupedRows(arr){if(role==='foreman')return tableBody(arr);const groups=[...ENGINEERS,'Не призначено'].map(e=>[e,arr.filter(r=>engineerOf(r)===e).sort(teamSort)]).filter(([e,a])=>a.length||ENGINEERS.includes(e)&&(!engineerFilter||engineerFilter===e)&&(!activeEngineer()||e===activeEngineer()));return groups.map(([e,a])=>'<section class="engineer-block '+teamClass(e)+'"><div class="engineer-heading"><h3>Головний інженер: '+esc(e)+'</h3><span>'+a.length+' заявок · Треба отримати '+money(sum(a.map(due)))+'</span></div>'+tableBody(a)+'</section>').join('')||'<div class="empty">Немає заявок.</div>'}
const payableGroups=arr=>[...ENGINEERS,'Не призначено'].filter(e=>!engineerFilter||engineerFilter===e).map(e=>({engineer:e,items:arr.filter(r=>engineerOf(r)===e).sort(teamSort)})).filter(g=>g.items.length||ENGINEERS.includes(g.engineer));
function paymentOverview(arr){return payableGroups(arr).map(({engineer:e,items:a})=>'<section class="pay-overview-card '+teamClass(e)+'"><div class="pay-overview-title"><div><span>Всього по '+esc(e)+'</span><small>Треба отримати</small></div><strong>'+money(sum(a.map(due)))+'</strong></div>'+([...new Set([...(projectFilter||query||statusFilter?[]:directory.filter(x=>x.engineer===e&&(!personFilter||personFilter===x.name)).map(x=>x.name)),...a.map(r=>r.person)])].map(n=>'<div class="pay-overview-person"><span>'+esc(n)+'</span><b>'+money(sum(a.filter(r=>r.person===n).map(due)))+'</b></div>').join('')||'<p class="muted">Немає сум до видачі</p>')+'</section>').join('')}
function paymentRows(arr){return payableGroups(arr).map(({engineer:e,items:a})=>'<section class="pay-engineer '+teamClass(e)+'"><div class="engineer-heading"><h2>Головний інженер: '+esc(e)+'</h2><div class="pay-total-heading"><small>Всього по '+esc(e)+' · до видачі</small><strong>'+money(sum(a.map(due)))+'</strong></div></div>'+(a.length?[...new Set(a.map(r=>r.person))].map(n=>{const b=a.filter(r=>r.person===n);return '<div class="pay-person"><h3>'+esc(n)+' <small>Всього до видачі: <b>'+money(sum(b.map(due)))+'</b></small></h3><div class="payment-scroll"><table class="payment-table payment-table-simple"><thead><tr><th>№ заявки</th><th>Об’єкт / роботи</th><th>Сума заявки</th><th>Отримав</th><th>Треба отримати</th><th>Видано зараз, грн</th><th>Дія</th></tr></thead><tbody>'+b.map(r=>'<tr><td><button class="link-button" data-open="'+r.id+'">№'+r.id+'</button><div class="muted">'+dateFmt(r.created)+'</div></td><td class="desc-cell"><b>'+esc(r.project)+'</b><div class="muted">'+esc(workSummary(r))+'</div></td><td class="request-amount money"><b>'+money(r.amount)+'</b>'+(r.approved!==r.amount?'<div class="approval-amount">Погоджено: '+money(r.approved)+'</div>':'')+'</td><td class="received">'+money(paid(r))+'</td><td class="need-receive money">'+money(due(r))+'</td><td class="payment-input-cell"><input class="inline-pay" data-pay="'+r.id+'" id="pay-'+r.id+'" aria-label="Видано за заявкою '+r.id+'" type="number" min="0.01" step="0.01" max="'+due(r)+'" value="'+esc(paymentDrafts[r.id]||'')+'" placeholder="0,00"></td><td><button class="btn primary mini" data-act="inlinePay" data-id="'+r.id+'">Записати</button></td></tr>').join('')+'</tbody><tfoot><tr><td colspan="2">Всього по '+esc(n)+'</td><td class="request-amount money">'+money(sum(b.map(r=>r.amount)))+'</td><td class="received">'+money(sum(b.map(paid)))+'</td><td class="need-receive">'+money(sum(b.map(due)))+'</td><td colspan="2"></td></tr></tfoot></table></div></div>'}).join(''):'<div class="empty">Немає погоджених неоплачених заявок.</div>')+'<div class="engineer-total"><span>Всього по '+esc(e)+' · треба отримати <small class="engineer-request-total">Сума заявок: '+money(sum(a.map(r=>r.amount)))+'</small></span><strong>'+money(sum(a.map(due)))+'</strong></div></section>').join('')}
function paymentPage(){const arr=filtered(viewRequests());return heading('Список оплат','Головний інженер → прораб → заявки за номером. Впишіть фактичну суму в біле поле й натисніть «Записати».')+'<section class="panel pay-toolbar"><div><span class="muted">Всього до видачі</span><h2 id="paymentTotal">'+money(sum(arr.map(due)))+'</h2></div><label>Дата видачі <input id="paymentDate" type="date" max="'+today()+'" value="'+esc(paymentDate)+'"></label></section><section class="panel pay-summary-panel"><h2>Підсумки поточного списку</h2><p class="sub">Треба отримати за погодженими заявками; суми зменшуються після видачі.</p><div id="payOverview" class="pay-overview-grid">'+paymentOverview(arr)+'</div></section><section class="panel table-panel"><div class="table-top"><h2>Черга на видачу</h2><p id="rowCount" class="sub">'+arr.length+' заявок</p></div>'+filters()+'<div id="rows">'+paymentRows(arr)+'</div></section>'}
function saveInlinePayment(r){if(role!=='accountant'||!r||r.stage!=='approved'||due(r)<=0)return;const input=$('#pay-'+r.id),a=round(Number(input?.value));if(!Number.isFinite(a)||a<=0||a>due(r)){notify('Вкажіть суму від 0,01 до '+money(due(r)));return}if(!paymentDate||paymentDate>today()){notify('Оберіть допустиму дату видачі.');return}send({action:'pay',id:r.id,amount:a,date:paymentDate,method:'За списком'})}
function projectsPage(){return heading('Об’єкти будівництва','Єдиний довідник для нових заявок. Додавати об’єкти можуть керівник, ПТО та головні інженери.')+'<section class="panel project-add-panel"><h2>Додати об’єкт</h2><form id="addProjectForm" class="project-add"><label for="projectName">Назва об’єкта<input id="projectName" name="name" required maxlength="160" placeholder="Наприклад, реконструкція ліцею"></label><button class="btn primary" type="submit">Додати об’єкт</button></form></section><section class="panel table-panel"><div class="table-top"><div><h2>Усі об’єкти</h2><p class="sub">'+projectCatalog.length+' об’єктів</p></div></div><div class="project-grid">'+projectCatalog.map((p,i)=>{const a=scoped().filter(r=>r.project===p.name);return '<article class="project-card"><span class="project-symbol">'+(i+1)+'</span><div><h3>'+esc(p.name)+'</h3><p class="muted">Додав: '+esc(p.addedBy||'—')+(p.date?' · '+dateFmt(p.date):'')+'</p><div class="project-stat"><span>Заявок: <b>'+a.length+'</b></span><span>Видано: <b>'+money(sum(a.map(paid)))+'</b></span></div></div></article>'}).join('')+'</div></section>'}
function setupProjectForm(){if(view!=='projects'||!canManageProjects())return;const f=$('#addProjectForm');if(!f)return;f.addEventListener('submit',e=>{e.preventDefault();const fd=new FormData(f),name=String(fd.get('name')||'').trim().replace(/\s+/g,' ');if(!name||name.length>160){notify('Вкажіть назву об’єкта.');return}if(projects.some(p=>p.toLocaleLowerCase('uk-UA')===name.toLocaleLowerCase('uk-UA'))){notify('Об’єкт з такою назвою вже існує.');return}send({action:'project',name})})}


function registry(title){const a=filtered(viewRequests());return (view==='payments'?'<section class="panel payment-summary"><h2>Підсумки по прорабах</h2><p class="sub">До видачі за погодженими заявками</p><div class="pay-summary-grid">'+[...new Set(a.map(r=>r.person))].map(p=>'<div class="pay-sum"><span>'+esc(p)+'</span><b>'+money(sum(a.filter(r=>r.person===p).map(due)))+'</b></div>').join('')+'<div class="pay-sum total"><span>Всього</span><b>'+money(sum(a.map(due)))+'</b></div></div></section>':'')+'<section class="panel table-panel"><div class="table-top"><div><h2>'+title+'</h2><p class="sub" id="rowCount">'+a.length+' заявок</p></div>'+(role==='foreman'?'':'<button class="btn mini" data-act="export">Експорт CSV</button>')+'</div>'+filters()+'<div id="rows">'+groupedRows(a)+'</div></section>'}
function ledger(type,arr){
 let rows=arr.flatMap(r=>(type==='issued'?r.payments:r.reports.filter(x=>x.state==='accepted')).map(x=>({r,x}))).sort((a,b)=>b.x.date.localeCompare(a.x.date));
 return heading(type==='issued'?'Видано коштів':'Відзвітовано коштів',type==='issued'?'Окремі фактичні видачі коштів за заявками':'Погоджені ПТО звіти за виданими коштами')+'<section class="panel table-panel"><div class="table-top"><div><h2>'+ (type==='issued'?'Журнал видач':'Журнал звітів')+'</h2><p class="sub" id="rowCount">'+rows.length+' операцій</p></div><button class="btn mini" data-act="exportLedger">Експорт CSV</button></div>'+filters()+'<div id="rows">'+ledgerBody(type,rows)+'</div></section>';
}
function ledgerRows(type){return filtered(scoped()).flatMap(r=>(type==='issued'?r.payments:r.reports.filter(x=>x.state==='accepted')).map(x=>({r,x}))).sort((a,b)=>b.x.date.localeCompare(a.x.date))}
function ledgerBody(type,rows){
 if(!rows.length)return '<div class="empty">Немає операцій.</div>';
 return '<div class="ledger-scroll"><table><thead><tr><th>Дата</th><th>№ заявки</th><th>Прораб</th><th>Назва об’єкта</th><th>'+ (type==='issued'?'Сума видана':'Сума')+'</th><th>'+(type==='issued'?'Примітка':'Кому / за що')+'</th><th>'+(type==='issued'?'Залишок до видачі':'Залишок до закриття')+' (поточний)</th>'+(type==='reported'?'<th>Примітка ПТО</th><th>Дата погодження</th>':'')+'<th>Дія</th></tr></thead><tbody>'+rows.map(({r,x})=>'<tr><td>'+dateFmt(x.date)+'</td><td class="req-id">№'+r.id+'</td><td>'+esc(r.person)+'</td><td>'+esc(r.project)+'</td><td class="money">'+money(x.amount)+'</td><td class="desc-cell">'+esc(x.note||'—')+'</td><td>'+money(type==='issued'?due(r):outstanding(r))+'</td>'+(type==='reported'?'<td>'+esc(x.comment||'—')+'</td><td>'+dateFmt(x.review)+'</td>':'')+'<td><button class="btn mini" data-open="'+r.id+'">Деталі</button></td></tr>').join('')+'</tbody><tfoot><tr><td colspan="4">ВСЬОГО</td><td>'+money(sum(rows.map(({x})=>x.amount)))+'</td><td colspan="'+(type==='issued'?3:5)+'"></td></tr></tfoot></table></div>'
}
function history(arr){const entries=arr.flatMap(r=>r.history.map(h=>({...h,id:r.id,title:r.title,project:r.project}))).sort((a,b)=>b.date.localeCompare(a.date));return '<section class="panel table-panel"><div class="table-top"><div><h2>Журнал дій</h2><p class="sub">Хто, коли і яку операцію виконав</p></div></div><div class="history-list">'+entries.map(h=>'<div class="history-item"><span class="progress-icon">◷</span><div><b>'+esc(h.action)+'</b><p>№'+h.id+' · '+esc(h.title)+' · '+esc(h.actor)+' ('+esc(h.role)+')</p></div><time>'+timeFmt(h.date)+'</time></div>').join('')+'</div></section>'}

function render(){document.body.classList.toggle('foreman-mode',role==='foreman');renderNav();const a=scoped(), titles={administrator:'Робочі заявки',manager:'Фінансовий контроль',foreman:'Мій робочий кабінет',pto:'Кабінет ПТО',accountant:'Кабінет бухгалтерії',engineerS:'Головний інженер · Саша',engineerO:'Головний інженер · Олег'}, desc={administrator:'Реєстр усіх об’єктів · Лише перегляд',manager:'Загальний стан фінансів та заявок по об’єктах',foreman:'Заявки, оплати та звітування за отримані кошти',pto:'Перевірка заявок і звітів прорабів',accountant:'Контроль фактичних видач і залишків до оплати',engineerS:'Заявки вашої команди та об’єкти',engineerO:'Заявки вашої команди та об’єкти'};$('#content').innerHTML=(view==='projects'&&canManageProjects()?projectsPage():view==='payments'&&role==='accountant'?paymentPage():view==='teams'&&role==='administrator'?teamPage():view==='backup'&&role==='manager'?backupPage():role==='foreman'&&view==='dashboard'?foremanHome(a):role==='foreman'&&view==='reports'?foremanReports(a):view==='issued'||view==='reported'?ledger(view,filtered(a)):view==='dashboard'?heading(titles[role],desc[role],newBtn())+metrics(a)+registry(role==='foreman'?''+(training?'Спільні тестові заявки':'Мої заявки')+'':'Загальний реєстр заявок'):view==='history'?heading(headings[view],'Повна історія доступних операцій')+history(a):view==='help'?heading(headings[view],'Перевірте весь процес на тестових даних')+help():heading(view==='registry'&&role==='foreman'?''+(training?'Спільні тестові заявки':'Мої заявки')+'':headings[view],view==='queue'?'Нові заявки, що потребують рішення ПТО':view==='payments'?'Погоджені заявки та фактичні платежі':view==='reports'?'Звіти та залишки до звітування':'Фінансові операції за об’єктами',newBtn())+registry('Заявки'));
 $('#search')?.addEventListener('input',e=>{query=e.target.value;refreshRows()});$('#objectFilter')?.addEventListener('change',e=>{projectFilter=e.target.value;refreshRows()});$('#statusFilter')?.addEventListener('change',e=>{statusFilter=e.target.value;refreshRows()});$('#personFilter')?.addEventListener('change',e=>{personFilter=e.target.value;refreshRows()});$('#engineerFilter')?.addEventListener('change',e=>{engineerFilter=e.target.value;refreshRows()});$('#paymentDate')?.addEventListener('change',e=>{paymentDate=e.target.value});setupQuickReport();setupProjectForm();
}
function refreshRows(){if(view==='issued'||view==='reported'){const rows=ledgerRows(view);$('#rows').innerHTML=ledgerBody(view,rows);$('#rowCount').textContent=rows.length+' операцій';return}let a=filtered(viewRequests());if(view==='payments'&&role==='accountant'){$('#rows').innerHTML=paymentRows(a);$('#rowCount').textContent=a.length+' заявок';$('#paymentTotal').textContent=money(sum(a.map(due)));$('#payOverview').innerHTML=paymentOverview(a);return}if(view==='payments'&&$('.pay-summary-grid')){$('.pay-summary-grid').innerHTML=[...new Set(a.map(r=>r.person))].map(p=>'<div class="pay-sum"><span>'+esc(p)+'</span><b>'+money(sum(a.filter(r=>r.person===p).map(due)))+'</b></div>').join('')+'<div class="pay-sum total"><span>Всього</span><b>'+money(sum(a.map(due)))+'</b></div>';}$('#rows').innerHTML=groupedRows(a);$('#rowCount').textContent=a.length+' заявок'}
function notify(message){$('#toast').textContent=message;$('#toast').classList.add('show');clearTimeout(toastTimer);toastTimer=setTimeout(()=>$('#toast').classList.remove('show'),3500)}
function go(v){view=navItems().includes(v)?v:'dashboard';projectFilter=statusFilter=personFilter=engineerFilter=query='';$('.sidebar').classList.remove('open');render()}

function openModal(title,body,wide=false){$('#dialog').classList.toggle('wide-work-modal',wide);$('#modal').innerHTML='<div class="modal-head"><h2>'+(training?'<span class="test-tag">ТЕСТ</span> ':'')+title+'</h2><button class="close" aria-label="Закрити" data-act="close">×</button></div>'+body;if(!$('#dialog').open)$('#dialog').showModal()}
function field(label,name,type='text',value='',extra=''){return '<div class="form-field"><label for="f-'+name+'">'+label+'</label><input id="f-'+name+'" name="'+name+'" type="'+type+'" value="'+esc(value)+'" '+extra+'></div>'}
function textField(label,name,val='',required=false){return '<div class="form-field"><label for="f-'+name+'">'+label+'</label><textarea id="f-'+name+'" name="'+name+'" '+(required?'required':'')+'>'+esc(val)+'</textarea></div>'}
function selectField(label,name,options,val=''){return '<div class="form-field"><label for="f-'+name+'">'+label+'</label><select id="f-'+name+'" name="'+name+'">'+options.map(x=>'<option '+(x===val?'selected':'')+'>'+esc(x)+'</option>').join('')+'</select></div>'}
function form(content,submit,handler){return '<form id="actionForm">'+content+'<p class="error" id="formError" role="alert"></p><div class="form-actions"><button type="button" class="btn" data-act="close">Скасувати</button><button type="submit" class="btn primary">'+submit+'</button></div></form>'}
function attachForm(handler){$('#actionForm').addEventListener('submit',e=>{e.preventDefault();const f=new FormData(e.target);try{handler(f)}catch(err){$('#formError').textContent=err.message}})}
function filesField(){return '<small>Для подання з файлами скористайтеся ботом.</small>'}
function files(f){return f.getAll('files').filter(x=>x.name).map(x=>x.name)}

function requestForm(r){
 if(role!=='foreman'||(r&&(r.stage!=='returned'||!r.own)))return;
 const id=r?.id||nextRequestId();openModal(r?'Доопрацювання заявки №'+id:'Заявка на роботи',form('<div class="auto-fields">'+[['№ заявки',r?'№'+id:'Після подання'],['ПІБ прораба',people.foreman],['Дата подання',dateFmt(r?.created||now())],['Головний інженер',engineerOf({person:people.foreman})]].map(([l,v])=>'<div><span>'+l+'</span><b>'+esc(v)+'</b></div>').join('')+'</div>'+selectField('Об’єкт','project',projects,r?.project)+field('Виконавець','executor','text',r?.executor||'','required maxlength="100" placeholder="ПІБ або назва бригади"')+workEditor(r)+'<details class="optional-details"><summary>Додаткова інформація (необов’язково)</summary>'+field('Необхідна дата оплати','due','date',r?.due||today(),'required')+textField('Додатковий коментар','description',r?.description||'')+filesField()+'</details>',r?'Подати повторно':'Подати заявку'),true);
 $('#actionForm').addEventListener('input',refreshTotals);refreshTotals();attachForm(f=>{const workItems=readWorks(f),amount=pricedTotal(workItems),first=workItems[0],executor=String(f.get('executor')||'').trim();if(!executor)throw Error('Вкажіть виконавця.');if(!(amount>0)||!Number.isFinite(amount))throw Error('Загальна сума має бути більшою за нуль.');send({edit_id:r?.id,object_name:f.get('project'),executor,work_items:workItems,description:f.get('description'),due_date:f.get('due')},'/api/requests')})


}
function detail(r){
 const isOwn=role==='foreman'&&r.own,actions=[];
 if(isOwn){if(r.stage==='returned')actions.push(['edit','Виправити заявку','primary']);if(available(r)>0)actions.push(['report','Подати звіт','primary'])}
 if(role==='pto'&&r.stage==='new')actions.push(['approve','Погодити','primary'],['return','На доопрацювання','danger']);
 if(role==='accountant'&&r.stage==='approved'&&due(r)>0)actions.push(['pay','Зафіксувати оплату','primary']);
 const buttons=actions.length?'<div class="compact-detail-actions">'+actions.map(x=>'<button class="btn '+x[2]+'" data-act="'+x[0]+'" data-id="'+r.id+'">'+x[1]+'</button>').join('')+'</div>':'';
 const records=(arr,formatter)=>arr.length?arr.map(formatter).join(''):'<p class="muted">Немає операцій.</p>';
 const reportRecord=p=>'<div class="entry"><div class="row"><b>'+money(p.amount)+'</b><span class="badge '+(p.state==='accepted'?'closed':p.state==='rejected'?'returned':'report')+'">'+({accepted:'Погоджено',rejected:'На доопрацюванні',pending:'На перевірці'}[p.state])+'</span></div><p>'+esc(p.note||'—')+'</p><p class="muted">Подано '+dateFmt(p.date)+(p.review?' · Рішення '+dateFmt(p.review):'')+'</p>'+(p.files.length?'<p class="muted">Документи: '+p.files.map(esc).join(', ')+'</p>':'')+(p.comment?'<p>'+esc(p.comment)+'</p>':'')+(role==='pto'&&p.state==='pending'?'<div class="action-list"><button class="btn primary mini" data-act="acceptReport" data-id="'+r.id+'" data-report="'+p.id+'">Погодити звіт</button><button class="btn mini danger" data-act="rejectReport" data-id="'+r.id+'" data-report="'+p.id+'">Доопрацювання</button></div>':'')+'</div>';
 const review=role==='pto'?r.reports.filter(p=>p.state==='pending'):[];
 const reportHistory=r.reports.filter(p=>!review.includes(p));
 openModal('Заявка №'+r.id,
 '<div class="compact-detail-intro"><div><h3>'+esc(r.project)+'</h3><p class="muted">'+esc(r.person)+' · '+esc(engineerOf(r))+' · '+dateFmt(r.created)+'</p><p class="muted">'+esc(workSummary(r))+' · Виконавець: '+esc(r.executor||'—')+'</p></div>'+badge(r)+'</div>'
 +'<div class="compact-request-amount"><span>Сума заявки <b>'+money(r.amount)+'</b></span>'+(r.stage==='approved'?'<span>Погоджено <b>'+money(r.approved)+'</b></span>':'')+'</div>'
 +buttons+coreSummary(r)
 +(r.note?'<div class="notice">'+esc(r.note)+'</div>':'')
 +(review.length?'<section class="pending-review"><h3>Звіти на погодженні</h3>'+review.map(reportRecord).join('')+'</section>':'')
 +'<details class="compact-fold"><summary>Перелік робіт <span>'+worksOf(r).length+' поз.</span></summary>'+workDetails(r)+'</details>'
 +'<details class="compact-fold"><summary>Видачі коштів <span>'+r.payments.length+'</span></summary>'+records(r.payments,p=>'<div class="entry"><div class="row"><span>'+dateFmt(p.date)+'</span><b>'+money(p.amount)+'</b></div><p class="muted">'+esc(p.note||'')+'</p></div>')+'</details>'
 +'<details class="compact-fold"><summary>Звіти <span>'+reportHistory.length+'</span></summary>'+records(reportHistory,reportRecord)+'</details>'
 +'<details class="compact-fold"><summary>Додаткова інформація</summary><p class="muted">Потрібна оплата до '+dateFmt(r.due)+'</p>'+(r.description?'<p>'+esc(r.description)+'</p>':'')+(r.files.length?'<p>Документи: '+r.files.map(esc).join(', ')+'</p>':'')+'</details>'
 +'<details class="compact-fold"><summary>Історія операцій <span>'+r.history.length+'</span></summary>'+r.history.slice().reverse().map(h=>'<div class="entry"><b>'+esc(h.action)+'</b><p class="muted">'+esc(h.actor)+' · '+timeFmt(h.date)+'</p></div>').join('')+'</details>');
}
function actForm(action,r,pid){const isOwn=role==='foreman'&&r.own, p=r.reports.find(x=>x.id===pid);let title,fields,submit,handler;
 const amt=(label,max,value=max)=>field(label,'amount','number',value,'required min="0.01" step="0.01" max="'+max+'"');const getAmount=(f,max)=>{const a=round(Number(f.get('amount')));if(!(a>0&&a<=max))throw Error('Сума має бути від 0,01 до '+money(max));return a};
 if(action==='approve'&&role==='pto'&&r.stage==='new'){title='Погодження заявки';fields=amt('Погоджена сума, грн',r.amount)+textField('Коментар ПТО','note');submit='Погодити та передати в бухгалтерію';handler=true}
 else if(action==='return'&&role==='pto'&&r.stage==='new'){title='Повернення заявки';fields=textField('Що потрібно виправити?','note','',true);submit='Повернути прорабу';handler=true}
 else if(action==='pay'&&role==='accountant'&&r.stage==='approved'&&due(r)>0){title='Фіксація оплати';fields='<div class="notice">Залишок до оплати: '+money(due(r))+'</div>'+amt('Фактична сума оплати, грн',due(r))+field('Дата оплати','date','date',today(),'required max="'+today()+'"')+selectField('Спосіб оплати','method',['Безготівково','Готівка'])+textField('Коментар / номер документа','note');submit='Зберегти оплату';handler=true}
 else if(action==='report'&&isOwn&&available(r)>0){title='Новий звіт по заявці';fields='<div class="notice">Доступно для звітування: '+money(available(r))+'</div>'+amt('Фактично витрачено, грн',available(r))+textField('Коментар (необов’язково)','note')+filesField();submit='Передати звіт у ПТО';handler=true}
 else if((action==='acceptReport'||action==='rejectReport')&&role==='pto'&&p?.state==='pending'){let accept=action==='acceptReport';title=accept?'Погодження звіту':'Повернення звіту';fields='<div class="notice">Сума звіту: '+money(p.amount)+'</div>'+textField('Коментар ПТО','note','',!accept);submit=accept?'Погодити звіт':'Повернути звіт';handler=true}
 if(!handler)return;openModal(title,form('<div class="compact-op"><b>№'+r.id+' · '+esc(r.project)+'</b><div class="muted">'+esc(r.person)+' · '+esc(workSummary(r))+'</div></div><div class="notice">Сума заявки: <b>'+money(r.amount)+'</b></div>'+fields+'<details class="review-works"><summary>Переглянути '+worksOf(r).length+' позицій робіт</summary>'+workDetails(r)+'</details>',submit));attachForm(f=>send({...Object.fromEntries(f),action,id:r.id,pid}))
}
function exportCSV(){const rows=[['№ заявки','Головний інженер','Прораб','Виконавець','Назва об’єкта','Дата заявки','Назва роботи','Одиниця виміру','Кількість','Ціна за од.','Сума за роботу','Сума заявки','Погоджено','Отримав','Дата останньої видачі','Треба отримати','Відзвітував','Дата погодження останнього звіту','Треба відзвітувати','Статус'],...filtered(viewRequests()).map(r=>[r.id,engineerOf(r),r.person,r.executor||'',r.project,dateFmt(r.created),worksOf(r).map(w=>w.title).join(' | '),worksOf(r).map(w=>w.unit||'').join(' | '),worksOf(r).map(w=>w.quantity??'').join(' | '),worksOf(r).map(w=>w.price??'').join(' | '),worksOf(r).map(w=>lineAmount(w)??'').join(' | '),r.amount,r.approved,paid(r),dateFmt(r.payments.at(-1)?.date),r.stage==='approved'?due(r):'',reported(r),dateFmt(r.reports.filter(x=>x.state==='accepted').at(-1)?.review),outstanding(r),statuses[status(r)]])];let csv='\ufeff'+rows.map(row=>row.map(v=>{let s=String(v);if(/^[=+\-@\t\r]/.test(s))s="'"+s;return '"'+s.replaceAll('"','""')+'"'}).join(';')).join('\r\n');let url=URL.createObjectURL(new Blob([csv],{type:'text/csv;charset=utf-8'})),a=document.createElement('a');a.href=url;a.download='budkontrol-reiestr.csv';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);notify('Реєстр експортовано у CSV.')}
function exportLedger(){const type=view,rows=ledgerRows(type),data=[['Дата','№ заявки','Прораб','Назва об’єкта','Сума','Примітка / кому за що','Поточний залишок'],...rows.map(({r,x})=>[dateFmt(x.date),r.id,r.person,r.project,x.amount,x.note,type==='issued'?due(r):outstanding(r)])];const csv='\ufeff'+data.map(row=>row.map(v=>{let s=String(v??'');if(/^[=+\-@\t\r]/.test(s))s="'"+s;return '"'+s.replaceAll('"','""')+'"'}).join(';')).join('\r\n');let url=URL.createObjectURL(new Blob([csv],{type:'text/csv;charset=utf-8'})),a=document.createElement('a');a.href=url;a.download='budkontrol-'+type+'.csv';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);notify('Журнал експортовано у CSV.')}

document.addEventListener('click',e=>{const b=e.target.closest('button[data-view],button[data-act],button[data-open]');if(!b)return;if(b.dataset.view){go(b.dataset.view);return}if(b.dataset.open){let r=scoped().find(r=>r.id===Number(b.dataset.open));if(r)detail(r);return}const a=b.dataset.act,r=scoped().find(r=>r.id===Number(b.dataset.id));if(a==='staff')staffForm(staff.find(p=>p.id===Number(b.dataset.id)));else if(a==='close')$('#dialog').close();else if(a==='new')requestForm();else if(a==='edit'&&r)requestForm(r);else if(a==='inlinePay'&&r)saveInlinePayment(r);else if(a==='backupJson'&&role==='manager')downloadBackupJson();else if(a==='backupExcel'&&role==='manager')downloadBackupExcel();else if(a==='backupFolder'&&role==='manager')chooseBackupFolder();else if(a==='backupNow'&&role==='manager')createBackup(true);else if(a==='restoreLocal'&&role==='manager')restoreLocalBackup();else if(a==='export')exportCSV();else if(a==='exportLedger')exportLedger();else if(r)actForm(a,r,b.dataset.report)});
$('#menuToggle').onclick=()=>$('.sidebar').classList.toggle('open');

let token=sessionStorage.getItem('bkSession'),last='',busy=false,seq=0;
function clearSession(){sessionStorage.removeItem('bkPreviousTest');sessionStorage.removeItem('bkSession');sessionStorage.removeItem('bkRole');location.reload()}
async function api(url,data){
 const res=await fetch(url,{method:data?'POST':'GET',cache:'no-store',headers:{'X-Web-Session':token||'','X-Test-Role':sessionStorage.getItem('bkRole')||'','Content-Type':'application/json'},body:JSON.stringify(data)});
 if(res.status===403&&url==='/api/office'&&sessionStorage.getItem('bkRole')){clearSession();throw Error('Тестовий доступ завершено')}
 if(res.status===401&&token){clearSession();throw Error('Сесія завершена')}
 const obj=await res.json();if(!res.ok)throw Error(obj.error||'Помилка сервера');return obj
}
async function refresh(force=false){
 const n=++seq,x=await api('/api/office');
 if(seq!==n)return;
 const key=JSON.stringify([x.user,x.requests,x.projects,x.directory,x.staff]);
 if(last&&role!==x.user.role){location.reload();return}
 if(!force&&(busy||$('#dialog').open||document.activeElement.matches('input,textarea,select')||Array.from(document.querySelectorAll('[data-pay]')).some(el=>el.value)))return;
 if(force||last!==key){
 if(last&&role!==x.user.role){location.reload();return}
 training=!!x.user.tester;
 document.body.classList.toggle('training',training);
 role=x.user.role;people[role]=x.user.name;
 staff=x.staff||[];requests=x.requests;directory=x.directory;projectCatalog=x.projects;projects=x.projects.map(p=>p.name);
 for(const r of requests)if(!projects.includes(r.project))projects.push(r.project);
 const picker=$('#role');
 picker.hidden=picker.disabled=!x.user.can_test;
  const live=role==='administrator';
 picker.dataset.mode=x.user.tester||live?'selected':'work';
 const mode=$('#registerMode'),toggle=$('#switchRegister');
 mode.hidden=!x.user.office_admin;
 mode.dataset.live=String(live);
 $('#modeInfo').textContent=live?'Робочі заявки · Лише перегляд':training?'Тестові заявки':'Робочий кабінет';
 toggle.textContent=live?'До тестових заявок':'Робочі заявки';
 toggle.onclick=()=>{
   picker.value=live?(sessionStorage.getItem('bkPreviousTest')||'foreman'):'administrator';
   picker.onchange();
 };
 if(x.user.can_test){
   picker.innerHTML=(x.user.training_only?'':'<option value="">Робочий кабінет</option>')+Object.entries(roles).filter(([v])=>v!=='administrator'||x.user.office_admin).map(([v,n])=>'<option value="'+v+'">'+(v==='administrator'?'':'Тест · ')+n+'</option>').join('');
 }
 picker.onchange=()=>{
   if(busy){picker.value=role;return}
   if([...document.querySelectorAll('[data-pay]')].some(el=>el.value)&&!confirm('Незбережені суми буде втрачено. Змінити роль?')){picker.value=role;return}
   if(training)sessionStorage.setItem('bkPreviousTest',role);
   sessionStorage.setItem('bkRole',picker.value);location.reload();
 };
 $('#who').textContent=(x.user.tester?'🟥 ТЕСТ · ':'')+x.user.name+' · '+roles[role];
 render();last=key;
 if(x.user.can_test&&!x.user.tester&&!live)picker.value='';
 $('#login').hidden=true;$('.shell').style.display='';
 }
 $('#sync').textContent='Оновлено '+new Date().toLocaleTimeString('uk-UA')
}
async function send(body,url='/api/action'){
 if(busy)return;busy=true;seq++;
 try{
 const result=await api(url,body);
 $('#dialog').close();paymentDrafts={};last='';
 try{await refresh(true);notify(result.id?'Заявка №'+result.id+' збережена':'Збережено')}catch{notify('Збережено. Оновіть сторінку.')}
 }catch(e){if($('#dialog').open&&$('#formError'))$('#formError').textContent=e.message;else notify(e.message)}
 finally{busy=false}
}
$('#login').onsubmit=async e=>{
 e.preventDefault();
 try{token=(await api('/api/login',{code:$('#code').value.trim()})).token;sessionStorage.setItem('bkSession',token);$('#code').value='';await refresh(true)}
 catch(e){$('#error').textContent=e.message}
};
$('#logout').onclick=async()=>{try{await api('/api/logout',{})}finally{clearSession()}};
function poll(){if(token&&!busy&&!document.hidden)refresh().catch(()=>{$('#sync').textContent='Зв’язок втрачено';$('#error').textContent='Сервер недоступний'})}
poll();setInterval(poll,10000);document.addEventListener('visibilitychange',poll);
