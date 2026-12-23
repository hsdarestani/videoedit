const {contextBridge,ipcRenderer,webUtils}=require('electron');
contextBridge.exposeInMainWorld('studio',{
 run:(command,payload={})=>ipcRenderer.invoke('studio:run',command,payload),
 choose:kind=>ipcRenderer.invoke('studio:choose',kind),
 projects:()=>ipcRenderer.invoke('studio:projects'),
 openProject:path=>ipcRenderer.invoke('studio:open-project',path),
 openOutput:id=>ipcRenderer.invoke('studio:open-output',id),
 paths:files=>Array.from(files).map(file=>webUtils.getPathForFile(file)),
});
