"""Local API smoke test. Start server with a disposable SQLite database first."""
import json, sys, urllib.request, urllib.error
base=sys.argv[1] if len(sys.argv)>1 else 'http://127.0.0.1:3000'
def call(path,method='GET',data=None):
    req=urllib.request.Request(base+path,method=method,data=json.dumps(data).encode() if data is not None else None,headers={'Content-Type':'application/json'})
    with urllib.request.urlopen(req,timeout=25) as r:
        b=r.read();return r.status,json.loads(b) if b and path.startswith('/api/') else b
assert call('/api/health')[1]['status']=='ok'
p=call('/api/profiles')[1];assert len(p)==30 and all(len(x['intensities'])==48 for x in p)
t=call('/api/demo/reset','POST')[1];assert len(t)==4
status,new=call('/api/tasks','POST',{'name':'Test task','duration_slots':1,'deadline_slot':48,'power_w':123})
assert status==201 and new['name']=='Test task'
updated=call('/api/tasks/'+new['id'],'PUT',{'name':'Edited task','duration_slots':2,'deadline_slot':48,'power_w':123})[1]
assert updated['name']=='Edited task'
assert call('/api/tasks/'+new['id'],'DELETE')[0]==204
assert len(call('/api/tasks')[1])==4
r=call('/api/compare','POST',{'tasks':t,'profile':p[14]})[1]
assert len(r['comparison']['plans'])==3 and r['comparison']['plans'][2]['metrics']['deadline_misses']==0
try:
    call('/api/tasks','POST',{'name':'invalid','duration_slots':3,'deadline_slot':2,'power_w':100});raise AssertionError('invalid task accepted')
except urllib.error.HTTPError as e: assert e.code==400
assert call('/api/experiments')[1]['run_count']==810
assert b'GreenCompute' in call('/')[1]
print('PASS: 11 API and UI-serving smoke checks')
try:
    f=call('/api/forecast')[1];assert f['kind']=='forecast' and len(f['intensities'])==48
    print('PASS: live forecast, 48 slots')
except urllib.error.HTTPError as e:
    assert e.code==502 and 'historical day' in e.read().decode()
    print('PASS: forecast unavailable, explicit historical fallback instruction')
