# STAR data preparation

The STAR annotations and features live together under one folder (`../data/star` by default,
override with `--star_data_dir`), because STAR needs its own CSV/grounding files that are generated
from the raw release rather than shipped with this repository.

Target layout:

```
data/star/
├── train.csv  val.csv  test.csv            # video_id, frame_count, width, height,
│                                           # question, answer, qid, type, a0..a3
├── gsub_{train,val,test}.json              # per video: duration, fps, per-question segments
├── frame2time_{train,val,test}.json        # timestamp (sec) of each of the 32 sampled clips
├── frames/{vid}/0.png ... 31.png           # sampled frames (input of the feature extractor)
└── video_feature/CLIPL/CLIPL_I_{train,val,test}.h5
```

## 1. Download the raw STAR release

From the [STAR benchmark](https://bobbywu.com/STAR/): `STAR_train.json`, `STAR_val.json`,
`STAR_test.json`, `Video_Segments.csv`, and the Charades videos (`Charades_v1_480/`).
Put the json/csv files directly into `data/star/`.

## 2. Convert annotations and extract frames

```bash
python tools/prepare_star_data.py \
  --data_dir ../data/star \
  --video_dir /path/to/Charades_v1_480 \
  --extract_frames
```

This writes `{split}.csv`, `gsub_{split}.json`, `frame2time_{split}.json` and
`frames/{vid}/0.png ... 31.png` (32 clip-centre frames per video, matching `frame2time`).

## 3. Extract CLIP features

```bash
python tools/extract_star_feat.py --data_dir ../data/star --model_type CLIPL
```

Produces `video_feature/CLIPL/CLIPL_I_{train,val,test}.h5` with datasets `vid` and `CLIPL_I`
of shape `(N, 32, 768)`.

The frames must be the ones written in step 2: the grounding evaluation maps frame indices to
seconds through `frame2time_{split}.json`, so features extracted with a different sampling would be
misaligned with the timestamps. (`code/GroundFormer/tools/extract_feat_vid.py` uses the NExT-QA
6fps-decoded-frame convention instead and is not interchangeable here.)

## 4. Train / evaluate

```bash
./scripts/train_star.sh 0 checkpoints/star ../data/star
./scripts/test_star.sh  0 checkpoints/star/best_model.pth ../data/star
```

## Notes

- **STAR has 4 answer candidates** (`--mc=4`); the code sets this automatically for `--dataset=star`.
- **The STAR test answers are not public.** `test.csv` has an empty `answer` column, so accuracy on
  that split is meaningless; val is the reported split and the default of `--eval_split`.
- The `type` column of the CSV holds the STAR template id (`T1`, `T2`, ...). The four question types
  (interaction / sequence / prediction / feasibility) are taken from the `qid` prefix
  (`Interaction_T1_1` → interaction) during evaluation.
