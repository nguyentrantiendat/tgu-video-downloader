import os, time, tempfile, shutil, glob, json, urllib.request, urllib.parse
from collections import defaultdict, deque
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from starlette.background import BackgroundTask
import yt_dlp

ALLOWED_ORIGINS = os.getenv("ALLOWED_ORIGINS", "https://tgu-confessions.pages.dev").split(",")
RATE_LIMIT = int(os.getenv("RATE_LIMIT_PER_MIN", "6"))
MAX_MB = int(os.getenv("MAX_FILE_MB", "500"))
COOKIES = os.getenv("COOKIES_FILE")  # tuỳ chọn: cookie tài khoản phụ cho trang hay chặn
# YouTube & Facebook miễn phí; trang khác cần vé Pro do web TGU cấp (xác minh qua API của web)
VERIFY_URL = os.getenv("PRO_VERIFY_URL", "https://tgu-confessions.pages.dev/api/ai/video/kiem-tra?ve=")
FREE_HOSTS = ("youtube.com", "youtu.be", "youtube-nocookie.com", "facebook.com", "fb.watch", "fb.com")
ve_cache = {}

app = FastAPI(title="TGU Video Downloader")
app.add_middleware(CORSMiddleware, allow_origins=ALLOWED_ORIGINS, allow_methods=["GET"], allow_headers=["*"])
hits = defaultdict(deque)

def limit(req: Request):
    ip = req.headers.get("x-forwarded-for", req.client.host).split(",")[0].strip()
    q, now = hits[ip], time.time()
    while q and now - q[0] > 60: q.popleft()
    if len(q) >= RATE_LIMIT:
        raise HTTPException(429, "Bạn thao tác quá nhanh, thử lại sau 1 phút.")
    q.append(now)

def base_opts():
    o = {"quiet": True, "noplaylist": True, "max_filesize": MAX_MB * 1024 * 1024,
         # máy chủ đám mây hay bị YouTube đòi đăng nhập: thử lần lượt các client ít bị chặn hơn
         "extractor_args": {"youtube": {"player_client": os.getenv("YT_CLIENTS", "tv_simply,web_safari,mweb,android_vr,default").split(",")}}}
    if COOKIES and os.path.exists(COOKIES): o["cookiefile"] = COOKIES
    return o

def check_url(url):
    if not url.startswith(("http://", "https://")):
        raise HTTPException(400, "Link không hợp lệ.")

def is_free(url):
    host = (urllib.parse.urlparse(url).hostname or "").lower()
    return any(host == h or host.endswith("." + h) for h in FREE_HOSTS)

def check_pro(url, ve):
    if is_free(url): return
    if not ve or len(ve) > 80:
        raise HTTPException(402, "PRO: Trang này cần gói Pro. YouTube và Facebook được tải miễn phí.")
    hit = ve_cache.get(ve)
    if hit and time.time() - hit < 300: return
    try:
        rq = urllib.request.Request(VERIFY_URL + urllib.parse.quote(ve), headers={"User-Agent": "Mozilla/5.0 (TGU-Video-Server)", "Accept": "application/json"})
        with urllib.request.urlopen(rq, timeout=10) as r:
            ok = json.load(r).get("pro")
    except Exception:
        raise HTTPException(503, "Không xác minh được gói Pro, thử lại sau.")
    if not ok:
        raise HTTPException(402, "PRO: Gói Pro đã hết hạn hoặc vé không hợp lệ.")
    if len(ve_cache) > 5000: ve_cache.clear()
    ve_cache[ve] = time.time()

@app.get("/api/health")
def health(): return {"ok": True}

@app.get("/api/sites")
def sites():
    names = sorted({ie.IE_NAME.split(":")[0] for ie in yt_dlp.extractor.gen_extractors() if ie.IE_NAME != "generic"})
    return {"count": len(names), "sites": names}

@app.get("/api/info")
def info(url: str, request: Request, ve: str = ""):
    limit(request); check_url(url); check_pro(url, ve)
    try:
        with yt_dlp.YoutubeDL(base_opts()) as y:
            d = y.extract_info(url, download=False)
    except Exception as e:
        raise HTTPException(400, f"Không lấy được video: {str(e)[:200]}")
    heights = sorted({f.get("height") for f in d.get("formats", []) if f.get("height") and f.get("vcodec") != "none"}, reverse=True)
    return {"title": d.get("title"), "thumbnail": d.get("thumbnail"), "duration": d.get("duration"),
            "uploader": d.get("uploader"), "site": d.get("extractor_key"), "heights": heights[:8] or [0], "free": is_free(url)}

@app.get("/api/download")
def download(url: str, request: Request, quality: str = "best", ve: str = ""):
    limit(request); check_url(url); check_pro(url, ve)
    tmp = tempfile.mkdtemp()
    o = base_opts() | {"outtmpl": os.path.join(tmp, "%(title).80s.%(ext)s")}
    if quality == "mp3":
        o |= {"format": "bestaudio/best",
              "postprocessors": [{"key": "FFmpegExtractAudio", "preferredcodec": "mp3", "preferredquality": "192"}]}
    else:
        h = f"[height<={int(quality)}]" if quality.isdigit() else ""
        o |= {"format": f"bv*{h}+ba/b{h}/b", "merge_output_format": "mp4"}
    try:
        with yt_dlp.YoutubeDL(o) as y: y.download([url])
        files = glob.glob(os.path.join(tmp, "*"))
        if not files: raise RuntimeError("Không có tệp đầu ra (có thể vượt giới hạn dung lượng).")
        f = files[0]
    except Exception as e:
        shutil.rmtree(tmp, ignore_errors=True)
        raise HTTPException(400, f"Tải thất bại: {str(e)[:200]}")
    return FileResponse(f, filename=os.path.basename(f), background=BackgroundTask(shutil.rmtree, tmp, True))
