import subprocess
import numpy as np
import cv2
from match import get_time,load_templates
import time
from concurrent.futures import ThreadPoolExecutor,as_completed
import os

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
        "--print", "%(width)s %(height)s %(duration)s %(url)s",
        "--no-warnings",
        URL,
    ]
    width_s, height_s, duration_s, stream_url = subprocess.check_output(probe_cmd, text=True).strip().split()
    WIDTH, HEIGHT = int(width_s), int(height_s)
    vod_length = float(duration_s)
    FRAME_SIZE = WIDTH * HEIGHT * 3
    FPS = 3

    print(f"Native resolution detected: {WIDTH}x{HEIGHT}")
    ffmpeg_cmd = [
        "ffmpeg",
        "-nostdin",
        "-i", stream_url,
        "-vf", f"fps={FPS}",
        "-an",
        "-f", "rawvideo",
        "-pix_fmt", "bgr24",
        "-loglevel", "error",
        "pipe:1",
    ]

    tpls = load_templates()
    frames = 0
    runs = []

    run_start = None
    start_time = 0
    last_seen_frame = 0
    last_frame = 0
    pending = []
    aa_votes = []

    def save_run():
        runs.append({
            "start time": start_time,
            "end time": last_seen_frame,
            "length": last_seen_frame - start_time,
            "final igt": last_frame,
            "is_aa": sum(aa_votes) > len(aa_votes) / 2,
            "run_start": run_start,
            "votes": aa_votes,
        })

    st = time.time()
    p_ff = subprocess.Popen(ffmpeg_cmd, stdout=subprocess.PIPE, bufsize=FRAME_SIZE * 4)
    try:
        while True:
            raw_frame = p_ff.stdout.read(FRAME_SIZE)
            if len(raw_frame) != FRAME_SIZE:
                break
            frames += 1
            stream_time = frames / FPS

            frame = np.frombuffer(raw_frame, dtype=np.uint8).reshape((HEIGHT, WIDTH, 3))
            in_game_time = get_time(frame, tpls)
            if in_game_time is None:
                continue

            implied = stream_time - in_game_time

            if run_start is not None and abs(implied - run_start) <= 2:
                last_frame = in_game_time
                last_seen_frame = stream_time
                pending = []
                diff = frame[91, 19].astype(np.float32) - np.array([42.71, 183.29, 210.43])
                aa_votes.append(bool(np.dot(diff, diff) < 80**2))
                continue

            pending = [p for p in pending if abs(p[0] - implied) <= 2]
            pending.append((implied, stream_time))
            if len(pending) < 8 or stream_time - pending[0][1] < 4:
                continue

            if runs and abs(implied - runs[-1]["run_start"]) <= 2:
                old = runs.pop()
                start_time, aa_votes = old["start time"], old["votes"]
            elif run_start is None or implied > last_seen_frame - 5:
                if run_start is not None:
                    save_run()
                start_time, aa_votes = pending[0][1], []
            elif not (implied > run_start and in_game_time >= last_frame):
                continue

            run_start = implied
            last_frame = in_game_time
            last_seen_frame = stream_time
            pending = []

        if run_start is not None:
            save_run()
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

    for r in runs:
        print(f"Run: {fmt_time(r['start time'])} - {fmt_time(r['end time'])}, RTA: {fmt_time(r['final igt'])}, Is AA: {r['is_aa']}")
    print(f"Time to process stream: {fmt_time(time.time() - st)}")
    print(f"Number of runs: {len(runs)}")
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

os.makedirs("runs/potential", exist_ok=True)
os.makedirs("runs/all", exist_ok=True)

st = time.time()
with ThreadPoolExecutor(max_workers=8) as video_processor:
    future_to_url = {
        video_processor.submit(download_video_and_save_file, url): url
        for url in urls
    }

    for future in as_completed(future_to_url):
        url = future_to_url[future]
        try:
            future.result()  # Re-raises any exception thrown inside process_vod(url)
        except Exception as exc:
            print(f"[ERROR] Failed processing {url}: {exc}")

print(f"Total time to process: {fmt_time((time.time()-st))}")