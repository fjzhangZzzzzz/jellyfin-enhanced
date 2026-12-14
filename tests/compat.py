"""Run in the isolated server's network namespace with a synthetic library."""
import json
import os
from pathlib import Path
import sys
import time
import urllib.request

phase = sys.argv[1]
assert phase in ("init", "write", "verify")
headers = {"Authorization": 'MediaBrowser Client="Compatibility", Device="Lab", DeviceId="lab", Version="1"', "Content-Type": "application/json"}
opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def api(path, body=None, raw=False):
    data = None if body is None else json.dumps(body).encode()
    request = urllib.request.Request("http://127.0.0.1:8096/" + path, data, headers)
    with opener.open(request, timeout=10) as response:
        payload = response.read()
        return payload if raw else json.loads(payload or b"null")


for attempt in range(90):
    try:
        info = api("System/Info/Public")
        if isinstance(info, dict) and "Version" in info and "StartupWizardCompleted" in info:
            break
        time.sleep(1)
    except OSError:
        if attempt == 89:
            raise
        time.sleep(1)
else:
    raise RuntimeError("Server did not finish startup")
assert info["Version"].startswith("12.4."), info["Version"]
password = os.environ["LAB_PASSWORD"]
if phase == "init":
    assert not info["StartupWizardCompleted"]
    api("Startup/User")
    api("Startup/User", dict(Name="sample", Password=password))
    api("Startup/Complete", {})
login = api("Users/AuthenticateByName", dict(Username="sample", Pw=password))
headers["Authorization"] += ', Token="' + login["AccessToken"] + '"'
user = login["User"]
uid = user["Id"]
if phase == "init":
    options = dict(EnableRealtimeMonitor=False, EnableInternetProviders=False,
                   EnableChapterImageExtraction=False, EnableTrickplayImageExtraction=False,
                   PathInfos=[dict(Path="/media")])
    api("Library/VirtualFolders?name=Movies&collectionType=movies&paths=%2Fmedia&refreshLibrary=true",
        dict(LibraryOptions=options))
for _ in range(60):
    items = api("Items?Recursive=true&IncludeItemTypes=Movie&UserId=" + uid)["Items"]
    if len(items) == 1:
        item = api("Items/" + items[0]["Id"] + "?userId=" + uid)
        if any(s["Type"] == "Subtitle" for s in item.get("MediaStreams", [])):
            break
    if phase == "init" and _ == 5:
        api("Library/Refresh", {})
    time.sleep(1)
else:
    raise RuntimeError("Expected one movie with external subtitle")
source = item["MediaSources"][0]
external = next(s for s in source["MediaStreams"] if s["Type"] == "Subtitle" and s["IsExternal"])
subtitle = api(f"Videos/{item['Id']}/{source['Id']}/Subtitles/{external['Index']}/Stream.srt", raw=True)
assert b"Sample" in subtitle and b"00:07:00" in subtitle
state = dict(server=info["Id"], user=uid, item=item["Id"], policy=user["Policy"],
             tracks=[[s["Type"], s["Index"], s.get("Codec"), s.get("IsExternal")] for s in item["MediaStreams"]])
expected = Path("expected.json")
if phase == "init":
    expected.write_text(json.dumps(state))
else:
    before = json.loads(expected.read_text())
    assert before == state, [key for key in before if before[key] != state[key]]
path = "UserItems/" + state["item"] + "/UserData?userId=" + uid
position = 420 * 10_000_000
if phase == "write":
    api(path, dict(IsFavorite=True, PlaybackPositionTicks=position, Played=False, PlayCount=1, LastPlayedDate="2026-01-01T00:00:00Z"))
data = api(path)
if phase != "init":
    assert data["IsFavorite"] and data["PlaybackPositionTicks"] == position
    resume = api("UserItems/Resume?userId=" + uid + "&mediaTypes=Video")
    assert any(i["Id"] == state["item"] for i in resume["Items"])
else:
    assert not data["IsFavorite"] and data["PlaybackPositionTicks"] == 0
print(phase, info["Version"], state["tracks"], data["IsFavorite"], data["PlaybackPositionTicks"])
