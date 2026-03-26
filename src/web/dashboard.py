import time
import threading
import logging
from collections import deque
from flask import Flask, Response, jsonify
import requests

_log = logging.getLogger(__name__)

class DashboardServer:
    def __init__(self):
        self._logs = deque(maxlen=40)
        self._lock = threading.Lock()
        self.app = Flask(__name__)
        
        @self.app.route('/')
        def index():
            return self._get_html()
            
        @self.app.route('/logs')
        def get_logs():
            with self._lock:
                return jsonify({"logs": list(self._logs)})
                
        @self.app.route('/video_feed')
        def video_feed():
            # Proxy the vision feed from port 5006
            try:
                def generate():
                    r = requests.get('http://localhost:5006/video_feed', stream=True, timeout=5)
                    for chunk in r.iter_content(chunk_size=1024):
                        yield chunk
                return Response(generate(), mimetype='multipart/x-mixed-replace; boundary=frame')
            except Exception as e:
                return f"Vision stream unavailable: {e}", 503

    def add_log(self, tag, message):
        entry = {
            "time": time.strftime("%H:%M:%S"),
            "tag": tag,
            "msg": str(message)
        }
        with self._lock:
            self._logs.append(entry)
        _log.info(f"[WebLog] [{tag}] {message}")

    def _get_html(self):
        return """
        <!DOCTYPE html>
        <html lang="ko">
        <head>
            <meta charset="UTF-8">
            <meta name="viewport" content="width=device-width, initial-scale=1.0">
            <title>Talos AIBot Live - Live Dashboard</title>
            <style>
                body { background: #0f172a; color: #f1f5f9; font-family: 'Inter', system-ui, sans-serif; margin: 0; padding: 15px; display: flex; flex-direction: column; min-height: 100vh; }
                .grid { display: grid; grid-template-columns: 1fr 420px; gap: 20px; max-width: 1400px; margin: 0 auto; width: 100%; }
                .panel { background: #1e293b; border-radius: 12px; overflow: hidden; box-shadow: 0 4px 6px -1px rgba(0,0,0,0.1); }
                .video-panel img { width: 100%; display: block; background: #000; min-height: 360px; }
                .log-panel { height: 650px; display: flex; flex-direction: column; }
                .p-header { background: #334155; padding: 12px 16px; font-weight: 700; border-bottom: 1px solid #475569; display: flex; justify-content: space-between; align-items: center; }
                .log-area { flex: 1; overflow-y: auto; padding: 12px; font-family: 'Fira Code', 'Consolas', monospace; font-size: 13px; display: flex; flex-direction: column-reverse; }
                .log-entry { margin-bottom: 10px; padding-bottom: 8px; border-bottom: 1px solid #334155; animation: fadeIn 0.3s ease-out; }
                @keyframes fadeIn { from { opacity: 0; transform: translateY(5px); } to { opacity: 1; transform: translateY(0); } }
                .t-time { color: #64748b; margin-right: 8px; }
                .t-tag { padding: 2px 6px; border-radius: 4px; font-size: 11px; font-weight: 800; margin-right: 8px; color: #fff; }
                .tag-mic { background: #10b981; } .tag-llm { background: #8b5cf6; } .tag-skill { background: #f59e0b; } .tag-sys { background: #64748b; }
                @media (max-width: 1000px) { .grid { grid-template-columns: 1fr; } .log-panel { height: 400px; } }
            </style>
        </head>
        <body>
            <div style="max-width:1400px; margin: 0 auto 15px; width: 100%; display: flex; justify-content: space-between;">
                <h1 style="margin:0; font-size:22px; color:#38bdf8;">Talos AIBot Live</h1>
                <div id="clock" style="color: #94a3b8;">--:--:--</div>
            </div>
            <div class="grid">
                <div class="panel video-panel">
                    <div class="p-header">🎥 Vision Stream</div>
                    <img src="/video_feed" alt="Vision Feed">
                </div>
                <div class="panel log-panel">
                    <div class="p-header">💬 Interaction Logs <span id="log-count" style="font-size:11px; font-weight:normal; opacity:0.7">0 message</span></div>
                    <div id="log-area" class="log-area"></div>
                </div>
            </div>
            <script>
                let lastLogsJson = "";
                function update() {
                    fetch('/logs').then(r => r.json()).then(data => {
                        const currentJson = JSON.stringify(data.logs);
                        if (currentJson === lastLogsJson) return; // 변경 없으면 업데이트 스킵
                        lastLogsJson = currentJson;

                        const area = document.getElementById('log-area');
                        area.innerHTML = '';
                        document.getElementById('log-count').innerText = data.logs.length + ' messages';
                        [...data.logs].reverse().forEach(l => {
                            const div = document.createElement('div');
                            div.className = 'log-entry';
                            div.innerHTML = `<span class="t-time">${l.time}</span><span class="t-tag tag-${l.tag.toLowerCase()}">${l.tag}</span><span class="t-msg">${l.msg}</span>`;
                            area.appendChild(div);
                        });
                    });
                }
                setInterval(update, 1000);
                setInterval(() => { document.getElementById('clock').innerText = new Date().toLocaleTimeString(); }, 1000);
                update();
            </script>
        </body>
        </html>
        """

    def run(self, host='0.0.0.0', port=5005):
        _log.info(f"  [Dashboard] Starting web server on http://{host}:{port}")
        self.app.run(host=host, port=port, debug=False, use_reloader=False)

# Singleton
_server = None
def get_dashboard():
    global _server
    if _server is None:
        _server = DashboardServer()
    return _server

def start_dashboard():
    srv = get_dashboard()
    t = threading.Thread(target=srv.run, daemon=True)
    t.start()
    return srv

def add_log(tag, msg):
    get_dashboard().add_log(tag, msg)
