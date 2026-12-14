"""Synthetic HTTP origin and Jellyfin integration tests. No network outside the namespace."""
import concurrent.futures
import hashlib
import http.server
import json
import os
from pathlib import Path
import secrets
import sys
import threading
import time
import urllib.request
import urllib.error

mode = sys.argv[1]
root = "http://127.0.0.1:5244/d/example/Movies/lab/orbit.mkv"
relative = "Movies/Orbit/Orbit (2020).strm"
shortcut = Path("media") / relative
sidecar = shortcut.with_suffix(".zh.srt")
hits = []
current = "aac"
fault = ""
blocked = threading.Event()
release = threading.Event()


def padded(name):
    raw = Path(name + ".mkv").read_bytes()
    n = 900000 - len(raw) - 4
    assert 0 <= n < 0x200000
    return raw + b"\xec" + (0x200000 | n).to_bytes(3, "big") + bytes(n)


videos = {a: padded(a) for a in ["aac", "ac3", "ffv1"]}


class Origin(http.server.BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def do_GET(self):
        if self.path.split("?")[0] != "/d/example/Movies/lab/orbit.mkv":
            self.send_error(404)
            return
        payload = videos[current]
        status = fault
        hits.append(current)
        if status == "bad":
            self.send_error(503)
            return
        if status == "late":
            blocked.set()
            release.wait(30)
        start, end = self.headers.get("Range", "bytes=0-")[6:].split("-")
        i, j = int(start), min(int(end or "899999"), 899999)
        self.send_response(206 if "Range" in self.headers else 200)
        self.send_header("Content-Length", str(j - i + 1))
        self.send_header("Content-Type", "video/x-matroska")
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Range", f"bytes {i}-{j}/900000")
        self.end_headers()
        if self.command == "GET":
            try:
                self.wfile.write(payload[i:j+1])
            except OSError:
                pass

    do_HEAD = do_GET


srv = http.server.ThreadingHTTPServer(("127.0.0.1", 5244), Origin)
threading.Thread(target=srv.serve_forever, daemon=True).start()
headers = {"Authorization": 'MediaBrowser Client="Probe", Device="Lab", DeviceId="test", Version="1"', "Content-Type": "application/json"}
opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def api(path, body=None, raw=False):
    data = None if body is None else json.dumps(body).encode()
    req = urllib.request.Request("http://127.0.0.1:8096/" + path, data, headers)
    with opener.open(req, timeout=55) as response:
        payload = response.read()
        return payload if raw else json.loads(payload or b"null")


def atomic(path, value):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(value)
    tmp.replace(path)


def renew():
    link = root + "?sign=" + secrets.token_urlsafe(32) + "=:" + str(int(time.time()) + 3600)
    atomic(shortcut, link)
    return link


if mode == "init":
    renew()
    atomic(sidecar, "1\n00:00:01,000 --> 00:00:05,000\nsample\n")
for _ in range(90):
    try:
        if "StartupWizardCompleted" in (api("System/Info/Public") or {}):
            break
    except OSError:
        pass
    time.sleep(1)
else:
    raise RuntimeError("Not ready")
pw = os.environ["LAB_PASSWORD"]
if mode == "init":
    api("Startup/User")
    api("Startup/User", dict(Name="lab", Password=pw))
    api("Startup/Complete", {})
login = api("Users/AuthenticateByName", dict(Username="lab", Pw=pw))
uid = login["User"]["Id"]
headers["Authorization"] += ', Token="' + login["AccessToken"] + '"'
if mode == "init":
    options = dict(EnableRealtimeMonitor=False, EnableInternetProviders=False,
                   EnableChapterImageExtraction=False, EnableTrickplayImageExtraction=False,
                   PathInfos=[dict(Path="/media")])
    api("Library/VirtualFolders?name=Movies&collectionType=movies&paths=%2Fmedia&refreshLibrary=true",
        dict(LibraryOptions=options))
for attempt in range(50):
    items = api("Items?Recursive=true&IncludeItemTypes=Movie")["Items"]
    if len(items) == 1:
        break
    if attempt == 5:
        api("Library/Refresh", {})
    time.sleep(1)
assert len(items) == 1
iid = items[0]["Id"]
parent = hashlib.sha256(b"/example/Movies/lab").hexdigest().upper()
path = Path("proof") / (parent + ".json")
batch = time.time_ns()
generation = secrets.token_hex(16)


def proof(age=0, bump=False):
    global batch, generation
    batch += 1
    if bump:
        generation = secrets.token_hex(16)
    record = dict(Schema=2, Batch=batch, Checked=int(time.time())-age, Parent=parent,
                  Files={"orbit.mkv":dict(Sha1=hashlib.sha1(videos[current]).hexdigest(),
                                          Size=900000, Generation=generation)})
    atomic(path, json.dumps(record))


def play():
    profile = dict(Name="lab", MaxStreamingBitrate=1000000000, DirectPlayProfiles=[
        dict(Type="Video", Container="mkv", VideoCodec="h264", AudioCodec="aac,ac3")],
        SubtitleProfiles=[dict(Format="srt", Method="External")])
    return api("Items/" + iid + "/PlaybackInfo?UserId=" + uid,
               dict(UserId=uid, DeviceProfile=profile, EnableDirectPlay=True, EnableDirectStream=True,
                    EnableTranscoding=True, AutoOpenLiveStream=True))["MediaSources"][0]


def measure(label, fn, expect=None):
    hits.clear()
    start = time.monotonic()
    result = fn()
    print(mode, label, len(hits), "origin requests", round(time.monotonic()-start, 3), "s", flush=True)
    if expect is not None:
        assert len(hits) == expect, (label, len(hits), expect)
    return result


def codec(src):
    return next(t["Codec"] for t in src["MediaStreams"] if t["Type"] == "Audio")


if mode == "restart":
    assert codec(measure("restart-hit", play, 0)) == current
    sys.exit(0)
proof()
cold = measure("cold", play)
assert codec(cold) == current and hits
one = len(hits)
count = 0 if mode in ("enforce", "seed") else one
warm = measure("warm", play, count)
assert codec(warm) == current
ix = next(t["Index"] for t in warm["MediaStreams"] if t["IsExternal"])


def subtitle():
    return api(f"Videos/{iid}/{warm['Id']}/Subtitles/{ix}/Stream.srt", raw=True)


assert b"sample" in measure("subtitle", subtitle, count)
if mode != "enforce":
    sys.exit(0)
link = renew()
proof()
assert measure("renew", play, 0)["Path"] == link
atomic(sidecar, sidecar.read_text().replace("sample", "updated"))
measure("subtitle-change", play, one)
assert b"updated" in measure("subtitle-updated", subtitle, 0)
proof(age=1800)
measure("expired", play, one)
proof(bump=True)
with concurrent.futures.ThreadPoolExecutor(6) as pool:
    results = measure("concurrent", lambda: list(pool.map(lambda _: play(), range(6))), one)
    assert all(codec(r) == "aac" for r in results)
    fault = "late"
    proof(bump=True)
    old = pool.submit(play)
    assert blocked.wait(15)
    current = "ac3"
    fault = ""
    proof(bump=True)
    new = pool.submit(play)
    try:
        assert codec(new.result(timeout=15)) == "ac3"
    finally:
        release.set()
    try:
        old.result()
        raise AssertionError("stale response")
    except urllib.error.HTTPError as error:
        assert error.code >= 400
assert codec(measure("after-race", play, 0)) == "ac3"
fault = "bad"
proof(bump=True)
try:
    play()
    raise AssertionError("failed probe served stale tracks")
except urllib.error.HTTPError as error:
    assert error.code >= 400
fault = ""
assert codec(measure("recovery", play, one)) == "ac3"
assert codec(measure("recovered-hit", play, 0)) == "ac3"

# A stale proof cannot resurrect a previous binding.

record = json.loads(path.read_text())
proof()
measure("advance", play, 0)
atomic(path, json.dumps(record))
measure("replay", play, one)
proof()
measure("after-replay", play, one)
measure("after-replay-hit", play, 0)
path.unlink()
measure("missing-proof", play, one)
proof()
measure("rebind", play, one)
valid = shortcut.read_text()
atomic(shortcut, valid + "&sign=ambiguous")
hits.clear()
try:
    play()
    raise AssertionError("Ambiguous source accepted")
except urllib.error.HTTPError as error:
    assert error.code >= 400 and not hits
atomic(shortcut, valid)
measure("valid-again", play, one)

# Check the actual user-facing authorization path on the same item.
admin = headers.copy()
admin_id = uid
headers.pop("Authorization")
try:
    play()
    raise AssertionError("Anonymous playback")
except urllib.error.HTTPError as error:
    assert error.code == 401
headers.update(admin)
viewer = api("Users/New", dict(Name="viewer", Password=pw))
uid = viewer["Id"]
policy = api("Users/" + uid)["Policy"]
policy.update(EnableAllFolders=True, EnabledFolders=[], IsAdministrator=False)
api("Users/" + uid + "/Policy", policy)
viewer_login = api("Users/AuthenticateByName", dict(Username="viewer", Pw=pw))
headers["Authorization"] += ', Token="' + viewer_login["AccessToken"] + '"'
viewer_headers = headers.copy()
assert measure("viewer", play, 0)["Path"] == valid
headers.update(admin)
policy.update(EnableAllFolders=False)
api("Users/" + uid + "/Policy", policy)
headers.update(viewer_headers)
renew()
for operation in (play, lambda: api("Items/" + iid)):
    try:
        operation()
        raise AssertionError("Access to revoked item")
    except urllib.error.HTTPError as error:
        assert error.code in (401, 403, 404)
print("anonymous and revoked viewer denied", flush=True)
headers.update(admin)
uid = admin_id

# Real unsupported input. Keep direct playback enabled and let Jellyfin decide.
import urllib.parse
current = "ffv1"
proof(bump=True)
profile = dict(Name="fallback", MaxStreamingBitrate=8000000, DirectPlayProfiles=[
    dict(Type="Video", Container="mkv", VideoCodec="h264", AudioCodec="aac")],
    TranscodingProfiles=[dict(Type="Video", Container="ts", AudioCodec="aac", VideoCodec="h264",
                              Protocol="hls", Context="Streaming")])
res = api("Items/" + iid + "/PlaybackInfo?UserId=" + uid, dict(UserId=uid, DeviceProfile=profile,
          EnableDirectPlay=True, EnableDirectStream=True, EnableTranscoding=True))
tv = res["MediaSources"][0]
assert not tv["SupportsDirectPlay"] and tv["SupportsTranscoding"] and tv.get("TranscodingUrl")
assert codec(tv).startswith("pcm") and any(s["Codec"] == "ffv1" for s in tv["MediaStreams"])


def children(url):
    text = api(url.lstrip("/"), raw=True).decode()
    return [urllib.parse.urljoin("/" + url.lstrip("/"), line)
            for line in text.splitlines() if line and not line.startswith("#")]


playlist = children(tv["TranscodingUrl"])[0]
segments = children(playlist)
assert len(segments) > 1
for index in (0, -1):
    data = api(segments[index].lstrip("/"), raw=True)
    assert len(data) > 188 and data[0] == 71
    Path(f"cache/segment{index}.ts").write_bytes(data)
print("ffv1/pcm automatic HLS fallback", len(segments), flush=True)
