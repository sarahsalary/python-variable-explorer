const Module=require('module'), orig=Module._load, assert=require('assert');
let sideMessage,sideData;let actions={},tree,receive,view,log='',errors=[];
const vs={
 window:{activeTextEditor:{document:{languageId:'python',uri:{scheme:'file',fsPath:process.cwd()+'/demo.py'},getText:()=> 'import numpy as np\nA=np.arange(6).reshape(2,3)'}},
 registerWebviewViewProvider:(k,v)=>tree=v,showWarningMessage:async()=>"Stop",createOutputChannel:()=>({show(){},append(t){log+=t},appendLine(t){log+=t+'\n'}}),withProgress:(o,f)=>f(),showErrorMessage:e=>errors.push(e),
 createWebviewPanel:()=>({onDidDispose(){},webview:{onDidReceiveMessage:f=>receive=f,postMessage:x=>view=x},dispose(){}}),
 showInputBox:async()=> 'A.sum()'},
 workspace:{isTrusted:true,getConfiguration:()=>({get:()=>''})},extensions:{getExtension(){}},
 commands:{registerCommand:(k,v)=>actions[k]=v,executeCommand:async()=>{}},EventEmitter:class{event(f){this.f=f}fire(){this.f()}},ProgressLocation:{Window:1},ViewColumn:{Beside:2}
};
Module._load=function(x,...args){if(x==='vscode')return vs;return orig.call(this,x,...args)};
require('../extension.js').activate({subscriptions:[],asAbsolutePath:k=>require('path').join(__dirname,'..',k)});
(async()=>{
 tree.resolveWebviewView({onDidDispose(){},webview:{onDidReceiveMessage:f=>sideMessage=f,postMessage:m=>sideData=m}});
 await actions['pyws.run']();assert.equal(sideData.items[0].name,'A');
 await sideMessage({op:'stats',name:'A'});assert.equal(sideData.stats.max,'5');
 actions['pyws.show']('A');await receive({op:'ready'});assert.equal(view.data[1][2],'5');
 receive({op:'set',row:0,col:0,l:0,version:view.version,name:'A',value:'77',old:'0'});
 await actions['pyws.refresh']();assert.equal(view.data[0][0],'77');
 receive({op:'undo',version:view.version,name:'A'});await actions['pyws.console']();
 assert.equal(view.data[0][0],'0');assert(log.includes('15'));assert(!errors.length);
 console.log('smoke passed',log);
})().finally(()=>actions['pyws.reset']())
