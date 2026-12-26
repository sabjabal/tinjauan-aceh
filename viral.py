#!/usr/bin/env python3
"""Skor viral isu Aceh -> viral.json (hanya pustaka bawaan Python).
YouTube opsional: set environment variable YOUTUBE_API_KEY."""
import json, os, re, sys, urllib.parse, urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone

KATA_ACEH = ["aceh", "lhokseumawe", "langsa", "sabang", "subulussalam", "meulaboh",
             "takengon", "bireuen", "sigli", "pidie", "gayo", "simeulue", "singkil",
             "mualem", "dek fadh", "dpra"]
STOP = set("di ke dari dan yang untuk pada dengan ini itu akan aceh warga "
           "usai jadi soal saat hingga oleh kota kabupaten "
           "nagan raya jaya pidie bener meriah gayo lues banda barat timur utara selatan tengah besar tenggara daya".split())
BOBOT = {"media": 40, "youtube": 25, "trends": 15}

def ambil(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return r.read()

def token(teks):
    return {w for w in re.findall(r"[a-z0-9]+", teks.lower()) if len(w) > 2 and w not in STOP}

def mirip(a, b):
    return len(a & b) / max(1, min(len(a), len(b)))

def terkait_aceh(teks):
    return any(re.search(r"\b" + re.escape(k) + r"\b", teks.lower()) for k in KATA_ACEH)

def berita():
    q = urllib.parse.urlencode({"q": "Aceh when:1d", "hl": "id", "gl": "ID", "ceid": "ID:id"})
    hasil = []
    for i in ET.fromstring(ambil("https://news.google.com/rss/search?" + q)).iter("item"):
        media = i.findtext("source", "")
        judul = i.findtext("title", "").removesuffix(" - " + media).rstrip(" »")
        hasil.append({"judul": judul, "media": media, "link": i.findtext("link", "")})
    return hasil

def trends():
    hasil = []
    for i in ET.fromstring(ambil("https://trends.google.com/trending/rss?geo=ID")).iter("item"):
        # gabungkan kata kunci + judul berita terkait di dalam item
        teks = " ".join((e.text or "") for e in i.iter() if e.tag.endswith("title"))
        if terkait_aceh(teks):
            hasil.append(i.findtext("title", ""))
    return hasil

def youtube(key):
    api = "https://www.googleapis.com/youtube/v3/"
    sejak = (datetime.now(timezone.utc) - timedelta(days=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
    cari = json.loads(ambil(api + "search?" + urllib.parse.urlencode({
        "part": "id", "q": "Aceh", "type": "video", "order": "viewCount",
        "publishedAfter": sejak, "regionCode": "ID", "maxResults": 50, "key": key})))
    ids = ",".join(x["id"]["videoId"] for x in cari.get("items", []))
    if not ids:
        return []
    data = json.loads(ambil(api + "videos?" + urllib.parse.urlencode(
        {"part": "snippet,statistics", "id": ids, "key": key})))
    return [(v["snippet"]["title"], int(v["statistics"].get("viewCount", 0))) for v in data["items"]]

DOMAIN = {"facebook": ("facebook.com", "fb.watch"), "instagram": ("instagram.com",),
          "tiktok": ("tiktok.com",)}

def cocok_domain(url, domain):
    host = urllib.parse.urlparse(url).hostname or ""
    return any(host == d or host.endswith("." + d) for d in domain)

def medsos():
    """Hanya tautan asli yang sudah ditandai terverifikasi oleh redaksi."""
    try:
        with open("medsos.json", encoding="utf-8") as f:
            data = json.load(f)
    except FileNotFoundError:
        return []
    return [m for m in data
            if m.get("diverifikasi") is True and m.get("cara_cek")
            and m.get("link", "").startswith("https://")
            and cocok_domain(m["link"], DOMAIN.get(m.get("platform"), ()))]

def kelompokkan(daftar):
    isu = []
    for b in daftar:
        t = token(b["judul"])
        for k in isu:
            if len(t & k["token"]) >= 2 and mirip(t, k["token"]) >= 0.5:
                k["berita"].append(b)
                break
        else:
            isu.append({"token": t, "berita": [b]})
    return isu

def nilai(isu, tren, video, aktif):
    hasil = []
    for k in isu:
        t = k["token"]
        media = len({b["media"] for b in k["berita"]})
        tayang = sum(v for j, v in video if len(t & token(j)) >= 2)
        dicari = any(token(x) and mirip(t, token(x)) >= 0.6 for x in tren)
        hasil.append({"judul": k["berita"][0]["judul"], "link": k["berita"][0]["link"],
                      "jumlah_media": media,
                      "tayangan_youtube": tayang, "dicari_di_google": dicari})
    maks_media = max((h["jumlah_media"] for h in hasil), default=1)
    maks_yt = max((h["tayangan_youtube"] for h in hasil), default=0) or 1
    total = sum(BOBOT[s] for s in aktif) or 1
    for h in hasil:
        v = {"media": h["jumlah_media"] / maks_media,
             "youtube": h["tayangan_youtube"] / maks_yt,
             "trends": 1.0 if h["dicari_di_google"] else 0.0}
        h["skor"] = round(100 * sum(BOBOT[s] * v[s] for s in aktif) / total)
    return sorted(hasil, key=lambda h: h["skor"], reverse=True)[:20]

def main():
    daftar = berita()  # sumber utama; kalau gagal, viral.json lama tidak ditimpa
    aktif, tren, video = ["media"], [], []
    try:
        tren = trends(); aktif.append("trends")
    except Exception as e:
        print("Trends gagal:", type(e).__name__, file=sys.stderr)
    key = os.getenv("YOUTUBE_API_KEY")
    if key:
        try:
            video = youtube(key); aktif.append("youtube")
        except Exception as e:  # jangan cetak URL, berisi API key
            print("YouTube gagal:", type(e).__name__, file=sys.stderr)
    out = {"diperbarui": datetime.now(timezone.utc).isoformat(), "sumber": aktif,
           "isu": nilai(kelompokkan(daftar), tren, video, aktif),
           "medsos": medsos()}
    with open("viral.json", "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    print(f"{len(out['isu'])} isu disimpan, sumber: {', '.join(aktif)}")

if __name__ == "__main__":
    main()
