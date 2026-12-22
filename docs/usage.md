# Usage

Setup, training and evaluation of GroundFormer on NExT-GQA and STAR.

## Environment

```bash
conda create -n groundformer python=3.8
conda activate groundformer
pip install -r requirements.txt
```

The reported models were trained with `torch==1.8.1` / `transformers==4.17.0`; the code has also
been verified to run unchanged on `torch==2.5.1` / `transformers==4.57`.

## Data

Create a `data/` folder **next to** this repository, so your workspace looks like:

```
workspace/
├── data/                        # features and STAR annotations (not in git)
│   ├── nextgqa/CLIPL/CLIPL_I_{train,val,test}.h5
│   ├── pretrain_models/transformers/     # HuggingFace cache (optional)
│   └── star/
│       ├── {train,val,test}.csv
│       ├── gsub_{val,test}.json          # temporal grounding annotations
│       ├── frame2time_{train,val,test}.json
│       └── video_feature/CLIPL/CLIPL_I_{train,val,test}.h5
└── GroundFormer/                # this repository
    ├── datasets/nextgqa/        # NExT-GQA QA + grounding annotations (in git)
    ├── code/GroundFormer/       # our model
    ├── code/TempGQA/            # NG+ / TempCLIP baseline
    └── scripts/
```

**NExT-GQA.** The QA annotations (`train/val/test.csv`, `gsub_*.json`, `frame2time_*.json`) ship in
`datasets/nextgqa/`. Download the CLIP-L
[video features](https://drive.google.com/file/d/101W4r6ibXJE2IOr6MINbNIMC3MFiN-us/view?usp=sharing)
(or the [raw videos](https://drive.google.com/file/d/1jTcRCrVHS66ckOUfWRb-rXdzJ52XAWQH/view))
of [NExT-GQA](https://github.com/doc-doc/NExT-GQA) into `data/nextgqa/CLIPL/`. To extract the
features yourself, decode each video at 6fps and run:

```bash
cd code/GroundFormer
python tools/extract_feat_vid.py --model_type CLIPL --mode test \
  --data_dir ../../../data/nextgqa --frame_dir /path/to/frames
```

**STAR.** See [star.md](star.md) for converting the raw STAR release into the layout above.

## Training

```bash
./scripts/train_nextgqa.sh 0                 # NExT-GQA, ~30 min/epoch on a TITAN RTX
./scripts/train_star.sh    0                 # STAR
./scripts/train_tempgqa.sh 0 NG+             # NG+ (TempCLIP) baseline on NExT-GQA
```

Each script trains, keeps the checkpoint with the best validation accuracy, and then evaluates it
(NExT-GQA on `test`, STAR on `val` — the STAR test answers are not public). Checkpoints and logs go
to `checkpoints/<name>/`.

## Evaluation

```bash
./scripts/test_nextgqa.sh 0 checkpoints/nextgqa/best_model.pth
./scripts/test_star.sh    0 checkpoints/star/best_model.pth
./scripts/test_tempgqa.sh 0 checkpoints/tempgqa_NG+/best_model.pth NG+
```

This reports Acc@QA, Acc@GQA, mIoP and mIoU, overall and per question type. QA accuracy on the full
split (including the non-grounded questions) is available separately:

```bash
cd code/GroundFormer && python eval_next.py --dir <save_dir> --split test
```

Reference numbers of the released configuration:

| Dataset (split) | Acc@QA | Acc@GQA | mIoP | IoP@0.5 | mIoU | IoU@0.5 |
|---|---|---|---|---|---|---|
| NExT-GQA (test) | 61.7 | 19.8 | 30.4 | 30.1 | 16.7 | 12.7 |
| STAR (val)      | 61.3 | 29.8 | 46.2 | 47.2 | 21.2 | 14.9 |

These are measured by running the scripts above against the checkpoints shipped with this release. They
track the numbers in the paper closely but are not bit-identical: the paper's tables reflect a specific
training checkpoint/epoch, while `best_model.pth` here is whatever the training script's own
model-selection criterion saved, which can land on a slightly different epoch run-to-run.

## Configuration notes

Two settings differ between the two datasets and are exposed as flags, defaulted per dataset to the
reported configuration:

| Flag | NExT-GQA | STAR | Meaning |
|---|---|---|---|
| `--qtype_label` | `dataset` (8 types) | `wh` (10 types) | supervision of the question-type head. STAR has no comparable type annotation, so the wh-word of the question is used. |
| `--token_router` | `none` | `gate` | how the communication tokens are pooled: uniform average, or a gate conditioned on the type token. |

Other useful flags: `--baseline dual` (two-pass model, default), `--vg_loss 1` (required by the
question pass), `--eval_split`, `--star_data_dir`.

## Acknowledgement

The code base builds on [NExT-GQA](https://github.com/doc-doc/NExT-GQA) (`code/TempGQA` is its
TempCLIP baseline). Please also cite that work when you use this repository.

## Citation

```
@inproceedings{seo2026groundformer,
  title={What You Ask is What You Ground: Bridging Question Intent to Temporal Evidence for Grounded VideoQA},
  author={Seo, Jinhwan and Han, Kyubeom and Lee, Jumin and Noh, Junhyug and Yoon, Sung-Eui},
  booktitle={European Conference on Computer Vision (ECCV)},
  year={2026}
}
```
