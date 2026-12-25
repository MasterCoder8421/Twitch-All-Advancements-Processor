import cv2
import numpy as np
import os
import time

REF_DIR = "digits/cut"
SIZE = (21, 33)
FONT_RGB = np.array([30, 255, 109], dtype=np.float32)
MAX_DIST = 120.0
MIN_COLOR = 15.0
MIN_SCORE = 0.5
timer_x, timer_y = 33, 605

letter_bounds = [
    (100, 121),
    (122, 143),
    (150, 171),
    (171, 192),
    (199, 220),
    (221, 242),
    (72, 93),
]

def prep(img):
    if (img.shape[1], img.shape[0]) != SIZE:
        img = cv2.resize(img, SIZE, interpolation=cv2.INTER_LINEAR)
    img = cv2.cvtColor(img, cv2.COLOR_BGR2RGB).astype(np.float32)
    img = cv2.GaussianBlur(img, (3, 3), 0.6)

    dist = np.linalg.norm(img - FONT_RGB, axis=2)
    sim = np.clip(1.0 - dist / MAX_DIST, 0.0, 1.0)
    energy = float(np.sum(sim))

    sim -= sim.mean()
    norm = np.linalg.norm(sim)
    return (sim / norm if norm else sim), energy


def load_templates(folder=REF_DIR):
    templates = {}
    for name in os.listdir(folder):
        stem, ext = os.path.splitext(name)
        if ext.lower() != ".png":
            continue
        img = cv2.imread(os.path.join(folder, name))
        if img is not None:
            templates[stem[-1]], _ = prep(img)
    return templates






def classify(img_or_path, templates):
    img = cv2.imread(img_or_path) if isinstance(img_or_path, str) else img_or_path
    if img is None:
        return None
    x, energy = prep(img)
    if energy < MIN_COLOR:
        return "N"

    best_digit, best_score = max(
        ((k, np.sum(x * v)) for k, v in templates.items()),
        key=lambda kv: kv[1],
    )
    return best_digit if best_score >= MIN_SCORE else "N"


def get_time(full_img, tpls):
    timer = full_img[:timer_x, timer_y:, :]
    nums = [timer[:, start:end, :] for start, end in letter_bounds]
    minute1 = classify(nums[0], tpls)
    minute2 = classify(nums[1], tpls)
    second1 = classify(nums[2], tpls)
    second2 = classify(nums[3], tpls)
    hundreth1 = classify(nums[4], tpls)
    hundreth2 = classify(nums[5], tpls)
    hour = classify(nums[6], tpls)
    try:
        try:
            return (int(hour)*60+int(minute1)*10+int(minute2))*60 + int(second1)*10+int(second2) + (int(hundreth1)*10+int(hundreth2))/100
        except Exception as e:
            return (int(minute1)*10+int(minute2))*60 + int(second1)*10+int(second2) + (int(hundreth1)*10+int(hundreth2))/100
    except Exception as e:
        return None

if __name__ == "__main__":
    tpls = load_templates()
    st = time.time()
    count = 0
    for num in range(10):
        folder = f"dataset/{num}/"
        for name in os.listdir(folder):
            count += 1
            pred = classify(os.path.join(folder, name), tpls)
            if pred != str(num):
                print(num, name, pred)
    for name in os.listdir("dataset/no_digit/"):
        count += 1
        pred = classify(os.path.join("dataset/no_digit/", name), tpls)
        if pred != "N":
            print("N", name, pred)
    print(count / (time.time() - st))

    print(get_time(cv2.imread("digit2.png"), tpls))