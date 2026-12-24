# kenh-hoat-hinh-bai-hat-thieu-nhi

## Bé Na & Cún Bông

- `tap-01-danh-rang/danh-rang-xinh-xinh-v2.mp4`: bản vui hơn (bản đầu: `danh-rang-xinh-xinh.mp4`); `tap-02-rua-tay/rua-tay-xa-phong.mp4`: tập 2; `thumbnail.jpg`: ảnh bìa; `nhac-nen.mp3`: nhạc không lời để thu giọng thật.
- `tap-01-danh-rang/kich-ban-va-prompt.md`: kịch bản và prompt từng cảnh.
- `ke-hoach-dang.md`: lịch và lời 4 bài tiếp theo.
- `dang-youtube/`: tải lên và hẹn giờ thứ Ba và thứ Sáu, 18:00; chỉ đăng lên kênh ghi ở `KENH`.

## Dựng lại video sau khi sửa lời trong `song.json`

    TTS=piper PIPER_MODEL=vi_VN-vais1000-medium.onnx python3 engine/audio.py tap-01-danh-rang
    node engine/render.js tap-01-danh-rang tap-01-danh-rang/danh-rang-xinh-xinh-v2.mp4

Cần: ffmpeg, fluidsynth + fluid-soundfont-gm, Node + playwright, Python với `numpy scipy soundfile pyworld mido piper-tts onnx`.
Giọng: Piper vi_VN-vais1000 (dữ liệu CC BY 4.0, cần ghi nguồn). Phông Baloo 2 (OFL).
Cảnh trong `engine/scenes.js` vẽ cho tập 1 đến 5; bài khác cần vẽ cảnh mới, nhân vật dùng lại được.

Video (`.mp4`), âm thanh gộp (`.wav`) và `timeline.json` không nằm trong repo: chạy hai lệnh trên để tạo lại. Tập 2: thay bằng `tap-02-rua-tay` và `rua-tay-xa-phong.mp4`. Tập 3: `tap-03-rau-cu` và `rau-cu-di-dieu-hanh.mp4`. Tập 4: `tap-04-don-do-choi` và `don-do-choi-ve-nha.mp4`. Tập 5: `tap-05-chuc-ngu-ngon` và `chuc-ngu-ngon.mp4`.
