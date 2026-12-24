import os,tempfile,threading,urllib.request as http,urllib.parse as url,time,json,hashlib,hmac
from pathlib import Path
from http.server import ThreadingHTTPServer
tmp=tempfile.TemporaryDirectory()
os.environ.update(DB_PATH=tmp.name+'/test.db',DATA_DIR=tmp.name,BOT_TOKEN='test',DEV_MODE='0',SEED_DEMO_IF_EMPTY='0',SITE_DIR=str(Path('site').resolve()))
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
def call(path,body=None,t=''):
 req=http.Request(base+'/api/'+path,None if body is None else json.dumps(body).encode(),{'X-Web-Session':t,'Content-Type':'application/json'})
 return json.load(http.urlopen(req))
def login(i):
 code=d.web_token(i)
 t=call('login',{'code':code})['token']
 assert not d.web_user(code,True)
 return t
m=login(2)
os.environ.update(BK_ADMIN_PIN='92831',BK_USER_PIN='7283')
def pin_call(code,cookie="",remember=False):
 req=http.Request(base+'/api/login',json.dumps(dict(code=code,remember=remember)).encode(),{'Content-Type':'application/json','Cookie':cookie})
 try:
  with http.urlopen(req) as res:
   return res.headers.get('Set-Cookie','').split(';')[0],json.load(res)['token']
 except http.HTTPError as ex:
  assert ex.code==401
  return None
assert not pin_call('92831')
for uid,pin,other in [(1,'7283','92831'),(2,'92831','7283')]:
 cookie,_=pin_call(d.web_token(uid),remember=True)
 assert not pin_call(other,cookie)
 _,session=pin_call(pin,cookie)
 assert call('office',t=session)['user']['tg_id']==uid
 http.urlopen(http.Request(base+'/api/logout',b'{"forget":true}',{'Cookie':cookie,'X-Web-Session':session,'Content-Type':'application/json'})).close()
 assert not pin_call(pin,cookie)
cookie,_=pin_call(d.web_token(1),remember=True)
for _ in range(5): assert not pin_call('0000',cookie)
assert not pin_call('7283',cookie)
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
subprocess.run(['node','test_ui.cjs',base,m,f],check=True)
print('PASS')
server.shutdown()
