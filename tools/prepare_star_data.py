#!/usr/bin/env python3
"""Convert the raw STAR release into the annotation format used by this repository.

Reads : STAR_train.json, STAR_val.json, STAR_test.json, Video_Segments.csv
Writes: train.csv, val.csv, test.csv, gsub_*.json, frame2time_*.json, frames/{vid}/*.png

Usage:
  python tools/prepare_star_data.py --data_dir ../data/star [--video_dir /path/to/Charades_v1_480]
  python tools/prepare_star_data.py --data_dir ../data/star --video_dir /path/to/Charades_v1_480 --extract_frames
  # frames only, reusing existing frame2time_*.json:
  python tools/prepare_star_data.py --data_dir ../data/star --video_dir /path/to/Charades_v1_480 --only_extract_frames
"""

import json
import os
import argparse
import pandas as pd
import numpy as np


def load_star_json(path):
    """Load a STAR json file (single-line or standard json)."""
    with open(path, "r", encoding="utf-8") as f:
        content = f.read().strip()
    try:
        return json.loads(content)
    except json.JSONDecodeError:
        return json.loads(content.split("\n")[0] if "\n" in content else content)


def get_video_properties(video_path):
    """Return frame_count, width, height, fps of a video."""
    try:
        import cv2
        video = cv2.VideoCapture(video_path)
        if not video.isOpened():
            return None, None, None, None
        fc = int(video.get(cv2.CAP_PROP_FRAME_COUNT))
        w = int(video.get(cv2.CAP_PROP_FRAME_WIDTH))
        h = int(video.get(cv2.CAP_PROP_FRAME_HEIGHT))
        fps = video.get(cv2.CAP_PROP_FPS)
        video.release()
        return fc, w, h, fps
    except Exception:
        return None, None, None, None


def star_sample_to_row(sample, video_dir=None, default_fps=24.0):
    """Convert one STAR sample into a CSV row."""
    vid = sample["video_id"]
    qid = sample["question_id"]
    # question type is the qid prefix: "Interaction_T1_1" -> Interaction
    # (interaction, sequence, prediction, feasibility)
    qtype = qid.split("_")[0] if "_" in qid else "Interaction"
    question = sample["question"]
    answer = sample.get("answer", "")

    choices = sample.get("choices", [])
    if choices and isinstance(choices[0], dict):
        a0, a1, a2, a3 = [c["choice"] for c in (choices + [{"choice": ""}] * 4)[:4]]
    else:
        a0, a1, a2, a3 = (list(choices) + [""] * 4)[:4]

    if video_dir:
        vpath = os.path.join(video_dir, f"{vid}.mp4")
        if os.path.exists(vpath):
            fc, w, h, fps = get_video_properties(vpath)
            if fc is not None:
                return vid, fc, w or 640, h or 360, question, answer, qid, qtype, a0, a1, a2, a3

    start, end = sample.get("start", 0), sample.get("end", 10)
    fc = int(max(end - start, 1) * default_fps)
    return vid, fc, 640, 360, question, answer, qid, qtype, a0, a1, a2, a3


def star_json_to_csv(data_dir, split, video_dir=None):
    """STAR_{split}.json -> {split}.csv"""
    json_path = os.path.join(data_dir, f"STAR_{split}.json")
    if not os.path.exists(json_path):
        print(f"  [skip] {json_path} not found")
        return None

    data = load_star_json(json_path)
    rows = []
    for s in data:
        r = star_sample_to_row(s, video_dir)
        rows.append({
            "video_id": r[0], "frame_count": r[1], "width": r[2], "height": r[3],
            "question": r[4], "answer": r[5], "qid": r[6], "type": r[7],
            "a0": r[8], "a1": r[9], "a2": r[10], "a3": r[11],
        })

    csv_path = os.path.join(data_dir, f"{split}.csv")
    pd.DataFrame(rows).to_csv(csv_path, index=False)
    print(f"  [ok] {csv_path} ({len(rows)} samples)")
    return pd.DataFrame(rows)


def build_gsub(csv_path, segments_path, video_dir, data_dir, split):
    """Build gsub_{split}.json (per-video duration, fps and per-question segments)."""
    if not os.path.exists(csv_path) or not os.path.exists(segments_path):
        print(f"  [skip] gsub_{split}.json")
        return None

    df = pd.read_csv(csv_path)
    seg = pd.read_csv(segments_path)
    gsub = {}
    default_fps = 24.0

    for _, row in df.iterrows():
        vid, qid = str(row["video_id"]), str(row["qid"])
        srows = seg[seg["question_id"] == qid]
        if srows.empty:
            continue
        start, end = float(srows["start"].values[0]), float(srows["end"].values[0])

        if vid in gsub:
            gsub[vid]["location"][qid] = [[start, end]]
        else:
            duration, fps = end - start, default_fps
            if video_dir:
                vpath = os.path.join(video_dir, f"{vid}.mp4")
                if os.path.exists(vpath):
                    fc, _, _, fps = get_video_properties(vpath)
                    if fps and fps > 0 and fc:
                        duration = fc / fps
                        gsub[vid] = {"duration": duration, "fps": fps, "location": {qid: [[start, end]]}}
                        continue
            vid_seg = seg[seg["video_id"] == vid]
            duration = vid_seg["end"].max() if not vid_seg.empty else duration
            gsub[vid] = {"duration": float(duration), "fps": default_fps, "location": {qid: [[start, end]]}}

    out = os.path.join(data_dir, f"gsub_{split}.json")
    with open(out, "w", encoding="utf-8") as f:
        json.dump(gsub, f, indent=2)
    print(f"  [ok] {out} ({len(gsub)} videos)")
    return gsub


def build_frame2time(csv_path, gsub, data_dir, split, num_clips=32, n_per_clip=4):
    """Build frame2time_{split}.json (timestamp of each sampled clip)."""
    if gsub is None or not os.path.exists(csv_path):
        print(f"  [skip] frame2time_{split}.json")
        return None

    df = pd.read_csv(csv_path)

    def sample_clips(n_frames, n_clips, n_frames_per):
        pts = np.linspace(0, n_frames - 1, n_clips + 2, dtype=np.int32)[1:-1]
        return [max(0, min(n_frames - 1, int(p))) for p in pts]

    frame2time = {}
    for vid, info in gsub.items():
        fps = info.get("fps", 24.0)
        fc = int(info["duration"] * fps)
        vrows = df[df["video_id"] == vid]
        if not vrows.empty:
            fc = int(vrows["frame_count"].values[0])
        fids = sample_clips(fc, num_clips, n_per_clip)
        frame2time[vid] = [round(x / fps, 2) for x in fids]

    out = os.path.join(data_dir, f"frame2time_{split}.json")
    with open(out, "w", encoding="utf-8") as f:
        json.dump(frame2time, f, indent=2)
    print(f"  [ok] {out} ({len(frame2time)} videos)")
    return frame2time


def get_frames_by_timestamps(video_path, timestamps):
    """Grab the frames of a video at the given timestamps."""
    try:
        import cv2
        video = cv2.VideoCapture(video_path)
        if not video.isOpened():
            return []
        fps = video.get(cv2.CAP_PROP_FPS)
        frames = []
        for timestamp in timestamps:
            frame_index = int(timestamp * fps)
            frame_index = max(0, frame_index)
            video.set(cv2.CAP_PROP_POS_FRAMES, frame_index)
            ret, frame = video.read()
            if ret:
                frames.append(frame)
            else:
                frames.append(np.zeros((480, 640, 3), dtype=np.uint8))
        video.release()
        return frames
    except Exception:
        return []


def extract_frames_for_video(video_path, timestamps, out_dir):
    """Write the frames at the given timestamps to out_dir as 0.png ... 31.png."""
    import cv2
    frames = get_frames_by_timestamps(video_path, timestamps)
    if not frames:
        return False
    os.makedirs(out_dir, exist_ok=True)
    for i, frame in enumerate(frames):
        out_path = os.path.join(out_dir, f"{i}.png")
        cv2.imwrite(out_path, frame)
    return True


def extract_frames(data_dir, video_dir, splits, num_clips=32):
    """Extract frames for every video listed in frame2time_*.json into frames/{vid}/."""
    frames_dir = os.path.join(data_dir, "frames")
    os.makedirs(frames_dir, exist_ok=True)

    frame2time_all = {}
    for sp in splits:
        ft_path = os.path.join(data_dir, f"frame2time_{sp}.json")
        if os.path.exists(ft_path):
            with open(ft_path, "r", encoding="utf-8") as f:
                ft = json.load(f)
            frame2time_all.update(ft)

    if not frame2time_all:
        print("  [skip] no frame2time_*.json; generate the CSV/gsub/frame2time files first.")
        return

    total = len(frame2time_all)
    ok_cnt = 0
    for i, (vid, timestamps) in enumerate(frame2time_all.items()):
        vpath = os.path.join(video_dir, f"{vid}.mp4")
        out_dir = os.path.join(frames_dir, str(vid))
        if os.path.exists(vpath):
            if extract_frames_for_video(vpath, timestamps, out_dir):
                ok_cnt += 1
        if (i + 1) % 100 == 0 or i == total - 1:
            print(f"\r  [extract] {i + 1}/{total} ({ok_cnt} ok)", end="")
    print(f"\n  [ok] frames/ ({ok_cnt}/{total} videos)")


def main():
    ap = argparse.ArgumentParser(description="STAR → CSV, gsub, frame2time, frames")
    ap.add_argument("--data_dir", type=str, default="data/star")
    ap.add_argument("--video_dir", type=str, default=None)
    ap.add_argument("--splits", nargs="+", default=["train", "val", "test"])
    ap.add_argument("--extract_frames", action="store_true",
                    help="extract frames from the videos (needs --video_dir), writes frames/{vid}/0.png..31.png")
    ap.add_argument("--only_extract_frames", action="store_true",
                    help="only extract frames, reusing the existing frame2time_*.json")
    args = ap.parse_args()

    data_dir = os.path.abspath(args.data_dir)
    if not os.path.isdir(data_dir):
        print(f"error: {data_dir} does not exist")
        return

    seg_path = os.path.join(data_dir, "Video_Segments.csv")

    if not args.only_extract_frames:
        print("=== 1. STAR JSON -> CSV ===")
        for sp in args.splits:
            star_json_to_csv(data_dir, sp, args.video_dir)

        print("\n=== 2. gsub & frame2time ===")
        for sp in args.splits:
            csv_p = os.path.join(data_dir, f"{sp}.csv")
            gsub = build_gsub(csv_p, seg_path, args.video_dir, data_dir, sp)
            build_frame2time(csv_p, gsub, data_dir, sp)

    if args.extract_frames or args.only_extract_frames:
        if not args.video_dir or not os.path.isdir(args.video_dir):
            print("\n[warning] --extract_frames requires --video_dir (folder holding the videos)")
        else:
            print("\n=== 3. frame extraction ===")
            extract_frames(data_dir, os.path.abspath(args.video_dir), args.splits)

    print("\nDone. Extract the video features next, see tools/extract_star_feat.py")


if __name__ == "__main__":
    main()
