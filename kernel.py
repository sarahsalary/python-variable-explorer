"""One private interpreter per VS Code window. JSON lines over inherited pipes."""
import ast, contextlib, io, json, math, os, sys, traceback, types, warnings
wire, incoming = sys.stdout, sys.stdin
sys.stdin = open(os.devnull)
sys.stdout = sys.stderr
scope = {'__name__': '__main__', '__builtins__': __builtins__}
history = []
version = 0

def kind(v):
    np, pd = sys.modules.get('numpy'), sys.modules.get('pandas')
    if np and isinstance(v, np.ndarray):
        return 'array'
    if pd and isinstance(v, pd.DataFrame):
        return 'frame'
    if type(v) in (str,int,float,bool,complex):
        return 'scalar'
    return 'other'

def info(k,v):
    t = kind(v)
    shape, dtype, sample, size = '', type(v).__name__, '', 0
    if t == 'array':
        shape, dtype, size = str(v.shape), str(v.dtype), int(v.nbytes)
        sample = ', '.join(str(x)[:35] for x in v.flat[:4]) + (' …' if v.size>4 else '')
    elif t == 'frame':
        shape = str(v.shape)
        size = int(v.memory_usage().sum())
        sample = ', '.join(str(x)[:24] for x in v.columns[:4])
    elif t == 'scalar':
        size = sys.getsizeof(v)
        sample = str(v)[:90]
    elif type(v) in (dict,list,tuple,set,bytes):
        shape = str(len(v))
    entry=dict(name=k,kind=t,shape=shape,dtype=dtype,preview=sample,size=size)
    if t=='array' and v.size<=50000 or t=='scalar' and type(v) in (float,int,bool,complex) and 'numpy' in sys.modules:
        with contextlib.suppress(Exception):entry.update(stats(v))
    return entry

def listing():
    out=[]
    for k,v in list(scope.items()):
        if not isinstance(k,str) or not k.isidentifier() or k.startswith('__') or callable(v) or isinstance(v, types.ModuleType):
            continue
        try: out.append(info(k,v))
        except Exception: pass
    return sorted(out,key=lambda a:a['name'].lower())

def execute(source,path):
    history.clear()
    if path:
        scope['__file__']=path
        folder=os.path.dirname(path)
        if folder and folder not in sys.path: sys.path.insert(0,folder)
    filename=path or '<Workspace>'
    tree=ast.parse(source,filename)
    expr=tree.body.pop() if not path and tree.body and isinstance(tree.body[-1],ast.Expr) else None
    exec(compile(tree,filename,'exec'),scope)
    if expr:
        value=eval(compile(ast.Expression(expr.value),filename,'eval'),scope)
        if value is not None: print(repr(value))

def dimensions(a,t):
    if t=='scalar': return 1,1,1
    if t=='frame': return *a.shape,1
    if t!='array': raise ValueError('Select a NumPy array, DataFrame or scalar.')
    return (a.shape[-2] if a.ndim>=2 else a.size, a.shape[-1] if a.ndim>=2 else 1, math.prod(a.shape[:-2]))

def index(a,t,r,c,l):
    if t=='frame': return (r,c)
    if t=='scalar' or a.ndim==0: return ()
    if a.ndim==1: return (r,)
    if a.ndim==2: return (r,c)
    import numpy as np
    return tuple(map(int,np.unravel_index(l,a.shape[:-2])))+(r,c)

def read(a,t,i):
    if t=='scalar': return a
    return a.iat[i] if t=='frame' else a[i]

def dtype_at(a,t,c):
    if t=='scalar': return {int:'i',float:'f',complex:'c',str:'U',bool:'b'}[type(a)]
    if t=='frame':
        d=a.dtypes.iloc[c]
        return d.kind if getattr(d,'kind','') in ('b','i','u','f','c') else '-'
    return a.dtype.kind if a.flags.writeable and a.dtype.kind in 'biufcU' else '-'

def convert(a,t,c,s):
    k=dtype_at(a,t,c)
    if k=='-': raise ValueError('This column is read-only')
    if k=='b':
        v={'true':True,'false':False,'1':True,'0':False}.get(s.strip().lower())
        if v is None: raise ValueError('Use True, False, 1 or 0')
    elif k=='U': v=s
    elif k in 'iu': v=int(s)
    else: v=s.strip()
    if t=='scalar': return type(a)(v)
    import numpy as np
    d=a.dtypes.iloc[c] if t=='frame' else a.dtype
    d=np.dtype(getattr(d,'numpy_dtype',d))
    if k in 'iu' and not np.iinfo(d).min<=v<=np.iinfo(d).max: raise ValueError('Outside integer range')
    if k=='U' and len(v)>d.itemsize//4: raise ValueError('String too long')
    with warnings.catch_warnings():
        warnings.simplefilter('error')
        result=d.type(v)
    if k in 'fc' and not np.isfinite(result) and 'inf' not in s.lower() and 'nan' not in s.lower():
        raise ValueError('Outside floating point range')
    return result

def put(name,a,t,i,v):
    if t=='scalar': scope[name]=v
    elif t=='frame': a.iat[i]=v
    else: a[i]=v

def page(q):
    name=q['name']
    a=scope[name]
    t=kind(a)
    nr,nc,nl=dimensions(a,t)
    r,c,l=[min(max(0,int(q.get(key,0))),max(n-1,0)) for key,n in zip(('r','c','l'),(nr,nc,nl))]
    cols=range(c,min(c+16,nc))
    rows=range(r,min(r+100,nr)) if nl else []
    data=[[str(read(a,t,index(a,t,x,y,l)))[:512] for y in cols] for x in rows]
    labels=[str(a.index[x])[:100] if t=='frame' else str(x) for x in rows]
    headers=[str(a.columns[y])[:100] if t=='frame' else str(y) for y in cols]
    return dict(**info(name,a),r=r,c=c,l=l,nr=nr,nc=nc,nl=nl,headers=headers,labels=labels,
                editable=[dtype_at(a,t,y)!='-' for y in cols],data=data,version=version,undo=bool(history))

import copy, keyword, tempfile, zipfile

def stats(v):
    import numpy as np
    if kind(v)=='frame':
        v=v.select_dtypes(include='number').to_numpy()
    a=np.asarray(v)
    if a.dtype.kind not in 'biufc' or not a.size: return {}
    if a.dtype.kind=='c': a=np.abs(a)
    a=a[np.isfinite(a)]
    if not a.size:return {}
    return {k:str(fn(a)) for k,fn in [('min',np.min),('max',np.max),('mean',np.mean),('std',np.std)]}

def save_session(path):
    import numpy as np
    saved,skipped,scalars={},[],[]
    for item in listing():
        name=item['name']
        if item['kind'] in ('array','scalar'):
            a=np.asarray(scope[name])
            if a.dtype.kind in 'biufcU':
                saved[name]=a
                if item['kind']=='scalar': scalars.append(name)
                continue
        skipped.append(name)
    if not saved: raise ValueError('No supported arrays or scalars to save')
    with tempfile.NamedTemporaryFile(dir=os.path.dirname(path),delete=False) as f:
        tmp=f.name
    try:
        with zipfile.ZipFile(tmp,'w',compression=zipfile.ZIP_DEFLATED) as z:
            for k,v in [*saved.items(),('__pyws_scalars__',np.asarray(scalars,dtype='U'))]:
                with z.open(k+'.npy','w',force_zip64=True) as part:
                    np.save(part,v,allow_pickle=False)
        os.replace(tmp,path)
    finally:
        if os.path.exists(tmp): os.unlink(tmp)
    return 'Saved '+str(len(saved))+' variables.'+(' Skipped '+', '.join(skipped) if skipped else '')

def load_session(path):
    import numpy as np
    data={}
    with zipfile.ZipFile(path) as z:
        if sum(f.file_size for f in z.infolist())>1024**3: raise ValueError('Limit is 1 GiB uncompressed')
    with np.load(path,allow_pickle=False) as z:
        scalars=set(z['__pyws_scalars__'].tolist()) if '__pyws_scalars__' in z.files else set()
        for name in z.files:
            if name=='__pyws_scalars__':continue
            if not name.isidentifier() or keyword.iskeyword(name) or name.startswith('__'):
                raise ValueError('Invalid variable name: '+name)
            a=z[name]
            if a.dtype.kind not in 'biufcU': raise ValueError('Unsupported dtype: '+str(a.dtype))
            target=name
            n=1
            while target in scope or target in data:
                target=f'{name}_{n}'
                n+=1
            data[target]=a.item() if name in scalars and a.ndim==0 else a
    scope.update(data)
    return 'Loaded '+', '.join(data)

def manage(q):
    op=q['op']
    if op=='save':return save_session(q['path'])
    if op=='load':return load_session(q['path'])
    name=q['name']
    if name.startswith('__') or name not in scope: raise ValueError('Refresh and select a variable')
    if op=='delete':
        del scope[name]
        return
    target=q['target']
    if not target.isidentifier() or target.startswith('__') or keyword.iskeyword(target) or target in scope:
        raise ValueError('Choose an unused Python variable name')
    if op=='rename':scope[target]=scope.pop(name)
    if op=='duplicate':scope[target]=copy.deepcopy(scope[name])
    if op=='transpose':scope[target]=scope[name].T.copy()

def paste(q):
    name=q['name']
    a=scope[name]
    t=kind(a)
    cells=q['cells']
    if not cells or not cells[0] or len(cells)*len(cells[0])>10000 or any(len(row)!=len(cells[0]) for row in cells):
        raise ValueError('Paste a rectangle of up to 10,000 cells')
    nr,nc,nl=dimensions(a,t)
    r,c,l=q['row'],q['col'],q['l']
    if not (0<=r<=nr-len(cells) and 0<=c<=nc-len(cells[0]) and 0<=l<nl):
        raise ValueError('Paste exceeds array bounds')
    edits=[]
    for y,row in enumerate(cells):
        for x,s in enumerate(row):
            i=index(a,t,r+y,c+x,l)
            edits.append((i,read(a,t,i),convert(a,t,c+x,s)))
    applied=[]
    try:
        for i,old,value in edits:
            put(name,a,t,i,value)
            applied.append((name,t,i,old))
    except Exception:
        for change in reversed(applied):put(change[0],scope[change[0]],*change[1:])
        raise
    history.append(applied)
    del history[:-50]

def handle(q):
    global version
    op=q['op']
    if op=='page': return dict(page=page(q))
    if op=='stats':
        return dict(stats=stats(scope[q['name']]),name=q['name'])
    if op in ('save','load','rename','delete','duplicate','transpose'):
        note=manage(q)
        if op!='save':
            history.clear()
            version+=1
        return dict(items=listing(),note=note)
    if op=='run':
        version+=1
        execute(q['code'],q.get('path'))
    if op in ('set','undo','paste'):
        if version!=q['version']: raise ValueError('The data has changed. Refresh and retry.')
        if op=='paste':paste(q)
        elif op=='set':
            name=q['name']
            a=scope[name]
            t=kind(a)
            r,c,l=q['row'],q['col'],q['l']
            if not all(0<=x<n for x,n in zip((r,c,l),dimensions(a,t))): raise IndexError('Invalid cell')
            i=index(a,t,r,c,l)
            old=read(a,t,i)
            if len(str(old))>=512 or str(old)!=q['old']: raise ValueError('Stale or truncated cell')
            new=convert(a,t,c,q['value'])
            put(name,a,t,i,new)
            history.append([(name,t,i,old)])
            del history[:-50]
        else:
            for change in reversed(history[-1]):put(change[0],scope[change[0]],*change[1:])
            history.pop()
        version+=1
    return dict(items=listing())

if __name__=='__main__':
    for line in incoming:
        output=io.StringIO()
        with contextlib.redirect_stdout(output):
            try:
                reply=handle(json.loads(line))
            except BaseException as e:
                reply=dict(error=traceback.format_exc(limit=-5),items=listing())
        reply['output']=output.getvalue()[-100000:]
        wire.write(json.dumps(reply,ensure_ascii=True,allow_nan=False)+'\n')
        wire.flush()
