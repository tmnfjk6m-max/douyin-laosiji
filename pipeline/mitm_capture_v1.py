import os, json, hashlib, time

OUT = os.path.expanduser("~/DoubaoWork/douyin-laosiji/run/app_capture")
URLS = "/tmp/mitm_urls.log"
os.makedirs(OUT, exist_ok=True)


def request(flow):
    try:
        with open(URLS, "a") as f:
            f.write(flow.request.pretty_url[:200] + "\n")
    except Exception:
        pass


def response(flow):
    try:
        host = flow.request.host
        path = flow.request.path
        if "webcast" not in path and "webcast" not in host:
            return
        ct = flow.response.headers.get("content-type", "")
        if "json" not in ct and "text" not in ct:
            return
        body = flow.response.get_text(strict=False) or ""
        if len(body) < 100:
            return
        name = "%s_%s.json" % (time.strftime("%H%M%S"), hashlib.md5((path + body[:200]).encode()).hexdigest()[:8])
        with open(os.path.join(OUT, name), "w") as f:
            f.write(body)
        with open(os.path.join(OUT, "_manifest.tsv"), "a") as f:
            f.write("%s\t%d\t%s\n" % (name, len(body), path[:150]))
    except Exception:
        pass
