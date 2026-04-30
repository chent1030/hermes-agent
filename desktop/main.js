const { app, BrowserWindow, ipcMain } = require("electron");
const crypto = require("crypto");
const fs = require("fs");
const http = require("http");
const net = require("net");
const path = require("path");
const { spawn } = require("child_process");

let mainWindow = null;
let backendProcess = null;
let backendPort = 0;
let backendToken = "";

function randomToken() {
  return crypto.randomBytes(24).toString("base64url");
}

function getRepoRoot() {
  return path.resolve(__dirname, "..");
}

function getRendererDistPath() {
  return path.resolve(getRepoRoot(), "hermes_cli", "web_dist");
}

function findFreePort(start = 37700, end = 37710) {
  return new Promise((resolve, reject) => {
    const tryPort = (port) => {
      if (port > end) {
        reject(new Error(`No free desktop API port in range ${start}-${end}`));
        return;
      }
      const server = net.createServer();
      server.once("error", () => tryPort(port + 1));
      server.once("listening", () => {
        server.close(() => resolve(port));
      });
      server.listen(port, "127.0.0.1");
    };
    tryPort(start);
  });
}

function resolvePythonCommand() {
  if (process.env.PYTHON) {
    return process.env.PYTHON;
  }

  const repoRoot = getRepoRoot();
  const candidates =
    process.platform === "win32"
      ? [
          path.join(repoRoot, ".venv", "Scripts", "python.exe"),
          path.join(repoRoot, "venv", "Scripts", "python.exe"),
        ]
      : [
          path.join(repoRoot, ".venv", "bin", "python"),
          path.join(repoRoot, "venv", "bin", "python"),
        ];

  const existing = candidates.find((candidate) => fs.existsSync(candidate));
  return existing || (process.platform === "win32" ? "python" : "python3");
}

async function startBackend() {
  backendToken = randomToken();
  backendPort = await findFreePort();

  const python = resolvePythonCommand();
  backendProcess = spawn(
    python,
    [
      "-m",
      "local_api",
      "--token",
      backendToken,
      "--port",
      String(backendPort),
      "--renderer-dist",
      getRendererDistPath(),
    ],
    {
      cwd: getRepoRoot(),
      stdio: "inherit",
      env: { ...process.env },
    },
  );

  backendProcess.once("exit", (code, signal) => {
    backendProcess = null;
    if (!app.isQuitting) {
      console.error(`desktop backend exited early (code=${code}, signal=${signal})`);
    }
  });

  await waitForBackendReady();
}

function waitForBackendReady(timeoutMs = 15000) {
  const deadline = Date.now() + timeoutMs;

  return new Promise((resolve, reject) => {
    const attempt = () => {
      if (!backendProcess) {
        reject(new Error("Desktop backend exited before it became ready"));
        return;
      }

      const req = http.request(
        {
          host: "127.0.0.1",
          port: backendPort,
          path: "/status",
          method: "GET",
          headers: { Authorization: `Bearer ${backendToken}` },
          timeout: 1000,
        },
        (res) => {
          res.resume();
          if (res.statusCode === 200) {
            resolve();
            return;
          }
          retry(new Error(`status returned ${res.statusCode}`));
        },
      );

      req.on("timeout", () => {
        req.destroy(new Error("status request timed out"));
      });
      req.on("error", retry);
      req.end();
    };

    const retry = (error) => {
      if (Date.now() >= deadline) {
        reject(new Error(`Desktop backend did not become ready: ${error.message}`));
        return;
      }
      setTimeout(attempt, 150);
    };

    attempt();
  });
}

function stopBackend() {
  if (backendProcess && !backendProcess.killed) {
    backendProcess.kill("SIGTERM");
  }
}

function getRendererEntry() {
  if (process.env.HERMES_DESKTOP_RENDERER_URL) {
    return { type: "url", value: process.env.HERMES_DESKTOP_RENDERER_URL };
  }
  return { type: "url", value: `http://127.0.0.1:${backendPort}/` };
}

function createWindow() {
  mainWindow = new BrowserWindow({
    width: 1440,
    height: 920,
    minWidth: 1100,
    minHeight: 720,
    webPreferences: {
      preload: path.join(__dirname, "preload.js"),
      contextIsolation: true,
      nodeIntegration: false,
    },
  });

  const entry = getRendererEntry();
  mainWindow.loadURL(entry.value);
}

ipcMain.handle("desktop:get-backend-info", async () => ({
  port: backendPort,
  token: backendToken,
  baseUrl: `http://127.0.0.1:${backendPort}`,
}));

app.on("before-quit", () => {
  app.isQuitting = true;
  stopBackend();
});

app.whenReady().then(async () => {
  await startBackend();
  createWindow();
});

app.on("window-all-closed", () => {
  if (process.platform !== "darwin") {
    app.quit();
  }
});

app.on("activate", () => {
  if (BrowserWindow.getAllWindows().length === 0) {
    createWindow();
  }
});
