#!/usr/bin/env bash
# Evaluate a GroundFormer checkpoint on the STAR val split.
# (STAR test answers are not public; --test=test would report meaningless accuracy.)
#
# Usage:   ./scripts/test_star.sh [GPU_ID] [CHECKPOINT] [STAR_DIR]
# Example: ./scripts/test_star.sh 0 checkpoints/star/best_model.pth ../data/star
set -e

GPU=${1:-0}
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
CKPT=${2:-"$ROOT/checkpoints/star/best_model.pth"}
STAR_DIR=${3:-"$ROOT/../data/star"}
[[ "$CKPT" != /* ]] && CKPT="$ROOT/$CKPT"
SAVE_DIR="$(dirname "$CKPT")"

cd "$ROOT/code/GroundFormer"

CUDA_VISIBLE_DEVICES=$GPU python main_dual.py \
  --dataset=star \
  --star_data_dir="$STAR_DIR" \
  --test=val \
  --baseline=dual \
  --feat_type=CLIPL \
  --mc=4 \
  --batch_size_val=64 \
  --qmax_words=30 \
  --amax_words=38 \
  --max_feats=32 \
  --embd_dim=768 \
  --ff_dim=768 \
  --n_layers=2 \
  --dropout=0.0 \
  --lan=RoBERTa \
  --sigma=9 \
  --num_thread_reader=4 \
  --save_dir="$SAVE_DIR" \
  --pretrain_path="$CKPT"

echo "Evaluation done. Results: $SAVE_DIR/val-res.json, $SAVE_DIR/val_ground_ada.json"
