import argparse
import hashlib
import json
import sys
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

def endpoint(base, path):
    b = urlsplit(base)
    p = urlsplit(path)
    if b.scheme not in ("http", "https") or not b.hostname or b.username or b.password or b.query or b.fragment:
        raise ValueError("Base must be an HTTP(S) URL without credentials, query or fragment")
    if p.scheme or p.netloc or p.fragment or not path.startswith("/") or path.startswith("//") or "\\" in path:
        raise ValueError("Use an absolute request path, not another host")
    return base.rstrip("/") + path

def snapshot(url, timeout=10, limit=1048576):
    start = time.monotonic()
    try:
        try:
            response = build_opener(NoRedirect()).open(Request(url, headers={"Accept":"application/json, */*","User-Agent":"BehaviorDiff/0.1"}), timeout=timeout)
        except HTTPError as exc:
            response = exc
        with response as r:
            raw = r.read(limit + 1)
            if len(raw) > limit:
                return {"error": "response exceeds byte limit"}
            headers = {k: r.headers.get(k) for k in ("Content-Type", "Location")}
            result = {"status":r.status,"headers":headers,"elapsed_ms":round((time.monotonic()-start)*1000,2)}
            try:
                result.update(kind="json",body=json.loads(raw, parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x))))
            except (ValueError, UnicodeError, RecursionError):
                result.update(kind="bytes",body=hashlib.sha256(raw).hexdigest())
            return result
    except (OSError, URLError, ValueError) as exc:
        return {"error":type(exc).__name__+": "+str(exc)}

def pointer(parent, key):
    return parent + "/" + str(key).replace("~","~0").replace("/","~1")

def differences(a,b,ignore=(),path=""):
    if path in ignore:
        return []
    if type(a) is not type(b):
        return [{"path":path,"kind":"type_changed","before":a,"after":b}]
    if isinstance(a,dict):
        out=[]
        for key in sorted(a.keys() | b.keys()):
            p=pointer(path,key)
            if p in ignore: continue
            if key not in a: out.append({"path":p,"kind":"added","after":b[key]})
            elif key not in b: out.append({"path":p,"kind":"removed","before":a[key]})
            else: out.extend(differences(a[key],b[key],ignore,p))
        return out
    if isinstance(a,list):
        out=[]
        for i in range(max(len(a),len(b))):
            p=pointer(path,i)
            if p in ignore: continue
            if i>=len(a): out.append({"path":p,"kind":"added","after":b[i]})
            elif i>=len(b): out.append({"path":p,"kind":"removed","before":a[i]})
            else: out.extend(differences(a[i],b[i],ignore,p))
        return out
    return [] if a==b else [{"path":path,"kind":"changed","before":a,"after":b}]

def compare(a,b,ignore=()):
    if "error" in a or "error" in b:
        return {"status":"inconclusive","before_error":a.get("error"),"after_error":b.get("error")}
    changes=[]
    for field in ("status","headers","kind"):
        changes.extend(differences(a[field],b[field],path="/"+field))
    if a["kind"]==b["kind"]:
        changes.extend(dict(d,path="/body"+d["path"]) for d in differences(a["body"],b["body"],ignore if a["kind"]=="json" else ()))
    return {"status":"changed" if changes else "equal","changes":changes,
            "elapsed_ms":{"before":a["elapsed_ms"],"after":b["elapsed_ms"]}}

def main(argv=None):
    p=argparse.ArgumentParser(description="Compare read-only HTTP API behavior")
    p.add_argument("before"); p.add_argument("after")
    p.add_argument("--path",action="append",required=True)
    p.add_argument("--ignore",action="append",default=[])
    p.add_argument("--timeout",type=float,default=10)
    p.add_argument("--max-bytes",type=int,default=1048576)
    p.add_argument("--out",type=Path,default=Path("behavior.json"))
    a=p.parse_args(argv)
    if a.timeout<=0 or a.max_bytes<=0: p.error("positive limits required")
    if any(not x.startswith("/") or any(c=="~" and (i+1==len(x) or x[i+1] not in "01") for i,c in enumerate(x)) for x in a.ignore): p.error("ignore must be a non-root JSON Pointer")
    try:
        results=[]
        for path in a.path:
            before=snapshot(endpoint(a.before,path),a.timeout,a.max_bytes)
            after=snapshot(endpoint(a.after,path),a.timeout,a.max_bytes)
            results.append({"path":path,**compare(before,after,a.ignore)})
        report={"schema_version":1,"ignore":a.ignore,"results":results}
        a.out.write_text(json.dumps(report,indent=2,ensure_ascii=True)+"\n",encoding="utf-8")
        for r in results: print(r["path"],r["status"])
        return 2 if any(r["status"]=="inconclusive" for r in results) else 1 if any(r["status"]=="changed" for r in results) else 0
    except (ValueError,OSError,RecursionError) as exc:
        print("behaviordiff:",exc,file=sys.stderr); return 2
