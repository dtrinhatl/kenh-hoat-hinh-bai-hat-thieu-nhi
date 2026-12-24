"""Tải video lên YouTube và hẹn giờ công khai.
  pip install google-api-python-client google-auth-oauthlib
  python dang.py            xem lịch, KHÔNG đăng gì
  python dang.py --dang     tải lên thật, để riêng tư rồi tự công khai đúng giờ
Mục nào đã có video_id sẽ bỏ qua. publish_at trống = tự xếp vào 18:00 (giờ VN) thứ Ba hoặc thứ Sáu còn trống kế tiếp (2 bài/tuần).
Trước khi tải, chương trình kiểm tra tên kênh khớp với KENH bên dưới, sai kênh thì dừng."""
import json,sys
from datetime import datetime,timedelta
from pathlib import Path
from zoneinfo import ZoneInfo
KENH=""        # điền đúng tên kênh thiếu nhi, ví dụ "Bé Na & Cún Bông"
NGAY=(1,4)     # 0=thứ Hai ... 1=thứ Ba, 4=thứ Sáu
H=Path(__file__).parent; Q=H/"lich.json"; q=json.loads(Q.read_text("utf8")); VN=ZoneInfo("Asia/Ho_Chi_Minh")
used={datetime.fromisoformat(v["publish_at"]).date() for v in q if v["publish_at"]}; day=datetime.now(VN)
def slot():
    d=day.replace(hour=18,minute=0,second=0,microsecond=0)
    while d<day+timedelta(hours=1) or d.weekday() not in NGAY or d.date() in used: d+=timedelta(days=1)
    used.add(d.date()); return d.isoformat()
todo=[v for v in q if not v["video_id"]]
for v in todo:
    if not (H/v["file"]).exists(): sys.exit(f"Thiếu file: {v['file']}")
    if not v["publish_at"] or datetime.fromisoformat(v["publish_at"])<day: v["publish_at"]=slot()
    print(v["publish_at"],"|",v["title"])
if "--dang" not in sys.argv: sys.exit("(Mới xem lịch. Thêm --dang để tải lên thật.)")
if not KENH: sys.exit("Hãy điền tên kênh vào KENH ở đầu file trước khi đăng.")
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload
SC=["https://www.googleapis.com/auth/youtube.upload","https://www.googleapis.com/auth/youtube.readonly"]; tk=H/"token.json"
c=Credentials.from_authorized_user_file(tk,SC) if tk.exists() else None
if c and c.expired and c.refresh_token: c.refresh(Request())
if not c or not c.valid: c=InstalledAppFlow.from_client_secrets_file(H/"client_secret.json",SC).run_local_server(port=0)
tk.write_text(c.to_json()); yt=build("youtube","v3",credentials=c)
ten=[i["snippet"]["title"] for i in yt.channels().list(part="snippet",mine=True).execute().get("items",[])]
if ten!=[KENH]: (tk.unlink(),sys.exit(f"Sai kênh: đang đăng nhập {ten}, cần '{KENH}'. Chưa tải gì lên. Chạy lại và chọn đúng kênh."))
for v in todo:
    r=yt.videos().insert(part="snippet,status",body=dict(
        snippet=dict(title=v["title"],description=v["description"],tags=v["tags"],categoryId="10",defaultLanguage="vi",defaultAudioLanguage="vi"),
        status=dict(privacyStatus="private",publishAt=v["publish_at"],selfDeclaredMadeForKids=True)),
        media_body=MediaFileUpload(str(H/v["file"]),resumable=True)).execute()
    v["video_id"]=r["id"]; Q.write_text(json.dumps(q,ensure_ascii=False,indent=1),"utf8"); print("Đã tải:","https://youtu.be/"+r["id"])
    try: yt.thumbnails().set(videoId=r["id"],media_body=str(H/v["thumbnail"])).execute()
    except Exception as e: print("Chưa đặt được ảnh bìa:",e)
