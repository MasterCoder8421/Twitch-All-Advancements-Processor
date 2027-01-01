import subprocess
import numpy as np
from match import get_time,load_templates
import time
from concurrent.futures import ThreadPoolExecutor,as_completed
import os
from time_help import fmt_time
import csv 
import datetime

def process_video(URL, source, video_format):
    print(f"Processing {source} vod: {URL}")
    probe_cmd = [
        "yt-dlp",
        "-f", video_format,
        "--print", "%(duration)s %(id)s %(release_timestamp,timestamp)s %(url)s",
        "--no-warnings",
        URL,
    ]
    duration_s, video_id, timestamp_s, stream_url = subprocess.check_output(probe_cmd, text=True).strip().split()
    video_id = video_id.removeprefix("v") if source == "twitch" else video_id
    date = datetime.datetime.fromtimestamp(int(timestamp_s), datetime.timezone.utc).strftime("%Y-%m-%d-%H%M")
    WIDTH, HEIGHT = 852, 480
    vod_length = float(duration_s)
    FRAME_SIZE = WIDTH * HEIGHT * 3
    FPS = 3

    ffmpeg_cmd = [
        "ffmpeg",
        "-nostdin",
        "-i", stream_url,
        "-vf", f"fps={FPS},scale={WIDTH}:{HEIGHT}",
        "-an",
        "-f", "rawvideo",
        "-pix_fmt", "bgr24",
        "-loglevel", "error",
        "pipe:1",
    ]

    tpls = load_templates()
    frames = 0

    st = time.time()
    p_ff = subprocess.Popen(ffmpeg_cmd, stdout=subprocess.PIPE, bufsize=FRAME_SIZE * 4)
    data = [
        ["Stream Time", "Timer Reading", "AA Color Distance"],
    ]
    try:
        while True:
            raw_frame = p_ff.stdout.read(FRAME_SIZE)
            if len(raw_frame) != FRAME_SIZE:
                break
            frames += 1
            stream_time = frames / FPS

            frame = np.frombuffer(raw_frame, dtype=np.uint8).reshape((HEIGHT, WIDTH, 3))
            in_game_time = get_time(frame, tpls)
            diff = frame[91, 19].astype(np.float32) - np.array([42.71, 183.29, 210.43])
            data.append([stream_time, "" if in_game_time is None else in_game_time, np.dot(diff, diff)])
    finally:
        p_ff.stdout.close()
        p_ff.terminate()
        try:
            p_ff.wait(timeout=5)
        except subprocess.TimeoutExpired:
            p_ff.kill()
            p_ff.wait()
    processed = frames / FPS
    if processed < vod_length - 60:
        raise RuntimeError(f"only got {fmt_time(processed)} of {fmt_time(vod_length)}, nothing exported")

    with open(f"runs/raw/{date}_{source}_{video_id}.csv", mode="w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerows(data)

    print(f"Time to process stream: {fmt_time(time.time() - st)}")

def process_twitch(URL):
    process_video(URL, "twitch", "best[height<=480]")

def process_youtube(URL):
    process_video(URL, "youtube", "bestvideo[protocol^=m3u8][height<=480]")


twitch_urls = []
with open("twitch_urls.csv") as diary_file:
    for line in diary_file:
        twitch_urls.append(line.strip())

youtube_urls = []
with open("youtube_urls.csv") as diary_file:
    for line in diary_file:
        youtube_urls.append(line.strip())


os.makedirs("runs/raw", exist_ok=True)

st = time.time()
with ThreadPoolExecutor(max_workers=8) as video_processor:
    future_to_url = {
        video_processor.submit(process_twitch, url): url
        for url in twitch_urls[1:]
    }
    for future in as_completed(future_to_url):
        url = future_to_url[future]
        try:
            future.result()
        except Exception as exc:
            print(f"[ERROR] Failed processing {url}: {exc}")

with ThreadPoolExecutor(max_workers=1) as video_processor:
    future_to_url = {
        video_processor.submit(process_youtube, url): url
        for url in youtube_urls[:0]
    }
    for future in as_completed(future_to_url):
        url = future_to_url[future]
        try:
            future.result()
        except Exception as exc:
            print(f"[ERROR] Failed processing {url}: {exc}")

print(f"Total time to process: {fmt_time((time.time()-st))}")