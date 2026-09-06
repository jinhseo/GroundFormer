#!/usr/bin/env bash
# Train the NG+ (TempCLIP) baseline on NExT-GQA and evaluate it on the test split.
#
# Usage:   ./scripts/train_tempgqa.sh [GPU_ID] [METHOD] [SAVE_DIR]
#   METHOD: NG+ (Gaussian mask, default) | NG | posthoc
# Example: ./scripts/train_tempgqa.sh 0 NG+ checkpoints/tempgqa
set -e

GPU=${1:-0}
METHOD=${2:-NG+}
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
SAVE_DIR=${3:-"$ROOT/checkpoints/tempgqa_${METHOD}"}
[[ "$SAVE_DIR" != /* ]] && SAVE_DIR="$ROOT/$SAVE_DIR"
mkdir -p "$SAVE_DIR"

cd "$ROOT/code/TempGQA"

CUDA_VISIBLE_DEVICES=$GPU python main_dual.py \
  --dataset=nextgqa \
  --test=train \
  --baseline="$METHOD" \
  --feat_type=CLIPL \
  --mc=5 \
  --epochs=20 \
  --lr=5e-5 \
  --batch_size=64 \
  --batch_size_val=64 \
  --qmax_words=30 \
  --amax_words=38 \
  --max_feats=32 \
  --embd_dim=768 \
  --ff_dim=768 \
  --n_layers=2 \
  --dropout=0.3 \
  --seed=1 \
  --lan=RoBERTa \
  --prop_num=1 \
  --sigma=9 \
  --gamma=1.0 \
  --div_loss=1 \
  --num_thread_reader=4 \
  --save_dir="$SAVE_DIR"

echo "Training done. Best model: $SAVE_DIR/best_model.pth"
