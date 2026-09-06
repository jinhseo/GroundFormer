#!/usr/bin/env bash
# Evaluate an NG+ (TempCLIP) baseline checkpoint on the NExT-GQA test split.
#
# Usage:   ./scripts/test_tempgqa.sh [GPU_ID] [CHECKPOINT] [METHOD] [SPLIT]
# Example: ./scripts/test_tempgqa.sh 0 checkpoints/tempgqa_NG+/best_model.pth NG+ test
set -e

GPU=${1:-0}
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
CKPT=${2:-"$ROOT/checkpoints/tempgqa_NG+/best_model.pth"}
METHOD=${3:-NG+}
SPLIT=${4:-test}
[[ "$CKPT" != /* ]] && CKPT="$ROOT/$CKPT"
SAVE_DIR="$(dirname "$CKPT")"

cd "$ROOT/code/TempGQA"

CUDA_VISIBLE_DEVICES=$GPU python main_dual.py \
  --dataset=nextgqa \
  --test=$SPLIT \
  --baseline="$METHOD" \
  --feat_type=CLIPL \
  --mc=5 \
  --batch_size_val=64 \
  --qmax_words=30 \
  --amax_words=38 \
  --max_feats=32 \
  --embd_dim=768 \
  --ff_dim=768 \
  --n_layers=2 \
  --dropout=0.3 \
  --lan=RoBERTa \
  --prop_num=1 \
  --vote=0 \
  --sigma=9 \
  --gamma=1.0 \
  --num_thread_reader=4 \
  --save_dir="$SAVE_DIR" \
  --pretrain_path="$CKPT"

echo "Evaluation done. Results: $SAVE_DIR/${SPLIT}-res.json, $SAVE_DIR/${SPLIT}_ground_*.json"
