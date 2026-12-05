# TGU Video Downloader

A small FastAPI + [yt-dlp](https://github.com/yt-dlp/yt-dlp) service that powers the free **video downloader** tool in [TGU Confessions](https://github.com/nguyentrantiendat/tgu-confessions), a free student toolbox for Tien Giang University (Vietnam).

> 🇻🇳 Máy chủ tải video cho công cụ "Tải video" của TGU Confessions, miễn phí cho sinh viên.

## Endpoints

| Method | Path | Description |
|---|---|---|
| GET | `/api/health` | Health check |
| GET | `/api/sites` | List of sites supported by yt-dlp |
| GET | `/api/info?url=` | Title, thumbnail, duration and available resolutions |
| GET | `/api/download?url=&quality=` | Download as MP4 (`best` or a height such as `720`) or `mp3` |

YouTube and Facebook are free. Other sites need a "Pro" ticket issued by the main site; the ticket is verified against the main site's API.

## Safety

- CORS is limited to the main site (`ALLOWED_ORIGINS`)
- Per-IP rate limit (`RATE_LIMIT_PER_MIN`, default 6/min)
- Max file size (`MAX_FILE_MB`, default 500)
- Temporary files are deleted right after each download

## Run locally

```bash
pip install -r requirements.txt
uvicorn app:app --reload --port 8000
```

## Deploy

Ships with a `Dockerfile` and `render.yaml` for [Render](https://render.com). Set these environment variables as needed: `ALLOWED_ORIGINS`, `RATE_LIMIT_PER_MIN`, `MAX_FILE_MB`, `PRO_VERIFY_URL`, `COOKIES_FILE`.

Please respect each site's terms of service and copyright when downloading content.

## License

[MIT](LICENSE)
