const { contextBridge, ipcRenderer } = require("electron");

contextBridge.exposeInMainWorld("__HERMES_DESKTOP__", {
  getBackendInfo: () => ipcRenderer.invoke("desktop:get-backend-info"),
});
