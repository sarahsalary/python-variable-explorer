import subprocess,json,sys,pathlib

proc=subprocess.Popen([sys.executable,'-u',str(pathlib.Path(__file__).resolve().parents[1]/'kernel.py')],stdout=subprocess.PIPE,stdin=subprocess.PIPE,text=True)
def ask(op,**kw):
 proc.stdin.write(json.dumps(dict(op=op,**kw))+'\n');proc.stdin.flush()
 return json.loads(proc.stdout.readline())
def page(name,**kw):return ask('page',name=name,**kw)['page']
def edit(n,s,**kw):
 p=page(n,**kw)
 return ask('set',version=p['version'],name=n,row=p['r'],col=p['c'],l=p['l'],value=s,old=p['data'][0][0])
assert 'error' not in ask('run',code='import numpy as np, pandas as pd; A=np.arange(5000).reshape(200,25); B=A.T; cube=np.zeros((4,3,2)); df=pd.DataFrame({"first":[1,2],"second":["A","B"]}); x=3; empty=np.zeros((0,3)); b=True; z=np.array(5)')
assert not page('empty')['data']
assert 'error' in edit('A','2.3')
assert 'error' not in edit('A','99',r=110,c=20)
assert page('B',r=20,c=110)['data'][0][0]=='99'
ask('undo',version=page('A')['version'])
assert page('A',r=110,c=20)['data'][0][0]=='2770'
for key,value in [('cube','3.5'),('df','23'),('x','32'),('b','False'),('z','7')]:
 assert 'error' not in edit(key,value)
 assert page(key)['data'][0][0]==value
assert 'error' in edit('df','new',c=1)
assert 'error' in ask('run',code='1/0')
assert ask('run',code='x+1')['output']=='33\n'
import tempfile,os
with tempfile.TemporaryDirectory(dir='.') as tmp:
 path=os.path.abspath(tmp+'/data.npz')
 assert 'error' not in ask('save',path=path)
 assert 'A_1' in ask('load',path=path)['note']
 assert page('x_1')['kind']=='scalar'
assert ask('stats',name='A')['stats']['mean']=='2499.5'
for op,target in [('duplicate','Q'),('transpose','T'),('rename','M')]:
 assert 'error' not in ask(op,name='A',target=target)
assert page('T')['nr']==25
assert 'error' in ask('rename',name='M',target='Q')
assert 'error' not in ask('delete',name='T')
def paste(cells):return ask('paste',name='M',row=0,col=0,l=0,version=page('M')['version'],cells=cells)
assert 'error' in paste([['7','8'],['9','abc']])
assert page('M')['data'][0][0]=='0'
assert 'error' not in paste([['7','8'],['9','11']])
assert page('M')['data'][1][1]=='11'
assert page('Q')['data'][0][0]=='0'
ask('undo',version=page('M')['version'])
assert page('M')['data'][1][1]=='26'
proc.terminate()
print('Passed')
