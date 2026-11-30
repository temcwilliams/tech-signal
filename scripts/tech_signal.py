import json, re, sys, time, urllib.request, concurrent.futures
from datetime import datetime, timezone, timedelta
from zoneinfo import ZoneInfo
from email.utils import parsedate_to_datetime
import xml.etree.ElementTree as ET
from pathlib import Path

TODAY=datetime.now(ZoneInfo("America/Chicago")).date().isoformat()
FEEDS=["https://openai.com/news/rss.xml","https://github.com/ollama/ollama/releases.atom","https://www.cisa.gov/cybersecurity-advisories/all.xml","https://feeds.arstechnica.com/arstechnica/index","https://www.bleepingcomputer.com/feed/","https://www.phoronix.com/rss.php"]
def get(url):
    with urllib.request.urlopen(urllib.request.Request(url,headers={"User-Agent":"TechSignal/1.0","Cache-Control":"no-cache"}),timeout=25) as r:
        return r.read()
def collect(url):
    try:
        root=ET.fromstring(get(url))
        rows=[]
        for item in root.findall(".//item")+root.findall(".//{*}entry"):
            title=item.findtext("{*}title")
            link=item.find("{*}link")
            date=item.findtext("{*}pubDate") or item.findtext("{*}published") or item.findtext("{*}updated")
            if not (title and link is not None and date): continue
            try: stamp=parsedate_to_datetime(date)
            except ValueError: stamp=datetime.fromisoformat(date.replace("Z","+00:00"))
            if stamp.tzinfo is None: stamp=stamp.replace(tzinfo=timezone.utc)
            age=datetime.now(timezone.utc)-stamp
            if timedelta(0)<=age<=timedelta(hours=24):
                rows.append({"title":title,"url":link.get("href") or link.text,"published":stamp.isoformat(),"feed":url})
        return rows
    except Exception as e:
        print(f"Feed failed: {url}: {e}",file=sys.stderr)
        return []
def validate(data):
    assert isinstance(data,list), "Archive must be a list"
    dates=set()
    for edition in data:
        date=edition["date"]
        assert date not in dates, f"Duplicate edition {date}"
        dates.add(date)
        assert isinstance(edition["stories"],list)
    today=next((e for e in data if e["date"]==TODAY),None)
    assert today and today["stories"], f"No editorial edition for {TODAY}"
    titles=set()
    for s in today["stories"]:
        for key in ("title","category","status","summary","why","body"):
            assert isinstance(s.get(key),str) and s[key].strip(), f"Missing {key}"
        title=re.sub(r"\W+","",s["title"].lower())
        assert title not in titles, "Duplicate headline"
        titles.add(title)
        assert s.get("sources") and all(x.get("label") and x.get("url","").startswith("https://") for x in s["sources"]), "Missing source links"
    return today
if sys.argv[1]=="collect":
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
        rows=[r for batch in pool.map(collect,FEEDS) for r in batch]
    unique={r["url"]:r for r in rows if r["url"]}
    Path("candidates.json").write_text(json.dumps({"date":TODAY,"unverified_candidates":list(unique.values())},indent=2))
    print(f"Collected {len(unique)} unverified candidates")
    if not unique: sys.exit("No recent candidates collected")
elif sys.argv[1]=="verify":
    expected=validate(json.loads(Path("public/editions.json").read_text()))
    for attempt in range(12):
        try:
            live=json.loads(get("https://tech-signal.onrender.com/editions.json?check="+str(time.time())))
            if next((e for e in live if e["date"]==TODAY),None)==expected:
                print("Live edition matches repository"); sys.exit(0)
        except Exception as e: print(f"Verification attempt {attempt+1}: {e}")
        time.sleep(30)
    sys.exit("Live edition does not match repository")
