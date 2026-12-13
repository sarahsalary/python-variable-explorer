const vs = require('vscode'), path = require('path'), cp = require('child_process');
const readline = require('readline'), fs = require('fs'), crypto = require('crypto');
function activate(ctx) {
  const win=vs.window, commands=vs.commands, store=ctx.subscriptions;
  const out=win.createOutputChannel('PyWorkspace'), changes=new vs.EventEmitter();
  let items=[], session, panel, current, tail=Promise.resolve(), generation=0;
  let side;
  const sync=()=>side?.webview.postMessage({items,running:!!session});
  function html(file){return fs.readFileSync(ctx.asAbsolutePath(file),'utf8').replaceAll('NONCE_TOKEN',crypto.randomBytes(18).toString('hex'))}
  store.push(out,changes,changes.event(sync),win.registerWebviewViewProvider('pyws.variables',{
    resolveWebviewView(view){
      side=view;
      view.onDidDispose(()=>{if(side===view)side=undefined});
      view.webview.options={enableScripts:true,localResourceRoots:[]};
      view.webview.onDidReceiveMessage(m=>action(m).catch(e=>win.showErrorMessage(String(e.message||e))));
      view.webview.html=html('sidebar.html');
    }
  }));
  async function action({op,name}){
    if(op==='ready')return sync();
    if(['run','console'].includes(op))return handlers[op]();
    if(op==='open')return show(name);
    const q={op,name};
    if(op==='save'||op==='load'){
      const filters={'NumPy workspace':['npz']};
      const uri=op==='save'?await win.showSaveDialog({filters,title:'Save arrays and scalars as NPZ'}):(await win.showOpenDialog({filters,canSelectMany:false,title:'Load a trusted NPZ file'}))?.[0];
      if(!uri)return;
      q.path=uri.fsPath;
    }else{
      if(!items.some(x=>x.name===name))return;
      if(op==='delete'){
        if(await win.showWarningMessage('Delete '+name+' from Python?',{modal:true},'Delete')!=='Delete')return;
      }else if(['duplicate','rename','transpose'].includes(op)){
        q.target=await win.showInputBox({prompt:'New variable name',value:name+({rename:'',duplicate:'_copy',transpose:'_T'})[op]});
        if(!q.target)return;
      }else if(op!=='stats')return;
    }
    return queue(async()=>{
      const msg=await ask(q);
      if(msg?.note)win.showInformationMessage(msg.note);
      if(msg?.stats){
        side?.webview.postMessage({stats:msg.stats,name});
        if(!Object.keys(msg.stats).length)win.showInformationMessage('No finite numeric data.');
        return;
      }
      if(!msg?.error && op==='rename' && current?.name===name){
        current.name=q.target;panel.title=q.target+' • PyWorkspace';
      }
      await render();
    });
  }
  function clear(){
    generation++;
    const old=session; session=undefined;
    if(old){old.fail(new Error('Session stopped'));old.child.kill()}
    items=[];changes.fire();if(panel)panel.dispose();
  }
  store.push({dispose:clear});
  async function start(uri){
    if(session)return session;
    if(!vs.workspace.isTrusted)throw Error('Use a trusted workspace.');
    const epoch=generation;
    let exe=vs.workspace.getConfiguration('pyworkspace').get('pythonPath');
    const py=vs.extensions.getExtension('ms-python.python');
    if(!exe && py){
      try{
        const api=await py.activate();
        const env=api.environments;
        const id=env.getActiveEnvironmentPath(uri);
        exe=(await env.resolveEnvironment(id))?.executable?.uri?.fsPath;
      }catch{}
    }
    exe=exe||(process.platform==='win32'?'python':'python3');
    if(epoch!==generation)throw Error('Session stopped');
    const cwd=uri?.scheme==='file'?path.dirname(uri.fsPath):vs.workspace.workspaceFolders?.[0]?.uri.fsPath;
    const child=cp.spawn(exe,['-u','-X','utf8',ctx.asAbsolutePath('kernel.py')],{cwd,windowsHide:true});
    const pending=[];
    const s={child,fail(err){while(pending.length)pending.shift().reject(err)},send(q){
      return new Promise((resolve,reject)=>{
        pending.push({resolve,reject});child.stdin.write(JSON.stringify(q)+'\n');
      });
    }};
    session=s;
    out.appendLine('Python • '+exe+'  '+(cwd||''));
    function ended(err){
      if(session!==s)return;
      s.fail(err);clear();out.appendLine(err.message);out.show(true);
    }
    child.on('error',e=>ended(Error(e.message+' — PyWorkspace: Set Python Executable')));
    child.stdin.on('error',ended);
    child.on('exit',code=>ended(Error('Python exited ('+code+')')));
    child.stderr.setEncoding('utf8').on('data',t=>out.append(t));
    readline.createInterface({input:child.stdout}).on('line',line=>{
      let msg;try{msg=JSON.parse(line)}catch{return out.appendLine(line)}
      if(typeof msg?.output!=='string')return out.appendLine(line);
      pending.shift()?.resolve(msg);
    });
    return s;
  }
  async function ask(q,uri){
    const s=await start(uri), msg=await s.send(q);
    if(session!==s)return;
    if(msg.items){items=msg.items;changes.fire()}
    if(msg.output||msg.error){out.append(msg.output||'');if(msg.error)out.appendLine(msg.error);out.show(true)}
    if(msg.error)win.showErrorMessage(msg.error.trim().split('\n').pop());
    return msg;
  }
  function queue(job){
    const epoch=generation;
    tail=tail.then(()=>epoch===generation?job():undefined).catch(e=>{if(epoch===generation)win.showErrorMessage(String(e.message||e))});
    return tail;
  }
  async function render(){
    if(!panel||!current)return;
    if(!items.some(x=>x.name===current.name && x.kind!=='other')){panel.dispose();return}
    const p=panel, target=current;
    const msg=await ask({...target,op:'page'});
    if(panel===p && current===target){if(msg?.page)p.webview.postMessage(msg.page);else p.dispose()}
  }
  function show(name){
    if(!items.some(x=>x.name===name))return;
    current={name,r:0,c:0,l:0};
    if(panel){panel.title=name+' • PyWorkspace';panel.reveal(vs.ViewColumn.Beside,true);return queue(render)}
    const p=panel=win.createWebviewPanel('pyws.matrix',name+' • PyWorkspace',{viewColumn:vs.ViewColumn.Beside,preserveFocus:true},{enableScripts:true,retainContextWhenHidden:true,localResourceRoots:[]});
    p.onDidDispose(()=>{if(panel===p){panel=undefined;current=undefined}});
    p.webview.onDidReceiveMessage(m=>{
      if(p!==panel)return;
      if(m.op==='ready')return queue(render);
      if(m.name!==current.name)return;
      if(m.op==='page'){
        current={name:m.name,r:m.r,c:m.c,l:m.l};return queue(render);
      }
      if(['set','undo','paste'].includes(m.op))queue(async()=>{await ask(m);await render()});
    });
    p.webview.html=html('grid.html');
  }
  function run(part){
    const ed=win.activeTextEditor;
    if(ed?.document.languageId!=='python')return win.showInformationMessage('Select a Python editor first.');
    const doc=ed.document;
    let code=doc.getText();
    if(part){
      code=ed.selection.isEmpty?doc.lineAt(ed.selection.active.line).text:doc.getText(ed.selection);
      const n=Math.min(...code.split('\n').filter(x=>x.trim()).map(x=>x.match(/^\s*/)[0].length));
      code=code.split('\n').map(x=>x.slice(n)).join('\n');
    }
    return submit({op:'run',code,path:!part && doc.uri.scheme==='file'?doc.uri.fsPath:null},doc.uri);
  }
  function submit(q,uri){
    return queue(async()=>{
      out.appendLine('▶ '+(q.path||q.code.slice(0,100)));out.show(true);
      await commands.executeCommand('pyws.variables.focus',{preserveFocus:true});
      await win.withProgress({location:vs.ProgressLocation.Window,title:'PyWorkspace • Python'},()=>ask(q,uri));
      await render();
    });
  }
  const handlers={save:()=>action({op:'save'}),load:()=>action({op:'load'}),run:()=>run(false),selection:()=>run(true),show,reset:async()=>{if(session && await win.showWarningMessage('Stop Python and discard session variables?',{modal:true},'Stop')==='Stop')clear()},
    refresh:()=>queue(async()=>{await ask({op:'list'});await render()}),
    async console(){const code=await win.showInputBox({prompt:'Python • current session',placeHolder:'A.mean()'});if(code)return submit({op:'run',code},win.activeTextEditor?.document.uri)},
    async filter(){await commands.executeCommand('pyws.variables.focus');side?.webview.postMessage({focus:true})},
    async interpreter(){
      const cfg=vs.workspace.getConfiguration('pyworkspace');
      const exe=await win.showInputBox({prompt:'Absolute path to Python • blank for automatic detection',value:cfg.get('pythonPath')});
      if(exe===undefined)return;
      if(exe && !path.isAbsolute(exe))return win.showErrorMessage('Enter the full executable path.');
      await cfg.update('pythonPath',exe,vs.ConfigurationTarget.Global);
      win.showInformationMessage('Applies to the next session. Stop and Clear Session to end the current one.');
    }};
  for(const [k,h] of Object.entries(handlers))store.push(commands.registerCommand('pyws.'+k,h));
}
module.exports={activate};
