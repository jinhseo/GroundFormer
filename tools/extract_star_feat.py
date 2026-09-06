# NExT-GQA/extract_star_feat.py

from PIL import Image
import torch
import clip

import os
import os.path as osp
import argparse
import numpy as np
import pandas as pd
import h5py

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data_dir", required=True)
    ap.add_argument("--model_type", default="CLIPL", choices=["CLIP", "CLIPL"])
    ap.add_argument("--splits", nargs="+", default=["train", "val", "test"])
    args = ap.parse_args()

    data_dir = osp.abspath(args.data_dir)
    frame_dir = osp.join(data_dir, "frames")
    out_dir = osp.join(data_dir, "video_feature", args.model_type)
    os.makedirs(out_dir, exist_ok=True)

    model, preprocess = clip.load("ViT-L/14" if args.model_type=="CLIPL" else "ViT-B/32", device="cuda")
    feat_dim = 768 if args.model_type=="CLIPL" else 512

    for split in args.splits:
        csv_path = osp.join(data_dir, f"{split}.csv")
        if not osp.exists(csv_path): continue
        df = pd.read_csv(csv_path)
        vids = list(df["video_id"].astype(str).unique())
        out_path = osp.join(out_dir, f"{args.model_type}_I_{split}.h5")
        with h5py.File(out_path, "w") as fp:
            vid_dset = fp.create_dataset("vid", (len(vids),), dtype=h5py.special_dtype(vlen=str))
            feat_dset = fp.create_dataset(f"{args.model_type}_I", (len(vids), 32, feat_dim), dtype=np.float32)
            for i, vid in enumerate(vids):
                vfd = osp.join(frame_dir, str(vid))
                imgs = [Image.open(osp.join(vfd, f"{j}.png")).convert("RGB") for j in range(32)]
                tensors = torch.stack([preprocess(img) for img in imgs]).cuda()
                #feat_dset[i] = model.encode_image(tensors).cpu().numpy().astype(np.float32)
                feat_dset[i] = model.encode_image(tensors).detach().cpu().numpy().astype(np.float32)
                vid_dset[i] = str(vid)
        print(f"[ok] {out_path}")

if __name__ == "__main__":
    main()
