import subprocess
import numpy as np
import cv2
from match import get_time,load_templates
import time
from concurrent.futures import ThreadPoolExecutor,as_completed

import csv
import datetime


def fmt_time(sec):
  return str(datetime.timedelta(seconds=int(sec)))

def format_yt_timestamp(seconds):
    seconds = max(0, int(seconds))
    hours = seconds // 3600
    minutes = (seconds % 3600) // 60
    secs = seconds % 60
    return f"{hours:02d}h{minutes:02d}m{secs:02d}s"

def export_for_sheets(runs, video_url, min_len=600, out_file="to_review.csv"):
    candidates = [r for r in runs if r["length"] >= min_len]

    with open(out_file, "w", newline="") as f:
        writer = csv.writer(f)
        # writer.writerow([
        #     "run_id",
        #     "jump_link",
        #     "video_start",
        #     "video_end",
        #     "stream length",
        #.    "rta length"
        #     "dragon_death",
        #     "outer_end_exit",
        #     "midgame",
        #     "endgame",
        #     "status",
        #     "is aa",
        # ])

        for i, r in enumerate(candidates, 1):
            start_s = int(r["start time"])
            end_s = int(r["end time"])
            link = f" {video_url}?t={format_yt_timestamp(start_s)} "
            writer.writerow([
                i,
                link,
                fmt_time(start_s),
                fmt_time(end_s),
                fmt_time(r["length"]),
                fmt_time(r["final igt"]),
                "",
                "",
                "",
                "",
                "reset",
                r["is_aa"]
            ])

    print(f"Exported {len(candidates)} candidate runs to {out_file}")



def download_video_and_save_file(URL):

    print(f"Processing twitch vod: {URL}")
    probe_cmd = [
        "yt-dlp",
        "-f", "best[height<=480]",
        "--print", "%(width)s %(height)s %(url)s",
        "--no-warnings",
        URL,
    ]
    width_s, height_s, stream_url = subprocess.check_output(probe_cmd, text=True).strip().split()
    WIDTH, HEIGHT = int(width_s), int(height_s)
    FRAME_SIZE = WIDTH * HEIGHT * 3

    print(f"Native resolution detected: {WIDTH}x{HEIGHT}")
    ffmpeg_cmd = [
        "ffmpeg",
        "-i", stream_url,
        "-vf", "fps=3",
        "-an",
        "-f", "rawvideo",
        "-pix_fmt", "bgr24",
        "-loglevel", "quiet",
        "pipe:1",
    ]
    p_ff = subprocess.Popen(ffmpeg_cmd, stdout=subprocess.PIPE, bufsize=FRAME_SIZE * 4)



    frames = 0
    tpls = load_templates()


    last_frame = None
    start_time = 0
    runs = []
    is_aa = False
    st = time.time()
    try:
        stream_time=0
        last_seen_frame = 0
        while True:
            raw_frame = p_ff.stdout.read(FRAME_SIZE)
            if len(raw_frame) != FRAME_SIZE:
                break
            frames+=1

            frame = np.frombuffer(raw_frame, dtype=np.uint8).reshape((HEIGHT, WIDTH, 3))
            
            stream_time = frames/3
            in_game_time = get_time(frame, tpls)
            if (in_game_time is not None):
                if (last_frame is None):
                    start_time=stream_time
                    diff = frame[91, 19].astype(np.float32) - np.array([42.71, 183.29, 210.43])
                    is_aa = bool(np.dot(diff, diff) < 80**2)
                elif last_frame > in_game_time+1 or stream_time-last_seen_frame >= 10 and last_seen_frame-start_time<=5:
                    print(f"Run detected. Start time: {fmt_time(start_time)}, End time: {fmt_time(last_seen_frame)}, Length: {fmt_time(stream_time-start_time)}, Is AA: {is_aa}")
                    runs.append({"start time":start_time, "end time": last_seen_frame, "length":last_seen_frame-start_time,"final igt":last_frame, "is_aa":is_aa})
                    diff = frame[91, 19].astype(np.float32) - np.array([42.71, 183.29, 210.43])
                    is_aa = bool(np.dot(diff, diff) < 80**2)
                    start_time=stream_time
                last_frame = in_game_time
                last_seen_frame=stream_time
        if (last_frame is not None):
            runs.append({"start time":start_time, "end time": last_seen_frame, "length":last_seen_frame-start_time,"final igt":last_frame, "is_aa":is_aa})
    finally:
        if p_ff.stdout is not None:
            p_ff.stdout.close()
        p_ff.terminate()
        try:
            p_ff.wait(timeout=5)
        except subprocess.TimeoutExpired:
            p_ff.kill()
            p_ff.wait()
    print("Time to process stream: "+str(fmt_time((time.time()-st))))
    print("Number of runs: "+str(len(runs)))
    export_for_sheets(runs, video_url=URL, out_file=f"runs/potential/video-id-{URL[-10:]}-potential.csv")
    export_for_sheets(runs, video_url=URL, min_len=0, out_file=f"runs/all/video-id-{URL[-10:]}-all.csv")

urls = [
    "https://www.twitch.tv/videos/2966051748",
    "https://www.twitch.tv/videos/2965125667",
    "https://www.twitch.tv/videos/2964315543",
    "https://www.twitch.tv/videos/2963288205",
    "https://www.twitch.tv/videos/2962360977",
    "https://www.twitch.tv/videos/2961466576",
    "https://www.twitch.tv/videos/2960598282",
    "https://www.twitch.tv/videos/2959692284",
    "https://www.twitch.tv/videos/2958797246",
    "https://www.twitch.tv/videos/2957968189",
    "https://www.twitch.tv/videos/2956758554",
    "https://www.twitch.tv/videos/2955894590",
    "https://www.twitch.tv/videos/2955084525",
    "https://www.twitch.tv/videos/2954037855",
    "https://www.twitch.tv/videos/2953090766",
    "https://www.twitch.tv/videos/2950770318",
    "https://www.twitch.tv/videos/2949166191",
    "https://www.twitch.tv/videos/2949165599",
    "https://www.twitch.tv/videos/2947297102",
    "https://www.twitch.tv/videos/2946443961",
    "https://www.twitch.tv/videos/2945510449",
    "https://www.twitch.tv/videos/2944609369",
    "https://www.twitch.tv/videos/2940687610",
    "https://www.twitch.tv/videos/2939534380",
    "https://www.twitch.tv/videos/2937665587",
    "https://www.twitch.tv/videos/2936529409",
    "https://www.twitch.tv/videos/2935202707",
    "https://www.twitch.tv/videos/2934004996",
    "https://www.twitch.tv/videos/2932587419",
    "https://www.twitch.tv/videos/2931981525",
    "https://www.twitch.tv/videos/2929900780",
    "https://www.twitch.tv/videos/2929088415",
    "https://www.twitch.tv/videos/2928789829",
    "https://www.twitch.tv/videos/2925174632",
    "https://www.twitch.tv/videos/2924323610",
    "https://www.twitch.tv/videos/2923242578",
    "https://www.twitch.tv/videos/2922108438",
    "https://www.twitch.tv/videos/2921427056",
    "https://www.twitch.tv/videos/2920503326",
    "https://www.twitch.tv/videos/2919637851",
    "https://www.twitch.tv/videos/2918759519",
    "https://www.twitch.tv/videos/2918187237",
    "https://www.twitch.tv/videos/2917786404",
    "https://www.twitch.tv/videos/2916886519",
    "https://www.twitch.tv/videos/2916038039",
    "https://www.twitch.tv/videos/2915174549",
    "https://www.twitch.tv/videos/2914188809",
    "https://www.twitch.tv/videos/2912389270",
    "https://www.twitch.tv/videos/2910600459",
    "https://www.twitch.tv/videos/2909702113",
]

st = time.time()
with ThreadPoolExecutor(max_workers=8) as video_processor:
    future_to_url = {
        video_processor.submit(download_video_and_save_file, url): url
        for url in urls[:1]
    }

    for future in as_completed(future_to_url):
        url = future_to_url[future]
        try:
            future.result()  # Re-raises any exception thrown inside process_vod(url)
        except Exception as exc:
            print(f"[ERROR] Failed processing {url}: {exc}")

print(f"Total time to process: {fmt_time((time.time()-st))}")