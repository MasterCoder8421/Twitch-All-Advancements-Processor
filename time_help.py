import datetime

def fmt_time(sec):
  return str(datetime.timedelta(seconds=int(sec)))

def format_yt_timestamp(seconds):
    seconds = max(0, int(seconds))
    hours = seconds // 3600
    minutes = (seconds % 3600) // 60
    secs = seconds % 60
    return f"{hours:02d}h{minutes:02d}m{secs:02d}s"