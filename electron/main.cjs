const {app,BrowserWindow,dialog,ipcMain,protocol,net,shell,webUtils}=require('electron');
const {spawn}=require('node:child_process');
const path=require('node:path');
const fs=require('node:fs');
const {pathToFileURL}=require('node:url');
protocol.registerSchemesAsPrivileged([{scheme:'studio-media',privileges:{standard:true,secure:true,supportFetchAPI:true,stream:true}}]);
const root=path.resolve(__dirname,'..');
const allowed=new Set();
let project,mainWindow,dispatching=false,closing=false;
const active=new Map();
const commands=new Set(['state','get','import','save','settings','enqueue','cancel','retry','review','manifest','brand','preset','preview','previewclip','recover','cleanup','dispatch']);
function workerCmd(){
 if(app.isPackaged){const exe=process.platform==='win32'?'ayman-engine.exe':'ayman-engine';const native=path.join(process.resourcesPath,'engine','ayman-engine',exe);if(fs.existsSync(native))return [native,[]];if(process.platform==='win32'){return [path.join(process.resourcesPath,'engine','portable-python','python.exe'),[path.join(process.resourcesPath,'engine','portable-worker','worker.py')]];}return [native,[]];}
 const venv=process.platform==='win32'?path.join(root,'.venv','Scripts','python.exe'):path.join(root,'.venv','bin','python');
 return [fs.existsSync(venv)?venv:(process.platform==='win32'?'python':'python3'),[path.join(root,'engine','worker.py')]];
}
function environment(){
 const res=app.isPackaged?process.resourcesPath:root;
 const env={...process.env,AYMAN_POSE_MODEL:path.join(res,'models','pose_landmarker_lite.task'),PYTHONUTF8:'1',MPLCONFIGDIR:path.join(app.getPath('userData'),'mpl-cache')};
 for(const name of ['ffmpeg','ffprobe']) {
  const local=path.join(res,'vendor',name+(process.platform==='win32'?'.exe':''));
  if(fs.existsSync(local))env['AYMAN_'+name.toUpperCase()]=local;
 }
 return env;
}
function registerMedia(value){
 if (!value) return;
 if(typeof value==='string') {
  if(path.isAbsolute(value)&&/\.(mp4|webm|mov|webp|jpe?g|png|svg)$/i.test(value)&&fs.existsSync(value))allowed.add(path.resolve(value));
 } else if(Array.isArray(value)) value.forEach(registerMedia);
 else if(typeof value==='object'){
  if(value.folder&&value.metadata){
   const m=value.metadata;
   for(const p of [m.video_path,m.thumbnail_path,...Object.values(m.image_paths||{})]) if(p){const v=path.resolve(value.folder,p);if(v.startsWith(path.resolve(value.folder)+path.sep))allowed.add(v);}
  }
  Object.values(value).forEach(registerMedia);
 }
}
function invoke(cmd,payload={},target=project){
 return new Promise((resolve,reject)=>{
  const [bin,prefix]=workerCmd();const child=spawn(bin,[...prefix,'--project',target,cmd,JSON.stringify(payload)],{env:environment(),windowsHide:true,stdio:['ignore','pipe','pipe']});
  let out='',err='';child.stdout.setEncoding('utf8');child.stderr.setEncoding('utf8');
  child.stdout.on('data',x=>{out+=x;if(out.length>80*1024*1024){child.kill();reject(new Error('Worker response too large'));}});
  child.stderr.on('data',x=>{err=(err+x).slice(-20000)});
  child.on('error',reject);child.on('close',code=>{
   try {const lines=out.trim().split(/\r?\n/);const response=JSON.parse(lines[lines.length-1]);if(!response.ok)throw Error(response.error);registerMedia(response.data);resolve(response.data);}
   catch(e){reject(new Error(e.message+(out?'':': '+err.slice(-2000))))}
  });
 });
}
function recentFile(){return path.join(app.getPath('userData'),'projects.json')}
function recent(){try{return JSON.parse(fs.readFileSync(recentFile(),'utf8'))}catch{return []}}
function registerProject(p){const next=[p,...recent().filter(x=>x!==p)].slice(0,20);fs.mkdirSync(path.dirname(recentFile()),{recursive:true});fs.writeFileSync(recentFile(),JSON.stringify(next));}
async function setProject(p){
 if(active.size)throw Error('Pause and finish active jobs before switching projects.');
 project=path.resolve(p);fs.mkdirSync(project,{recursive:true});allowed.clear();await invoke('recover');registerProject(project);return invoke('state');
}
async function tick(){
 if(closing||dispatching||!project)return;dispatching=true;
 try{
  const ids=await invoke('dispatch');
  for(const id of ids){if(active.has(id))continue;const p=project;const t=invoke('runjob',{id},p);active.set(id,t);t.catch(e=>console.error(e.message)).finally(()=>active.delete(id));}
 }catch(e){console.error('Queue:',e.message)}
 finally{dispatching=false;}
}
app.whenReady().then(async()=>{
 if(process.env.AYMAN_SMOKE!=='1'&&!app.requestSingleInstanceLock()){app.quit();return;}
 app.on('second-instance',()=>{if(mainWindow){mainWindow.restore();mainWindow.focus();}});
 protocol.handle('studio-media',async request=>{
  try{
   const u=new URL(request.url);const p=path.resolve(decodeURIComponent(u.pathname.slice(1)));
   if(!allowed.has(p)||!fs.existsSync(p))return new Response('Not found',{status:404});
   return net.fetch(pathToFileURL(p).href,{headers:request.headers});
  }catch{return new Response('Not found',{status:404});}
 });
 project=process.env.AYMAN_PROJECT||recent()[0]||path.join(app.getPath('documents'),'Ayman Video Studio','Default Project');
 try{await setProject(project)}catch(e){console.error(e);project=path.join(app.getPath('userData'),'Default Project');await setProject(project)}
 mainWindow=new BrowserWindow({width:1550,height:940,minWidth:1000,minHeight:660,backgroundColor:'#101114',title:'Ayman Video Studio',webPreferences:{preload:path.join(__dirname,'preload.cjs'),contextIsolation:true,nodeIntegration:false,sandbox:true}});
 mainWindow.webContents.setWindowOpenHandler(()=>({action:'deny'}));
 mainWindow.webContents.on('will-navigate',e=>e.preventDefault());
 await mainWindow.loadFile(path.join(root,'dist','index.html'));
 setInterval(tick,1200);tick();
 if(process.env.AYMAN_SMOKE==='1'){
  try{
   if(process.env.AYMAN_SMOKE_INPUT) await invoke('import',{paths:[process.env.AYMAN_SMOKE_INPUT]});
   setTimeout(async()=>{try{
    if(process.env.AYMAN_SMOKE_INPUT){
     await mainWindow.webContents.executeJavaScript('document.querySelector(".table-row")?.click()');
     await new Promise(r=>setTimeout(r,3500));
    }
    const result=await mainWindow.webContents.executeJavaScript('({title:document.title, body:document.body.innerText, video:!!document.querySelector("video"), videoState:document.querySelector("video")?.readyState, duration:document.querySelector("video")?.duration})');
    if(!result.body.includes('Ayman Video Studio')||process.env.AYMAN_SMOKE_INPUT&&(!result.video||result.videoState<2||!Number.isFinite(result.duration)))throw Error('Desktop media did not load: '+JSON.stringify(result));
    console.log('SMOKE',JSON.stringify(result));
    if(process.env.AYMAN_SMOKE_SCREENSHOT){const im=await mainWindow.capturePage();fs.writeFileSync(process.env.AYMAN_SMOKE_SCREENSHOT,im.toPNG());}
    if(process.env.AYMAN_SMOKE_RESULT)fs.writeFileSync(process.env.AYMAN_SMOKE_RESULT,JSON.stringify(result));
    app.exit(0)
   }catch(e){console.error(e);app.exit(1)}},4000);
  }catch(e){console.error(e);app.exit(1)}
 }
});
ipcMain.handle('studio:run',async (event,command,data)=>{if(event.sender!==mainWindow?.webContents||!commands.has(command))throw Error('Invalid command');return invoke(command,data||{});});
ipcMain.handle('studio:choose',async(_event,kind)=>{
 const opts=kind==='video'?{properties:['openFile','multiSelections'],filters:[{name:'Video',extensions:['mp4','mov','avi','mkv','webm','m4v','mts','m2ts','wmv']}]}:kind==='logo'?{properties:['openFile'],filters:[{name:'Logo',extensions:['png','jpg','jpeg','webp','svg']}]}:kind==='font'?{properties:['openFile'],filters:[{name:'Font',extensions:['ttf','otf']}]}:{properties:['openDirectory','createDirectory']};
 const r=await dialog.showOpenDialog(mainWindow,opts);if(!r.canceled){r.filePaths.forEach(registerMedia);return r.filePaths;}return [];
});
ipcMain.handle('studio:projects',()=>({current:project,recent:recent()}));
ipcMain.handle('studio:open-project',async(_e,value)=>{let p=value;if(!p){const r=await dialog.showOpenDialog(mainWindow,{properties:['openDirectory','createDirectory']});if(r.canceled)return null;p=r.filePaths[0]}if(!recent().includes(p)&&value)throw Error('Select project folder first');return setProject(p)});
ipcMain.handle('studio:open-output',async(_e,assetId)=>{const a=await invoke('get',{id:assetId});if(a.output?.folder)await shell.openPath(a.output.folder)});
app.on('before-quit',()=>{closing=true});
app.on('window-all-closed',()=>app.quit());
