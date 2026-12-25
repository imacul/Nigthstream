"""Nightstream local-only server. Python 3.10+, no dependencies."""
import json, os, re, shutil, tempfile, threading, mimetypes
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit
from folder_scan import FolderScanner, read_records
ROOT=Path(__file__).resolve().parent
DATA=ROOT/".nightstream"
DATA.mkdir(exist_ok=True)
LOCK=threading.RLock()
SCANNER=FolderScanner(DATA, LOCK)
def location(kind, ident):
    if kind not in ("shows","videos","posters") or not re.fullmatch(r"[a-f0-9-]{36}",ident):
        raise ValueError("Invalid library identifier")
    folder=DATA/kind
    folder.mkdir(exist_ok=True)
    return folder/(ident+(".json" if kind=="shows" else ""))
class Handler(BaseHTTPRequestHandler):
    def reply(self,status,body=b"",typ="application/json"):
        self.send_response(status)
        self.send_header("Content-Type",typ)
        self.send_header("Content-Length",str(len(body)))
        self.send_header("Cache-Control","no-store")
        self.end_headers()
        if self.command!="HEAD": self.wfile.write(body)
    def route(self):
        return urlsplit(self.path).path.strip("/").split("/")
    def allowed(self):
        return self.headers.get("Host") in ("localhost:8000","127.0.0.1:8000") and self.headers.get("Origin") in (None,"http://localhost:8000","http://127.0.0.1:8000")
    def do_GET(self):
        if not self.allowed(): return self.reply(403)
        parts=self.route()
        try:
            if parts in ([""],["index.html"]):
                return self.reply(200,(ROOT/"index.html").read_bytes(),"text/html; charset=utf-8")
            if parts==["api","shows"]:
                with LOCK:
                    items=[json.loads(p.read_text(encoding="utf-8")) for p in (DATA/"shows").glob("*.json")]
                return self.reply(200,json.dumps(items).encode())
            if len(parts)!=3 or parts[0]!="api": return self.reply(404)
            path=location(parts[1],parts[2])
            linked_type=None
            if parts[1]=="videos" and not path.is_file():
                linked=SCANNER.resolve_link(parts[2])
                if linked: path,linked_type=linked
            if not path.is_file(): return self.reply(404)
            if parts[1]=="shows": return self.reply(200,path.read_bytes())
            with path.open("rb") as f:
                size=os.fstat(f.fileno()).st_size
                start,end=0,size-1
                range_header=self.headers.get("Range")
                if range_header:
                    m=re.fullmatch(r"bytes=(\d*)-(\d*)",range_header)
                    if not m or not (m[1] or m[2]): return self.reply(416)
                    if m[1]:
                        start=int(m[1]); end=min(end,int(m[2])) if m[2] else end
                    else: start=max(0,size-int(m[2]))
                    if start>end or start>=size:
                        self.send_response(416); self.send_header("Content-Range",f"bytes */{size}"); self.send_header("Content-Length","0"); self.end_headers(); return
                typfile=path.with_suffix(".type")
                typ=linked_type or (typfile.read_text() if typfile.exists() else "application/octet-stream")
                self.send_response(206 if range_header else 200)
                self.send_header("Content-Type",typ)
                self.send_header("X-Content-Type-Options","nosniff")
                self.send_header("Accept-Ranges","bytes")
                self.send_header("Content-Length",str(end-start+1))
                if range_header: self.send_header("Content-Range",f"bytes {start}-{end}/{size}")
                self.end_headers()
                if self.command=="HEAD": return
                f.seek(start)
                remaining=end-start+1
                while remaining:
                    chunk=f.read(min(1024*1024,remaining))
                    if not chunk: break
                    self.wfile.write(chunk); remaining-=len(chunk)
        except (BrokenPipeError,ConnectionResetError): pass
        except ValueError: self.reply(400)
        except OSError: self.reply(404)
    do_HEAD=do_GET
    def do_POST(self):
        if not self.allowed(): return self.reply(403)
        parts=self.route()
        if parts not in (["api","scan-folder"], ["api","import-folder"]): return self.reply(404)
        if self.headers.get("Content-Type","").split(";")[0].lower() != "application/json": return self.reply(415)
        try:
            length=int(self.headers.get("Content-Length","-1"))
            if length < 0 or length > 16384: return self.reply(413)
            body=json.loads(self.rfile.read(length))
            if not isinstance(body,dict): raise ValueError("Expected JSON object")
            result=SCANNER.scan(body.get("folder")) if parts[1]=="scan-folder" else SCANNER.commit(body.get("token"))
            return self.reply(200,json.dumps(result,ensure_ascii=False).encode())
        except (ValueError,TypeError,RuntimeError,OSError) as err:
            message=str(err) or "Unable to access the selected folder."
            return self.reply(400,json.dumps({"error":message}).encode())
    def do_PUT(self):
        if not self.allowed(): return self.reply(403)
        parts=self.route()
        if len(parts)!=3 or parts[0]!="api": return self.reply(404)
        temp=None
        try:
            path=location(parts[1],parts[2])
            if parts[1]=="videos" and SCANNER.link_metadata(parts[2]): return self.reply(409)
            length=int(self.headers.get("Content-Length","-1"))
            if length<0: return self.reply(411)
            if parts[1]=="shows" and length>10*1024*1024: return self.reply(413)
            typ=self.headers.get("Content-Type","application/octet-stream").split(";")[0]
            if parts[1]=="posters" and typ not in ("image/jpeg","image/png","image/webp","image/gif","image/avif","image/bmp"): return self.reply(415)
            if parts[1]=="videos" and not (typ.startswith("video/") or typ=="application/octet-stream"): return self.reply(415)
            with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as f:
                temp=Path(f.name)
                remaining=length
                while remaining:
                    chunk=self.rfile.read(min(1024*1024,remaining))
                    if not chunk: raise ValueError("Incomplete upload")
                    f.write(chunk); remaining-=len(chunk)
            if parts[1]=="shows":
                obj=json.loads(temp.read_text(encoding="utf-8"))
                if obj.get("id")!=parts[2]: raise ValueError("Invalid show")
            with LOCK:
                os.replace(temp,path)
                if parts[1]!="shows": path.with_suffix(".type").write_text(typ)
            self.reply(200,b'{"ok":true}')
        except (ValueError,TypeError): self.reply(400)
        except OSError: self.reply(500)
        finally:
            if temp: temp.unlink(missing_ok=True)
    def do_DELETE(self):
        if not self.allowed(): return self.reply(403)
        parts=self.route()
        if len(parts)!=3 or parts[0]!="api": return self.reply(404)
        try:
            path=location(parts[1],parts[2])
            with LOCK:
                if parts[1]=="videos" and SCANNER.link_metadata(parts[2]):
                    if any(ep.get("id")==parts[2] for show in read_records(DATA) for ep in show.get("episodes",[])):
                        return self.reply(409)
                    SCANNER.link_location(parts[2]).unlink(missing_ok=True)
                # Only library-owned paths are removed; linked source paths never reach unlink().
                path.unlink(missing_ok=True)
                if parts[1]!="shows": path.with_suffix(".type").unlink(missing_ok=True)
            self.reply(200,b'{"ok":true}')
        except ValueError: self.reply(400)
        except OSError: self.reply(500)
if __name__=="__main__":
    print("Nightstream: http://localhost:8000 (offline-ready)")
    ThreadingHTTPServer(("127.0.0.1",8000),Handler).serve_forever()
