#!/usr/bin/env python3
"""AUREN Windows Local Assistant MVP. Python stdlib only; loopback and read-only tools."""
from __future__ import annotations
import json, os, platform, secrets, shutil, socket, subprocess, threading, time, urllib.error, urllib.request, webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

HOST = "127.0.0.1"
PORT = 8765
OLLAMA = "http://127.0.0.1:11434"
MODEL = os.environ.get("AUREN_OLLAMA_MODEL", "gpt-oss:20b")
MAX_BODY = 32 * 1024
MAX_HISTORY = 12

SYSTEM = """당신은 AUREN의 한국어 PC 보조자입니다.
사용자의 요청을 정확히 이해하고 간결하게 답하십시오.
PC 상태를 물으면 제공된 읽기 전용 도구만 사용하십시오.
임의 명령 실행, 임의 PowerShell 명령 생성/실행, 파일 수정/삭제, 설치, 관리자 권한, 외부 전송을 할 수 있다고 주장하지 마십시오.
도구 결과에 없는 사실을 만들어내지 마십시오. 도구가 실패하면 실패했다고 말하십시오.
현재 첫 버전은 PC/디스크/Ollama 및 AI 그림 환경의 읽기 전용 조회만 지원합니다. 변경 작업은 지원하지 않습니다."""

TOOLS = [
    {"type":"function","function":{"name":"get_pc_status","description":"현재 Windows 운영체제, CPU, 메모리, 사용자 홈 드라이브 여유 공간을 읽기 전용으로 조회합니다.","parameters":{"type":"object","properties":{},"additionalProperties":False}}},
    {"type":"function","function":{"name":"get_ollama_status","description":"로컬 Ollama API 연결 상태와 설치된 모델 목록을 읽기 전용으로 조회합니다.","parameters":{"type":"object","properties":{},"additionalProperties":False}}},
    {"type":"function","function":{"name":"get_image_ai_inventory","description":"기존 Forge/A1111, ComfyUI, NAIA 경로와 Python/Torch/CUDA, 모델 폴더, 커스텀 노드를 제한된 알려진 경로에서 읽기 전용으로 조사합니다. 설치나 설정 변경은 하지 않습니다.","parameters":{"type":"object","properties":{},"additionalProperties":False}}}
]

def _http_json(url: str, timeout: float = 2.5):
    req = urllib.request.Request(url, headers={"Accept":"application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as response:
        return json.loads(response.read(2 * 1024 * 1024).decode("utf-8"))

def get_pc_status():
    home = Path.home()
    try:
        usage = shutil.disk_usage(str(home))
        disk = {"path":"사용자 홈 드라이브","total_gb":round(usage.total/1024**3,1),"free_gb":round(usage.free/1024**3,1)}
    except OSError as exc:
        disk = {"status":"조회 실패","reason":type(exc).__name__}
    memory_gb = None
    try:
        import ctypes
        class MEMORYSTATUSEX(ctypes.Structure):
            _fields_ = [("dwLength",ctypes.c_ulong),("dwMemoryLoad",ctypes.c_ulong),
                        ("ullTotalPhys",ctypes.c_ulonglong),("ullAvailPhys",ctypes.c_ulonglong),
                        ("ullTotalPageFile",ctypes.c_ulonglong),("ullAvailPageFile",ctypes.c_ulonglong),
                        ("ullTotalVirtual",ctypes.c_ulonglong),("ullAvailVirtual",ctypes.c_ulonglong),
                        ("ullAvailExtendedVirtual",ctypes.c_ulonglong)]
        m=MEMORYSTATUSEX(); m.dwLength=ctypes.sizeof(m)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)):
            memory_gb={"total":round(m.ullTotalPhys/1024**3,1),"available":round(m.ullAvailPhys/1024**3,1),"used_percent":int(m.dwMemoryLoad)}
    except Exception:
        pass
    return {"mode":"READ_ONLY","os":platform.platform(),"computer_name":"비공개","processor":platform.processor() or "확인 불가","logical_cpu_count":os.cpu_count(),"memory_gb":memory_gb,"home_drive":disk}

def get_ollama_status():
    try:
        payload = _http_json(OLLAMA + "/api/tags")
        models=[]
        for item in payload.get("models",[])[:100]:
            models.append({"name":item.get("name"),"size_gb":round((item.get("size") or 0)/1024**3,2),"modified_at":item.get("modified_at")})
        try:
            running=_http_json(OLLAMA + "/api/ps").get("models",[])
            running_names=[x.get("name") for x in running]
        except Exception:
            running_names=[]
        return {"connected":True,"endpoint":"127.0.0.1:11434","installed_models":models,"running_models":running_names}
    except Exception as exc:
        return {"connected":False,"endpoint":"127.0.0.1:11434","error":type(exc).__name__,"hint":"Ollama가 실행 중인지 확인하십시오."}

def get_image_ai_inventory():
    if os.name != "nt":
        return {"status":"UNSUPPORTED_PLATFORM","reason":"Windows 전용 탐지기입니다."}
    script = Path(__file__).resolve().parents[2] / "tools" / "windows" / "auren_readonly_inventory.ps1"
    if not script.is_file():
        return {"status":"MISSING_SCRIPT","reason":"AUREN 읽기 전용 인벤토리 스크립트를 찾지 못했습니다."}
    powershell = shutil.which("powershell.exe") or shutil.which("powershell")
    if not powershell:
        return {"status":"MISSING_POWERSHELL","reason":"Windows PowerShell을 찾지 못했습니다."}
    try:
        completed = subprocess.run(
            [powershell, "-NoLogo", "-NoProfile", "-NonInteractive",
             "-File", str(script), "-JsonToStdout"],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
            timeout=90, check=False
        )
    except subprocess.TimeoutExpired:
        return {"status":"TIMEOUT","reason":"읽기 전용 인벤토리 제한 시간 90초를 초과했습니다."}
    except OSError as exc:
        return {"status":"EXECUTION_ERROR","reason":type(exc).__name__}
    if completed.returncode != 0:
        return {"status":"FAILED","exit_code":completed.returncode,
                "reason":"PowerShell 인벤토리 실행이 실패했습니다."}
    if len(completed.stdout.encode("utf-8", errors="replace")) > 2 * 1024 * 1024:
        return {"status":"OUTPUT_LIMIT","reason":"인벤토리 JSON이 2MiB 제한을 초과했습니다."}
    try:
        result = json.loads(completed.stdout)
    except json.JSONDecodeError:
        return {"status":"INVALID_JSON","reason":"인벤토리 출력이 유효한 JSON이 아닙니다."}
    result["assistantInvocation"] = "READ_ONLY"
    return result

def dispatch_tool(name, arguments):
    if not isinstance(arguments, dict) or arguments:
        raise ValueError("이 도구는 인수를 받지 않습니다.")
    if name == "get_pc_status":
        return get_pc_status()
    if name == "get_ollama_status":
        return get_ollama_status()
    if name == "get_image_ai_inventory":
        return get_image_ai_inventory()
    raise ValueError("허용되지 않은 도구입니다.")

def ask_ollama(messages):
    body={"model":MODEL,"messages":[{"role":"system","content":SYSTEM}]+messages[-MAX_HISTORY:],"tools":TOOLS,"stream":False}
    data=json.dumps(body,ensure_ascii=False).encode("utf-8")
    req=urllib.request.Request(OLLAMA+"/api/chat",data=data,headers={"Content-Type":"application/json"},method="POST")
    with urllib.request.urlopen(req,timeout=180) as response:
        result=json.loads(response.read(4*1024*1024).decode("utf-8"))
    return result.get("message") or {}

def chat(messages):
    if not isinstance(messages,list) or not messages or len(messages)>MAX_HISTORY:
        raise ValueError("대화 형식이 올바르지 않습니다.")
    clean=[]
    for item in messages:
        if not isinstance(item,dict) or item.get("role") not in ("user","assistant","tool") or not isinstance(item.get("content",""),str):
            raise ValueError("대화 항목이 올바르지 않습니다.")
        clean.append({k:item[k] for k in ("role","content","tool_name") if k in item and isinstance(item[k],str)})
    for _ in range(4):
        message=ask_ollama(clean)
        calls=message.get("tool_calls") or []
        if not calls:
            text=message.get("content") or ""
            return {"reply":text if text.strip() else "모델이 빈 응답을 반환했습니다. Ollama 모델의 도구 호출/응답 호환성을 확인해야 합니다.","tools_used":[]}
        clean.append({"role":"assistant","content":message.get("content") or "","tool_calls":calls})
        used=[]
        for call in calls[:3]:
            fn=call.get("function") or {}
            name=fn.get("name","")
            args=fn.get("arguments") or {}
            try:
                output=dispatch_tool(name,args)
                used.append(name)
            except Exception as exc:
                output={"error":type(exc).__name__,"message":str(exc)}
            clean.append({"role":"tool","tool_name":name,"content":json.dumps(output,ensure_ascii=False)})
        # continue model turn with bounded, allowlisted tool outputs only
    return {"reply":"도구 호출 반복 제한에 도달했습니다. 요청을 더 작게 나눠 주세요.","tools_used":used}

PAGE = r"""<!doctype html><html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>AUREN PC 비서</title>
<style>
:root{color-scheme:dark}body{margin:0;background:#111827;color:#e5e7eb;font:16px system-ui,sans-serif}main{max-width:820px;margin:auto;padding:20px;min-height:100vh;box-sizing:border-box;display:flex;flex-direction:column}h1{font-size:22px;margin:4px 0}.sub{color:#9ca3af;font-size:13px}.log{flex:1;min-height:45vh;overflow:auto;margin:18px 0;padding:12px;background:#1f2937;border-radius:14px}.msg{white-space:pre-wrap;overflow-wrap:anywhere;padding:12px;margin:8px 0;border-radius:10px;line-height:1.5}.user{background:#164e63;margin-left:12%}.assistant{background:#374151;margin-right:8%}.bar{display:flex;gap:8px}textarea{flex:1;resize:vertical;min-height:54px;max-height:180px;border-radius:10px;padding:12px;background:#1f2937;color:white;border:1px solid #4b5563;font:inherit}button{background:#2563eb;color:white;border:0;border-radius:10px;padding:0 20px;font-weight:700}button:disabled{opacity:.5}.foot{font-size:12px;color:#9ca3af;margin-top:12px}
</style></head><body><main><h1>AUREN PC 비서</h1><div class="sub">로컬 Ollama · 127.0.0.1 · 읽기 전용 1차 버전</div><div id="log" class="log"><div class="msg assistant">한국어로 PC 상태를 물어보세요. 예: “내 PC와 Ollama 상태 점검해.”</div></div><div class="bar"><textarea id="prompt" placeholder="PC에 요청할 내용을 입력하세요"></textarea><button id="send">전송</button></div><div class="foot">현재는 PC·디스크·Ollama·AI 그림 환경의 읽기 전용 조회만 가능합니다. 설치·삭제·파일 변경·임의 명령 실행은 차단되어 있습니다.</div></main>
<script>
const TOKEN="__TOKEN__";const log=document.getElementById('log'),input=document.getElementById('prompt'),send=document.getElementById('send');let history=[];
function add(role,text){const d=document.createElement('div');d.className='msg '+role;d.textContent=text;log.appendChild(d);log.scrollTop=log.scrollHeight}
async function submit(){const text=input.value.trim();if(!text||send.disabled)return;input.value='';add('user',text);history.push({role:'user',content:text});history=history.slice(-10);send.disabled=true;send.textContent='처리 중';try{const r=await fetch('/api/chat',{method:'POST',headers:{'Content-Type':'application/json','Authorization':'Bearer '+TOKEN},body:JSON.stringify({messages:history})});const j=await r.json();if(!r.ok){const detail=j.error==='origin rejected'?` [Origin=${j.received_origin||'(missing)'}, Host=${j.received_host||'(missing)'}]`:'';throw new Error((j.error||'요청 실패')+detail)}add('assistant',j.reply||'응답 없음');history.push({role:'assistant',content:j.reply||''});history=history.slice(-10)}catch(e){add('assistant','오류: '+e.message)}finally{send.disabled=false;send.textContent='전송';input.focus()}}
send.addEventListener('click',submit);input.addEventListener('keydown',e=>{if(e.key==='Enter'&&!e.shiftKey){e.preventDefault();submit()}})
</script></body></html>"""

class Handler(BaseHTTPRequestHandler):
    token = ""
    def log_message(self, *_args): pass
    def _send(self,status,payload,content_type="application/json; charset=utf-8"):
        raw=payload.encode("utf-8") if isinstance(payload,str) else json.dumps(payload,ensure_ascii=False).encode("utf-8")
        self.send_response(status);self.send_header("Content-Type",content_type);self.send_header("Content-Length",str(len(raw)));self.send_header("Cache-Control","no-store");self.send_header("X-Content-Type-Options","nosniff");self.end_headers();self.wfile.write(raw)
    def _safe_host(self):
        return self.headers.get("Host","").lower() in (f"{HOST}:{PORT}",f"localhost:{PORT}")
    def do_GET(self):
        if not self._safe_host(): return self._send(403,{"error":"host rejected"})
        if self.path not in ("/","/index.html"): return self._send(404,{"error":"not found"})
        self._send(200,PAGE.replace("__TOKEN__",self.token),"text/html; charset=utf-8")
    def do_POST(self):
        if not self._safe_host(): return self._send(403,{"error":"host rejected"})
        if self.path!="/api/chat": return self._send(404,{"error":"not found"})
        host = self.headers.get("Host", "")
        if not self._safe_host():
            return self._send(403, {"error": "host rejected"})
        if not secrets.compare_digest(self.headers.get("Authorization", ""), "Bearer " + self.token):
            return self._send(401, {"error": "unauthorized"})
        origin = self.headers.get("Origin")
        if not origin_allowed(origin, host):
            return self._send(403, {
                "error": "origin rejected",
                "received_origin": origin if origin is not None else "(missing)",
                "received_host": host or "(missing)",
                "expected_origin": f"http://{host.lower()}",
            })
        if self.headers.get_content_type().lower() != "application/json":
            return self._send(415, {"error": "application/json required"})
        try:
            size=int(self.headers.get("Content-Length","0"))
            if size<2 or size>MAX_BODY: raise ValueError("요청 크기가 허용 범위를 벗어났습니다.")
            data=json.loads(self.rfile.read(size).decode("utf-8"))
            result=chat(data.get("messages"))
            self._send(200,result)
        except urllib.error.URLError as exc:
            self._send(503,{"error":"Ollama 연결 실패","detail":str(exc.reason)[:200]})
        except Exception as exc:
            self._send(400,{"error":str(exc)[:300]})

def origin_allowed(origin: str | None, host: str) -> bool:
    """Validate the loopback origin, allowing the observed portless form only.

    The portless form is not same-origin under the web platform rules (HTTP
    implies port 80). It is accepted here only for the identical loopback
    hostname, and do_POST still requires the per-process bearer token first.
    """
    allowed_hosts = (f"{HOST}:{PORT}", f"localhost:{PORT}")
    if host.lower() not in allowed_hosts or not origin:
        return False
    expected_name = host.rsplit(":", 1)[0].lower()
    try:
        parsed = urlsplit(origin)
        # Exact port or omitted port for the same loopback hostname only.
        # Explicit alternate ports, alternate hostnames, schemes, null origins,
        # credentials, paths, queries, and fragments are rejected.
        return (
            parsed.scheme == "http"
            and parsed.netloc.lower() in (expected_name, f"{expected_name}:{PORT}")
            and parsed.hostname == expected_name
            and parsed.path in ("", "/")
            and not parsed.query
            and not parsed.fragment
            and parsed.username is None
            and parsed.password is None
        )
    except ValueError:
        return False

def main():
    token=secrets.token_urlsafe(32)
    Handler.token=token
    server=ThreadingHTTPServer((HOST,PORT),Handler)
    server.daemon_threads=True
    url=f"http://{HOST}:{PORT}/"
    print("AUREN PC 비서 시작")
    print("주소: "+url)
    print("중지: 이 창에서 Ctrl+C")
    print("로컬 전용이며 외부 네트워크에 공개되지 않습니다.")
    threading.Timer(1.0,lambda:webbrowser.open(url)).start()
    try: server.serve_forever(poll_interval=0.5)
    except KeyboardInterrupt: print("\nAUREN PC 비서를 종료합니다.")
    finally: server.server_close()

if __name__=="__main__":
    main()
