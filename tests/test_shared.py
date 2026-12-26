import os,tempfile,urllib.request as http,urllib.parse as url,time,json,hashlib,hmac
from pathlib import Path
tmp=tempfile.TemporaryDirectory()
os.environ.update(DB_PATH=tmp.name+'/test.db',DATA_DIR=tmp.name,BOT_TOKEN='test',BK_ENV_FILE=os.devnull,TWO_FACTOR_REQUIRED='false',SITE_DIR=str(Path('frontend-old').resolve()))
os.environ["BK_STORAGE"]="sqlite"
os.environ.pop("DATABASE_URL",None)
from app.auth.permissions import is_office_admin
from app.common.constants import TEST_ROLES
from app.common.dates import today_kyiv
from app.core.config import settings
from app.core.database import Database
from app.core.deps import get_training_services
from app.core.factories import build_services
from app.training.service import resolve_tester
from tests.live_server import LiveServer
d=build_services(Database(settings.DB_PATH))
for i,r in enumerate(['foreman','manager','pto','accountant','foreman'],1):d.user_repo.upsert(i,'','Test'+str(i),r,'Саша')
d.projects.add('Office','Test')
server=LiveServer()
base=server.url
def mini():
 p={'user':'{"id":1}','auth_date':str(int(time.time()))}
 k=hmac.digest(b'WebAppData',b'test','sha256')
 p['hash']=hmac.new(k,('\n'.join(f'{a}={p[a]}' for a in sorted(p))).encode(),hashlib.sha256).hexdigest()
 signed=url.urlencode(p)
 token=call('mini',dict(initData=signed))['token']
 assert call('office',t=token)['user']['tg_id']==1
 try:call('mini',dict(initData=signed+'x'))
 except http.HTTPError as ex:assert ex.code==401
 else:raise AssertionError('forged signature')
 assert http.urlopen(base+'/webapp/').read()==http.urlopen(base+'/').read()
 assert http.urlopen(base+'/webapp/src/main.js').read()==http.urlopen(base+'/src/main.js').read()
 return json.load(http.urlopen(http.Request(base+'/api/requests',json.dumps(dict(object_name='Office',items='MiniWork',amount=155)).encode(),{'X-Telegram-Init-Data':url.urlencode(p)})))['id']
def call(path,body=None,t='',role=''):
 req=http.Request(base+'/api/'+path,None if body is None else json.dumps(body).encode(),{'X-Web-Session':t,'X-Test-Role':role,'Content-Type':'application/json'})
 return json.load(http.urlopen(req))
def login(i):
 return d.auth.create_token(i,'session')
m=login(2)
d.requests.create(d.user_repo.get(1),'Office','X',[dict(title='BotWork',quantity=2,unit='м',price_kop=131)])
i=mini()
assert {r['title'] for r in call('office',t=m)['requests']}=={'BotWork','MiniWork'}
assert not call('office',t=login(5))['requests']
f=login(1)
call('requests',dict(object_name='Office',items='SiteWork',amount=200),f)
assert len(d.requests.get_visible(d.user_repo.get(1)))==3
call('action',dict(action='approve',amount=155,id=i),login(3))
call('action',dict(action='pay',amount=12,id=i),login(4))
assert d.requests.get(i)['paid_kop']==1200
import subprocess
settings.TEST_NAME='Test5'
resolve_tester(d.meta,d.user_repo)
assert settings.TEST_TG_ID=='5'
tester=login(5)
assert not call('office',t=tester,role='manager')['requests']
assert call('office',t=tester)['user']['can_test']
assert not call('office',t=tester)['user']['tester']
try: call('office',t=f,role='manager')
except http.HTTPError as ex: assert ex.code==403
else: raise AssertionError('unauthorized role change')
call('action',dict(action='project',name='Training'),tester,'manager')
ti=call('requests',dict(object_name='Training',items='Sandbox',amount=100),tester,'foreman')['id']
call('action',dict(action='approve',amount=100,id=ti),tester,'pto')
call('action',dict(action='pay',amount=10,id=ti),tester,'accountant')
for role in TEST_ROLES:
 assert call('office',t=tester,role=role)['user']['role']==role
assert get_training_services().requests.get(ti)['paid_kop']==1000
assert d.user_repo.get(5)['role']=='foreman' and len(d.requests.get_visible())==3
settings.TRAINING_ACCOUNTS={"6":"Tester"}
guest=login(6)
assert call("office",t=guest)["user"]["training_only"]
for role in TEST_ROLES:
    snapshot=call("office",t=guest,role=role)
    assert snapshot["user"]["role"]==role and [r["id"] for r in snapshot["requests"]]==[ti] and not snapshot["requests"][0]["own"]
try: call("action",dict(action="report",id=ti,amount=1),guest,"foreman")
except http.HTTPError as ex: assert ex.code==403
else: raise AssertionError("foreign report")
assert not d.user_repo.get(6)
call("action",dict(action="project",name="Site"),guest,"manager")
call("operation",dict(action="new",clientId="new",project="Site",executor="Test",due=today_kyiv(),
 workItems=[dict(title="Paint",quantity=1,unit="шт",price=123)]),guest,"foreman")
assert call("office",t=tester,role="foreman")["requests"][0]["title"]=="Paint"
assert not get_training_services().db.conn.execute("SELECT key FROM meta WHERE key LIKE 'notice:%'").fetchall()
assert len(d.requests.get_visible())==3
with tempfile.TemporaryDirectory() as old:
    root=Path(old)
    for uid in (5,6):
        prior=build_services(Database(root/f"training-{uid}.sqlite",training=True))
        actor=dict(tg_id=uid,full_name=str(uid),role="foreman",engineer="Саша")
        rid=prior.requests.create(actor,"Site","X",[dict(title="Example",quantity=1,unit="шт",price_kop=200)])["id"]
        prior.requests.approve(rid,d.user_repo.get(3),200)
        prior.payments.add(rid,d.user_repo.get(4),100,"cash","","2026-01-01")
        prior.reports.create(rid,actor,100,"",report_id="same")
    merged=build_services(Database(root/"training-shared.sqlite",training=True))
    merged.training.merge_personal_databases()
    merged.training.merge_personal_databases()
    rr=merged.requests.get_visible()
    assert len(rr)==2 and all(r["paid_kop"]==100 and r["pending_kop"]==100 for r in rr)
    assert len(set(r["id"] for r in rr))==2

# ADMIN_TESTS
def denied(fn):
    try: fn()
    except http.HTTPError as ex: assert ex.code==403
    else: raise AssertionError("access not denied")
denied(lambda: call("office",t=guest,role="administrator"))
settings.OFFICE_ADMINS={"primary":"Primary","6":"Tester","7":"Extra"}
extra=login(7)
for session in (tester,guest,extra):
    office=call("office",t=session,role="officePto")["user"]
    assert office["role"]=="pto" and not office["tester"]
    live=call("office",t=session,role="administrator")
    assert live["user"]["office_admin"] and live["user"]["role"]=="administrator"
    assert {r["title"] for r in live["requests"]}=={"BotWork","MiniWork","SiteWork"}
    denied(lambda:call("action",dict(action="pay",id=i,amount=1),session,"administrator"))
    denied(lambda:call("requests",dict(object_name="A",items="B",amount=1),session,"administrator"))
    assert {r["title"] for r in call("office",t=session,role="pto")["requests"]}=={"Paint","Sandbox"}
denied(lambda:call("office",t=f,role="administrator"))
denied(lambda:call("office",t=f,role="officePto"))
assert len([p for p in live["staff"] if p["admin"]])==3
assert "staff" not in call("office",t=guest,role="manager")
d.user_repo.upsert(8,"","Eight","pending")
change=dict(action="staff",id=8,oldRole="pending",oldEngineer="",newRole="foreman",engineer="Олег")
denied(lambda:call("action",change,guest,"manager"))
call("action",change,guest,"administrator")
assert d.user_repo.get(8)["engineer"]=="Олег"
eight=login(8)
call("action",dict(change,oldRole="foreman",oldEngineer="Олег",newRole="blocked"),extra,"administrator")
assert not d.auth.get_session_user(eight) and not d.user_repo.get(8)["active"]
call("action",dict(change,oldRole="blocked",newRole="pto"),tester,"administrator")
assert d.user_repo.get(8)["role"]=="pto" and d.user_repo.get(8)["active"]
subprocess.run(['node','tests/test_ui.cjs',base,extra],check=True,env=dict(os.environ,UI_ROLE='administrator'))
d.user_repo.upsert(99,"","олег","engineerO","Олег")
oleg=login(99)
rename=dict(action="staff",id=99,oldRole="engineerO",oldEngineer="Олег",oldName="олег",newRole="keep",newName="Олег Тестовий")
call("action",rename,tester,"administrator")
assert d.auth.get_session_user(oleg)["full_name"]=="Олег Тестовий" and d.user_repo.get(99)["role"]=="engineerO" and d.user_repo.get(99)["engineer"]=="Олег"
for bad in (rename,dict(rename,oldName="Олег Тестовий",newName="   ")):
    try:call("action",bad,tester,"administrator")
    except http.HTTPError as ex:assert ex.code==400
    else:raise AssertionError("invalid rename")
def staff(uid,actor=extra,**change):
 current=d.user_repo.get(uid)
 call("action",dict(dict(action="staff",id=uid,oldRole=current["role"],oldEngineer=current["engineer"],engineer=""),**change),actor,"administrator")
assert d.users.request_access(900,"Тестовий") and not d.users.request_access(900,"Тестовий")
staff(900,newRole="foreman",engineer="Олег")
assert d.user_repo.get(900)["engineer"]=="Олег"
old=login(900)
staff(900,newRole="pto")
assert not d.auth.get_session_user(old) and d.user_repo.get(900)["role"]=="pto"
staff(900,newRole="blocked")
assert not d.auth.get_profile(900)
assert d.notifications.get_pending()
settings.TEMP_ADMIN_ID="902"
settings.TEMP_ADMIN_END=int(time.time())+600
d.user_repo.upsert(902,"","Test Temp","pending")
temp=login(902)
assert d.users.is_active_admin(902) and call("office",t=temp)["user"]["role"]=="administrator"
assert d.user_repo.get(902)["role"]=="pending"
settings.TEMP_ADMIN_END=int(time.time())-1
assert not d.users.is_active_admin(902) and not d.auth.get_session_user(temp)
assert not is_office_admin(902)
settings.TEMP_ADMIN_ID=""
staff(5,tester,newRole="accountant")
assert call("office",t=tester)["user"]["role"]=="accountant"
d.users.ensure_protected_admins()
assert d.user_repo.get(5)["role"]=="accountant"
assert call("office",t=tester,role="administrator")["user"]["role"]=="administrator"
call("action",dict(action="staff",id=5,oldRole="accountant",oldEngineer="",newRole="foreman",engineer="Олег"),tester,"administrator")
assert call("office",t=tester)["user"]["role"]=="foreman" and d.user_repo.get(5)["engineer"]=="Олег"
settings.OFFICE_ADMINS={}
denied(lambda:call("office",t=guest,role="administrator"))
d.user_repo.upsert(6,"","Tester","pending")
assert call("office",t=guest)["user"]["tester"]
d.user_repo.upsert(6,"","Tester","blocked",active=0)
assert not d.auth.get_session_user(guest)
subprocess.run(['node','tests/test_ui.cjs',base,m,f],check=True)
print('PASS')
server.shutdown()
