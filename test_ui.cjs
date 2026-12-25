const fs=require('fs'),vm=require('vm'),els={};
global.document={querySelector(q){return els[q]??={classList:{toggle(){}},showModal(){},style:{},addEventListener(){},dataset:{}}},body:{classList:{toggle(){}},dataset:{}},addEventListener(){}}
global.sessionStorage={getItem(k){return k==='bkRole'?process.env.UI_ROLE:null}}
const orig=fetch;global.fetch=(url,opt)=>orig(process.argv[2]+url,opt)
vm.runInThisContext(fs.readFileSync('site/app.js','utf8')+fs.readFileSync('site/backup.js','utf8')+`
(async()=>{for(const t of process.argv.slice(3)){
 last='';token=t;await refresh(true);
 if(!$('#content').innerHTML.includes('MiniWork'))throw Error('missing');
 for(const r of requests)detail(r);console.log(role,requests.length)
 if(process.env.UI_ROLE==='administrator'){
  if(role!=='administrator'||!navItems().includes('teams'))throw Error('admin nav');
  view='teams';render();
  if(!$('#content').innerHTML.includes('Змінити доступ')||!$('#content').innerHTML.includes('Адміністратор'))throw Error('staff missing');
 }
}process.exit(0)})()`)
