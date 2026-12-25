import os, tempfile, base64, json, uuid, datetime
from pathlib import Path
from http.server import ThreadingHTTPServer
import urllib.request as http, urllib.error,threading
tmp=tempfile.TemporaryDirectory()
os.environ.update(DB_PATH=tmp.name+'/v23.db',DATA_DIR=tmp.name,BOT_TOKEN='test',BK_ENV_FILE=os.devnull,BK_STORAGE='sqlite')
os.environ.pop('DATABASE_URL',None)
from app.common.dates import today_kyiv
from app.core.config import settings
from app.core.deps import get_live_services, get_training_services
from app.main import RequestHandler
db=get_live_services()
tokens={}
for i,r in enumerate(['foreman','pto','accountant','manager','foreman'],1):
 db.user_repo.upsert(i,'','Tester'+str(i),r,'Саша' if i==1 else 'Олег')
 tokens[i]=db.auth.create_token(i,'session')
srv=ThreadingHTTPServer(('127.0.0.1',0),RequestHandler)
threading.Thread(target=srv.serve_forever,daemon=True).start()
base='http://127.0.0.1:'+str(srv.server_port)
def call(uid,body=None,path='operation',expect=200):
 try:
  res=http.urlopen(http.Request(base+'/api/'+path,json.dumps(body).encode() if body else None,{'X-Web-Session':tokens[uid],'X-Test-Role':'administrator' if uid==7 else ''}))
  assert expect==200
  return res.read() if path.startswith('file?') else json.load(res)
 except urllib.error.HTTPError as ex:
  assert ex.code==expect,(ex.code,ex.read())
def read(rid):
 return next(r for r in call(2,path='office')['requests'] if r['id']==rid)
def action(i,rid,a,expect=200,**fields):
 return call(i,dict(action=a,id=rid,version=read(rid)['version'],**fields),expect=expect)
call(2,dict(name='A',engineer='Саша'),'project')
assert 'A' not in [x['name'] for x in call(5,path='office')['projects']]
today=today_kyiv()
work=dict(action='new',clientId='a',project='A',executor='X',workItems=[dict(title='Paint',unit='m',quantity=3,price=50)],due=today)
call(5,work,expect=400)
rid=call(1,work)['id']
assert rid==call(1,work)['id']
for kind,key in [('request',rid),('project','A')]:
 a=dict(kind=kind,id=key,tab='first')
 b=dict(a,tab='second')
 other=3 if kind=='request' else 4
 assert not call(2,a,'editors')['names']
 assert call(other,b,'editors')['names']==['Tester2']
 assert call(2,a,'editors')['names']==['Tester'+str(other)]
 call(5,a,'editors',403)
 call(other,dict(b,leave=True),'editors')
 assert not call(2,a,'editors')['names']
 call(2,dict(a,leave=True),'editors')
call(2,dict(action='assign',name='A',engineer='Олег',previous='Обидва'),'project',409)
version=read(rid)['version']
action(2,rid,'return',note='fix',workFlags=[1])
assert read(rid)['workFlags']==[1]
call(1,dict(work,id=rid,version=version,action='edit'),expect=409)
call(1,dict(work,id=rid,version=read(rid)['version'],action='edit'))
action(2,rid,'approve',amount=150)
action(1,rid,'report',amount=100)
pid=read(rid)['reports'][0]['id']
action(2,rid,'acceptReport',reportId=pid)
action(3,rid,'post1c',reportId=pid,reference='   ',expect=400)
action(3,rid,'post1c',reportId=pid,reference='  Д-125  ')
assert read(rid)['reports'][0]['posting']['reference']=='Д-125'
action(3,rid,'pay',amount=50,method='Готівка',date=today)
assert db.requests.get(rid)['paid_kop']==5000
rid2=call(1,dict(work,clientId='b'))['id']
action(2,rid2,'approve',amount=150)
action(2,rid,'transferReport',reportId=pid,reason='test',targets=[dict(id=rid2,version=read(rid2)['version'],amount=100)])
assert db.requests.get(rid2)['reported_kop']==10000 and db.requests.get(rid)['reported_kop']==0
action(3,rid,'correct1c',correctionId=read(rid)['corrections'][0]['id'])
raw='iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII='
photo_request=call(1,dict(work,clientId='photos',_uploads=[dict(name='test.png',data=raw),dict(name='keep.png',data=raw)]))['id']
key=read(photo_request)['attachments'][0]['key']
photo_path=f'file?id={photo_request}&key={key}'
assert call(1,path=photo_path)==base64.b64decode(raw)
action(2,photo_request,'return',note='Замініть фото')
assert call(1,path=photo_path)==base64.b64decode(raw)
assert any(n['uid']==1 and n['text']==f"БудКонтроль · №{photo_request}\n🔴 ❗ Заявку повернуто на доопрацювання" for n in (json.loads(row[0]) for row in db.db.conn.execute("SELECT value FROM meta WHERE key LIKE 'notice:%'")))
edit=dict(work,action='edit',id=photo_request,version=read(photo_request)['version'])
call(1,dict(edit,removePhotos=['unknown']),expect=400)
call(1,dict(edit,removePhotos=[key]))
call(1,path=photo_path,expect=404)
assert read(photo_request)['files']==['keep.png']
for kind in ['car','materials','generator']:
 rid=call(1,dict(action='newReceipt',receiptType=kind,clientId=kind,project='A',receiptItems=[dict(amount=500,fileIndex=0)],due=today,_uploads=[dict(name='img.png',data=raw)]))['id']
 key=read(rid)['receipts'][0]['photo']['key']
 path=f'file?id={rid}&key={key}'
 assert call(2,path=path)==base64.b64decode(raw)
 call(5,path=path,expect=404)
 if kind=='car':
  action(2,rid,'return',note='Нечіткий чек')
  assert call(1,path=path)==base64.b64decode(raw)
  action(1,rid,'editReceipt',receiptType=kind,project='A',due=today,receiptItems=[dict(amount=500,fileIndex=0)],_uploads=[dict(name='updated.png',data=raw)])
  call(1,path=path,expect=404)
  assert read(rid)['receipts'][0]['photo']['name']=='updated.png'
 action(2,rid,'approve',amount=400,expect=400)
 action(2,rid,'approve',amount=500)
 action(3,rid,'post1c',reportId='receipt',expect=400)
 action(3,rid,'post1c',reportId='receipt',reference='',expect=400)
 assert not read(rid).get('posting')
 action(3,rid,'post1c',reportId='receipt',reference='нема')
 assert read(rid)['posting']['reference']=='нема'
 action(3,rid,'post1c',reportId='receipt',expect=409)
 action(3,rid,'pay',amount=500,method='Готівка',date=today)
 assert db.requests.get(rid)['outstanding_kop']==0
rid=call(1,dict(work,clientId='cancel'))['id']
action(1,rid,'cancelRequest',expect=400)
action(1,rid,'cancelRequest',confirmed=True)
assert read(rid)['restoreUntil']
action(3,rid,'restoreRequest',expect=403)
action(5,rid,'restoreRequest',expect=404)
action(1,rid,'restoreRequest')
assert db.requests.get(rid)['stage']=='new'
action(1,rid,'restoreRequest',expect=409)
action(1,rid,'cancelRequest',confirmed=True)
assert not db.requests.get(rid)
notices=[json.loads(row[0]) for row in db.db.conn.execute("SELECT value FROM meta WHERE key LIKE 'notice:%'").fetchall()]
assert any(n["uid"]==1 and "оплату" in n["text"] for n in notices)
assert any(n["uid"]==2 and "чеки" in n["text"] for n in notices)
assert any(n["uid"]==3 and "погоджено" in n["text"] for n in notices)
assert all(n["uid"]!=5 for n in notices)
assert all('Tester' not in n['text'] for n in notices if n['uid']==1)
assert any(n['uid']==2 and 'Повернув на доопрацювання: Tester2' in n['text'] and 'Заявку подав: Tester1' in n['text'] for n in notices)
assert any('🟡 Звіт очікує погодження' in n['text'] for n in notices)
assert any('🟢 Звіт погоджено' in n['text'] for n in notices)
from telegram_bot.delivery import NotificationDelivery
delivery=NotificationDelivery()
delivery.services=db
assert delivery.owns_request(1,rid) and not delivery.owns_request(5,rid)
import subprocess
subprocess.run(["node","tests/test_ui.cjs",base,*list(tokens.values())[:4]],check=True,env=dict(os.environ,V23="1"))
settings.OFFICE_ADMINS={"7":"Example"}
tokens[7]=db.auth.create_token(7,'session')
assert call(1,path='office')['contacts'][0]['id']=='7'
call(7,dict(name='Admin site',engineer='Саша'),'project')
call(7,dict(action='assign',name='Admin site',engineer='Олег'),'project')
rid=call(1,dict(work,clientId='admin-test'))['id']
action(7,rid,'ptoEdit',reason='fix',project='A',executor='Changed',workItems=work['workItems'])
action(7,rid,'approve',amount=150)
action(7,rid,'pay',amount=50,method='Готівка',date=today)
assert db.requests.get(rid)['paid_kop']==5000
assert read(rid)['history'][-1]['role']=='Адміністратор'
action(1,rid,'cancelRequest',expect=403)
action(3,rid,'cancelRequest',expect=403)
action(7,rid,'cancelRequest',confirmed=True)
assert not db.requests.get(rid) and read(rid)['payments'][0]['amount']==50
assert read(rid)['history'][-1]['role']=='Адміністратор'
assert any('Видалив: ' in row[0] and 'Заявку подав: Tester1' in row[0] for row in db.db.conn.execute("SELECT value FROM meta WHERE key LIKE 'notice:%'"))
action(1,rid,'restoreRequest',expect=403)
action(2,rid,'restoreRequest')
assert db.requests.get(rid)['paid_kop']==5000 and len(read(rid)['payments'])==1
assert read(rid)['stage']=='approved'
rid=call(1,dict(work,clientId='pto-cancel'))['id']
action(5,rid,'cancelRequest',expect=404)
action(2,rid,'approve',amount=150)
action(2,rid,'cancelRequest',confirmed=True)
assert not db.requests.get(rid) and read(rid)['stage']=='cancelled'
key='v23:'+str(rid)
extra=db.meta.get(key)
extra['cancelledAt']=(datetime.datetime.now(datetime.timezone.utc)-datetime.timedelta(days=7)).isoformat()
db.meta.put(key,extra)
assert not read(rid)['restoreUntil']
action(7,rid,'restoreRequest',expect=409)
assert not db.requests.get(rid)
if os.getenv("UI_CHECK"):
 import subprocess
 settings.OFFICE_ADMINS={"7":"Example"}
 get_training_services().projects.add("Example","Test")
 subprocess.run(["node","tests/browser_test.cjs",base],check=True,env=dict(os.environ,BK_LOCAL_CODE=db.auth.create_token(7)))
srv.shutdown()
print("PASS v23")
