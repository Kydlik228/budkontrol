import os,tempfile,threading,urllib.request as http,urllib.parse as url,time,json,hashlib,hmac
from pathlib import Path
from http.server import ThreadingHTTPServer
tmp=tempfile.TemporaryDirectory()
os.environ.update(DB_PATH=tmp.name+'/test.db',DATA_DIR=tmp.name,BOT_TOKEN='test',DEV_MODE='0',SEED_DEMO_IF_EMPTY='0',SITE_DIR=str(Path('site').resolve()))
os.environ["BK_STORAGE"]="sqlite"
os.environ.pop("DATABASE_URL",None)
import bot,api_server as api
d=bot.Database(bot.DB_PATH)
for i,r in enumerate(['foreman','manager','pto','accountant','foreman'],1):d.upsert_user(i,'','Test'+str(i),r,'Саша')
d.add_project('Office','Test')
server=ThreadingHTTPServer(('127.0.0.1',0),api.BudKontrolHandler)
threading.Thread(target=server.serve_forever,daemon=True).start()
base='http://127.0.0.1:'+str(server.server_port)
def mini():
 p={'user':'{"id":1}','auth_date':str(int(time.time()))}
 k=hmac.digest(b'WebAppData',b'test','sha256')
 p['hash']=hmac.new(k,('\n'.join(f'{a}={p[a]}' for a in sorted(p))).encode(),hashlib.sha256).hexdigest()
 return json.load(http.urlopen(http.Request(base+'/api/requests',json.dumps(dict(object_name='Office',items='MiniWork',amount=155)).encode(),{'X-Telegram-Init-Data':url.urlencode(p)})))['id']
def call(path,body=None,t='',role=''):
 req=http.Request(base+'/api/'+path,None if body is None else json.dumps(body).encode(),{'X-Web-Session':t,'X-Test-Role':role})
 return json.load(http.urlopen(req))
def login(i):
 code=d.web_token(i)
 t=call('login',{'code':code})['token']
 assert not d.web_user(code,True)
 return t
m=login(2)
d.create_request(d.get_user(1),'Office','X',[dict(title='BotWork',quantity=2,unit='м',price_kop=131)])
i=mini()
assert {r['title'] for r in call('office',t=m)['requests']}=={'BotWork','MiniWork'}
assert not call('office',t=login(5))['requests']
f=login(1)
call('requests',dict(object_name='Office',items='SiteWork',amount=200),f)
assert len(d.list_requests(d.get_user(1)))==3
call('action',dict(action='approve',amount=155,id=i),login(3))
call('action',dict(action='pay',amount=12,id=i),login(4))
assert d.get_request(i)['paid_kop']==1200
import subprocess
os.environ['BK_TEST_NAME']='Test5'
api.TEST_ID=bot.resolve_tester(d)
assert api.TEST_ID=='5'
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
for role in api.TEST_ROLES:
 assert call('office',t=tester,role=role)['user']['role']==role
assert api.get_database().training_db().get_request(ti)['paid_kop']==1000
assert d.get_user(5)['role']=='foreman' and len(d.list_requests())==3
bot.TRAINING_ACCOUNTS={"6":"Tester"}
guest=login(6)
assert call("office",t=guest)["user"]["training_only"]
for role in api.TEST_ROLES:
    snapshot=call("office",t=guest,role=role)
    assert snapshot["user"]["role"]==role and [r["id"] for r in snapshot["requests"]]==[ti] and not snapshot["requests"][0]["own"]
try: call("action",dict(action="report",id=ti,amount=1),guest,"foreman")
except http.HTTPError as ex: assert ex.code==403
else: raise AssertionError("foreign report")
assert not d.get_user(6)
b=bot.BudKontrolBot(d,None,"")
messages=[]
b.send=lambda chat,text,reply_markup=None:messages.append((text,reply_markup))
b.answer_cb=lambda *args:None
def command(uid,text):
    b.handle_message(dict(chat=dict(type="private",id=uid),**{"from":{"id":uid}},text=text))
command(6,"/test")
assert "Sandbox" in str(messages[-1])
b.handle_callback({"id":"cb","from":{"id":6},"message":{"chat":{"type":"private","id":6}},"data":f"training:open:{ti}"})
assert "Sandbox" in messages[-1][0] and "ТЕСТ" in messages[-1][0]
command(6,"/test Site | Paint | 123")
assert "Paint" in messages[-1][0]
assert call("office",t=tester,role="foreman")["requests"][0]["title"]=="Paint"
command(5,"/test")
assert "Paint" in str(messages[-1])
command(1,"/test")
assert "відсутній" in messages[-1][0]
assert len(d.list_requests())==3
with tempfile.TemporaryDirectory() as old:
    root=Path(old)
    for uid in (5,6):
        prior=bot.Database(root/f"training-{uid}.sqlite",training=True)
        actor=dict(tg_id=uid,full_name=str(uid),role="foreman",engineer="Саша")
        rid=prior.create_request(actor,"Site","X",[dict(title="Example",quantity=1,unit="шт",price_kop=200)])["id"]
        prior.approve_request(rid,d.get_user(3),200)
        prior.add_payment(rid,d.get_user(4),100,"cash","","2026-01-01")
        prior.create_report(rid,actor,100,"",[],report_id="same")
    merged=bot.Database(root/"training-shared.sqlite",training=True)
    merged.merge_training()
    merged.merge_training()
    rr=merged.list_requests()
    assert len(rr)==2 and all(r["paid_kop"]==100 and r["pending_kop"]==100 for r in rr)
    assert len(set(r["id"] for r in rr))==2

# ADMIN_TESTS
def denied(fn):
    try: fn()
    except http.HTTPError as ex: assert ex.code==403
    else: raise AssertionError("access not denied")
denied(lambda: call("office",t=guest,role="administrator"))
bot.OFFICE_ADMINS={"primary":"Primary","6":"Tester","7":"Extra"}
extra=login(7)
for session in (tester,guest,extra):
    live=call("office",t=session,role="administrator")
    assert live["user"]["office_admin"] and live["user"]["role"]=="administrator"
    assert {r["title"] for r in live["requests"]}=={"BotWork","MiniWork","SiteWork"}
    denied(lambda:call("action",dict(action="pay",id=i,amount=1),session,"administrator"))
    denied(lambda:call("requests",dict(object_name="A",items="B",amount=1),session,"administrator"))
    assert {r["title"] for r in call("office",t=session,role="pto")["requests"]}=={"Paint","Sandbox"}
denied(lambda:call("office",t=f,role="administrator"))
assert len([p for p in live["staff"] if p["admin"]])==3
assert "staff" not in call("office",t=guest,role="manager")
d.upsert_user(8,"","Eight","pending")
change=dict(action="staff",id=8,oldRole="pending",oldEngineer="",newRole="foreman",engineer="Олег")
denied(lambda:call("action",change,guest,"manager"))
call("action",change,guest,"administrator")
assert d.get_user(8)["engineer"]=="Олег"
eight=login(8)
call("action",dict(change,oldRole="foreman",oldEngineer="Олег",newRole="blocked"),extra,"administrator")
assert not d.web_user(eight) and not d.get_user(8)["active"]
call("action",dict(change,oldRole="blocked",newRole="pto"),tester,"administrator")
assert d.get_user(8)["role"]=="pto" and d.get_user(8)["active"]
subprocess.run(['node','test_ui.cjs',base,extra],check=True,env=dict(os.environ,UI_ROLE='administrator'))
def live_cb(uid):
    b.handle_callback({"id":"cb","from":{"id":uid},"message":{"chat":{"type":"private","id":uid}},"data":"office:list:0"})
live_cb(7)
assert "BotWork" in str(messages[-1]) and "Paint" not in str(messages[-1])
before=len(messages)
live_cb(1)
assert len(messages)==before
bot.OFFICE_ADMINS={}
denied(lambda:call("office",t=guest,role="administrator"))
d.upsert_user(6,"","Tester","pending")
assert call("office",t=guest)["user"]["tester"]
d.upsert_user(6,"","Tester","blocked",active=0)
assert not d.web_user(guest)
subprocess.run(['node','test_ui.cjs',base,m,f],check=True)
print('PASS')
server.shutdown()
