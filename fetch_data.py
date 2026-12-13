"""Fetches the economic calendar and the latest FRED readings, then writes data.json.
Runs on GitHub every 5 minutes (see .github/workflows/update-data.yml). The FRED key stays secret."""
import json, os, urllib.parse, urllib.request, datetime

UA = {"User-Agent": "Mozilla/5.0 (compatible; EmberBot/1.0)"}
SERIES = {"CPI": "CPILFESL", "PPI": "WPSFD4131", "PCE": "PCEPILFE", "NFP": "PAYEMS"}


def get(url, timeout=25):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)


def build(fetch, key, old):
    now = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    out = {"updated": now, "errors": [], "calendar": [], "fred": {}}
    for name in ("thisweek", "nextweek"):
        try:
            out["calendar"] += fetch("https://nfs.faireconomy.media/ff_calendar_%s.json" % name)
        except Exception as e:
            out["errors"].append("calendar %s: %s" % (name, e))
    if not out["calendar"] and old.get("calendar"):
        out["calendar"] = old["calendar"]
        out["errors"].append("calendar: kept the previous copy")
    if key:
        for ev, sid in SERIES.items():
            try:
                q = urllib.parse.urlencode({"series_id": sid, "api_key": key, "file_type": "json",
                                            "sort_order": "desc", "limit": 6})
                j = fetch("https://api.stlouisfed.org/fred/series/observations?" + q)
                o = [(x["date"], float(x["value"])) for x in j["observations"] if x["value"] not in (".", "")]
                out["fred"][ev] = [{"date": o[i][0],
                                    "v": round(o[i][1] - o[i + 1][1]) if ev == "NFP"
                                    else round((o[i][1] / o[i + 1][1] - 1) * 1000) / 10}
                                   for i in range(len(o) - 1)]
            except Exception as e:
                out["errors"].append("FRED %s: %s" % (ev, e))
                if old.get("fred", {}).get(ev):
                    out["fred"][ev] = old["fred"][ev]
    else:
        out["errors"].append("FRED_API_KEY secret is not set")
        out["fred"] = old.get("fred", {})
    return out


if __name__ == "__main__":
    try:
        old = json.load(open("data.json"))
    except Exception:
        old = {}
    data = build(get, os.environ.get("FRED_API_KEY", "").strip(), old)
    json.dump(data, open("data.json", "w"), separators=(",", ":"))
    print("wrote data.json", len(data["calendar"]), "events,", list(data["fred"]), "errors:", data["errors"])
