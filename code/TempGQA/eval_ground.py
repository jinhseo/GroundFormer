import numpy as np
import os.path as osp
from util import load_file, save_to
import os
import argparse
import logging

# C = Causal, T = Temporal, D = Descriptive
# CW=Causal Why, CH=Causal How | TC=Temporal When, TP=Temporal Past, TN=Temporal Bef&Aft | DC=Descriptive Count, DL=Descriptive Location, DO=Descriptive Other
map_name = {'CW': 'Causal_Why', 'CH': 'Causal_How', 'TN': 'Temporal_BefAft', 'TC': 'Temporal_When', 'TP': 'Temporal_Past',
            'DC': 'Descriptive_Count', 'DL': 'Descriptive_Location', 'DO': 'Descriptive_Other',
            'C': 'Acc_Causal', 'T': 'Acc_Temporal', 'D': 'Acc_Descriptive'}

def get_tIoU(loc, span):

    if span[0] == span[-1]:
        if loc[0] <= span[0] and span[0] <= loc[1]:
            return 0, 1
        else:
            return 0, 0

    span_u =  (min(loc[0], span[0]), max(loc[-1], span[-1]))
    span_i = (max(loc[0], span[0]), min(loc[-1], span[-1]))
    dis_i = (span_i[1] - span_i[0])

    if span_u[-1] > span_u[0]:
        IoU = dis_i / (span_u[-1] - span_u[0])
    else:
        IoU = 0.0
    if span[-1] > span[0]:
        IoP = dis_i / (span[-1] - span[0])
    else:
        IoP = 0.0

    return IoU, IoP


def eval_ground(gt_ground, pred_ground, pred_qa=None, subset=None, gs=False):
    mIoU, mIoP = 0, 0
    cnt, cqt = 0, 0
    cqa = 0  # Acc&QA: QA correct regardless of grounding
    crt3, crt5 = 0, 0
    crtp3, crtp5 = 0, 0
    for vid, anno in gt_ground.items():
        for qid, locs in anno['location'].items():
            if not (f'{vid}_{qid}' in pred_ground):
                continue
            if subset != None:
                if not (f'{vid}_{qid}' in subset):
                    continue
            kid = f'{vid}_{qid}'
            if pred_qa and pred_qa[kid]['answer'] == pred_qa[kid]['prediction']:
                cqa += 1

            max_tIoU, max_tIoP = 0, 0
            for loc in locs:
                span = pred_ground[f'{vid}_{qid}']
                if gs: span = np.round(np.asarray(span)*anno['duration'], 1)
                tIoU, tIoP = get_tIoU(loc, span)
                if tIoU > max_tIoU:
                    max_tIoU = tIoU
                if tIoP > max_tIoP:
                    max_tIoP = tIoP
            if max_tIoP >= 0.3:
                crtp3 += 1
                if max_tIoP >= 0.5:
                    crtp5 += 1
                    if pred_qa and pred_qa[kid]['answer'] == pred_qa[kid]['prediction']:
                        cqt += 1

            if max_tIoU >= 0.3:
                crt3 += 1
                if max_tIoU >= 0.5:
                    crt5 += 1

            cnt += 1
            mIoU += max_tIoU
            mIoP += max_tIoP

    mIoU = mIoU / cnt * 100
    mIoP = mIoP / cnt * 100
    acc_qa = cqa * 1.0 / cnt * 100 if pred_qa else 0.0
    acc_gqa = cqt * 1.0 / cnt * 100 if pred_qa else 0.0
    logging.info('Acc&QA Acc&GQA mIoP TIoP@0.3 TIoP@0.5 mIoU TIoU@0.3 TIoU@0.5')
    logging.info('{:.1f}\t{:.1f}\t{:.1f}\t{:.1f}\t{:.1f}\t{:.1f}\t{:.1f}\t{:.1f}'.format(
        acc_qa, acc_gqa, mIoP, crtp3*1.0/cnt*100, crtp5*1.0/cnt*100,
        mIoU, crt3*1.0/cnt*100, crt5*1.0/cnt*100))


def eval_ground_by_type(gt_ground, pred_ground, pred_qa, sample_list, subset=None, gs=False):
    group = {'CW':[], 'CH':[], 'TN':[], 'TC':[], 'TP':[], 'DC':[], 'DL':[], 'DO':[]}
    for idx, row in sample_list.iterrows():
        vid, qid = str(row['video_id']), str(row['qid'])
        qtype = str(row['type'])
        if qtype in group and vid in gt_ground and qid in gt_ground[vid]['location']:
            group[qtype].append(f'{vid}_{qid}')

    group_acc_qa = {'CW': 0, 'CH': 0, 'TN': 0, 'TC': 0, 'TP': 0, 'DC': 0, 'DL': 0, 'DO': 0}
    group_acc_gqa = {'CW': 0, 'CH': 0, 'TN': 0, 'TC': 0, 'TP': 0, 'DC': 0, 'DL': 0, 'DO': 0}
    group_cnt = {'CW': 0, 'CH': 0, 'TN': 0, 'TC': 0, 'TP': 0, 'DC': 0, 'DL': 0, 'DO': 0}
    group_mIoU = {'CW': 0, 'CH': 0, 'TN': 0, 'TC': 0, 'TP': 0, 'DC': 0, 'DL': 0, 'DO': 0}
    group_mIoP = {'CW': 0, 'CH': 0, 'TN': 0, 'TC': 0, 'TP': 0, 'DC': 0, 'DL': 0, 'DO': 0}
    group_IoU3 = {'CW': 0, 'CH': 0, 'TN': 0, 'TC': 0, 'TP': 0, 'DC': 0, 'DL': 0, 'DO': 0}
    group_IoU5 = {'CW': 0, 'CH': 0, 'TN': 0, 'TC': 0, 'TP': 0, 'DC': 0, 'DL': 0, 'DO': 0}
    group_IoP3 = {'CW': 0, 'CH': 0, 'TN': 0, 'TC': 0, 'TP': 0, 'DC': 0, 'DL': 0, 'DO': 0}
    group_IoP5 = {'CW': 0, 'CH': 0, 'TN': 0, 'TC': 0, 'TP': 0, 'DC': 0, 'DL': 0, 'DO': 0}

    overall_acc_qa = {'C':0, 'T':0, 'D':0}
    overall_acc_gqa = {'C':0, 'T':0, 'D':0}
    overall_cnt = {'C':0, 'T':0, 'D':0}
    overall_mIoU = {'C':0, 'T':0, 'D':0}
    overall_mIoP = {'C':0, 'T':0, 'D':0}
    overall_IoP3 = {'C':0, 'T':0, 'D':0}
    overall_IoP5 = {'C':0, 'T':0, 'D':0}
    overall_IoU3 = {'C':0, 'T':0, 'D':0}
    overall_IoU5 = {'C':0, 'T':0, 'D':0}

    for qtype, qns_ids in group.items():
        cnt = 0
        acc_qa_cnt = 0
        acc_gqa_cnt = 0
        total_IoU = 0
        total_IoP = 0
        IoU3_cnt = 0
        IoU5_cnt = 0
        IoP3_cnt = 0
        IoP5_cnt = 0

        for qid in qns_ids:
            if not (qid in pred_ground):
                continue
            if subset != None and not (qid in subset):
                continue

            if pred_qa and pred_qa[qid]['answer'] == pred_qa[qid]['prediction']:
                acc_qa_cnt += 1

            max_tIoU, max_tIoP = 0, 0
            vid, qid_num = qid.split('_')
            for loc in gt_ground[vid]['location'][qid_num]:
                span = pred_ground[qid]
                if gs: span = np.round(np.asarray(span)*gt_ground[vid]['duration'], 1)
                tIoU, tIoP = get_tIoU(loc, span)
                max_tIoU = max(max_tIoU, tIoU)
                max_tIoP = max(max_tIoP, tIoP)

            if max_tIoP >= 0.5 and pred_qa and pred_qa[qid]['answer'] == pred_qa[qid]['prediction']:
                acc_gqa_cnt += 1

            total_IoU += max_tIoU
            total_IoP += max_tIoP
            if max_tIoU >= 0.3: IoU3_cnt += 1
            if max_tIoU >= 0.5: IoU5_cnt += 1
            if max_tIoP >= 0.3: IoP3_cnt += 1
            if max_tIoP >= 0.5: IoP5_cnt += 1

            cnt += 1

        if cnt > 0:
            group_cnt[qtype] = cnt
            group_acc_qa[qtype] = acc_qa_cnt
            group_acc_gqa[qtype] = acc_gqa_cnt
            group_mIoU[qtype] = total_IoU / cnt * 100
            group_mIoP[qtype] = total_IoP / cnt * 100
            group_IoU3[qtype] = IoU3_cnt / cnt * 100
            group_IoU5[qtype] = IoU5_cnt / cnt * 100
            group_IoP3[qtype] = IoP3_cnt / cnt * 100
            group_IoP5[qtype] = IoP5_cnt / cnt * 100

            cat = qtype[0]
            overall_acc_qa[cat] += acc_qa_cnt
            overall_acc_gqa[cat] += acc_gqa_cnt
            overall_cnt[cat] += cnt
            overall_mIoU[cat] += total_IoU
            overall_mIoP[cat] += total_IoP
            overall_IoP3[cat] += IoP3_cnt
            overall_IoP5[cat] += IoP5_cnt
            overall_IoU3[cat] += IoU3_cnt
            overall_IoU5[cat] += IoU5_cnt

    logging.info('\n=== Question Type-wise Performance ===')
    logging.info('Type\tCnt\tAcc&QA\tAcc&GQA\tmIoP\tTIoP@0.3\tTIoP@0.5\tmIoU\tTIoU@0.3\tTIoU@0.5')
    for qtype in ['CW', 'CH', 'TN', 'TC', 'TP', 'DC', 'DL', 'DO']:
        cnt = group_cnt.get(qtype, 0)
        if cnt == 0:
            logging.info(f'{map_name.get(qtype, qtype)}\t0\tN/A\tN/A\tN/A\tN/A\tN/A\tN/A\tN/A\tN/A')
        else:
            logging.info(f'{map_name.get(qtype, qtype)}\t{cnt}\t'
                  f'{group_acc_qa[qtype]*100.0/cnt:.1f}\t{group_acc_gqa[qtype]*100.0/cnt:.1f}\t'
                  f'{group_mIoP[qtype]:.1f}\t{group_IoP3[qtype]:.1f}\t{group_IoP5[qtype]:.1f}\t'
                  f'{group_mIoU[qtype]:.1f}\t{group_IoU3[qtype]:.1f}\t{group_IoU5[qtype]:.1f}')

    logging.info('\n=== Category-wise Performance ===')
    logging.info('Category\tCnt\tAcc&QA\tAcc&GQA\tmIoP\tTIoP@0.3\tTIoP@0.5\tmIoU\tTIoU@0.3\tTIoU@0.5')
    for qtype in ['C', 'T', 'D']:
        cnt = overall_cnt.get(qtype, 0)
        if cnt == 0:
            logging.info(f'{map_name.get(qtype, qtype)}\t0\tN/A\tN/A\tN/A\tN/A\tN/A\tN/A\tN/A\tN/A')
        else:
            logging.info(f'{map_name.get(qtype, qtype)}\t{cnt}\t'
                  f'{overall_acc_qa[qtype]*100.0/cnt:.1f}\t{overall_acc_gqa[qtype]*100.0/cnt:.1f}\t'
                  f'{overall_mIoP[qtype]*100.0/cnt:.1f}\t'
                  f'{overall_IoP3[qtype]*100.0/cnt:.1f}\t{overall_IoP5[qtype]*100.0/cnt:.1f}\t'
                  f'{overall_mIoU[qtype]*100.0/cnt:.1f}\t'
                  f'{overall_IoU3[qtype]*100.0/cnt:.1f}\t{overall_IoU5[qtype]*100.0/cnt:.1f}')


def combine(pred1, pred2, gt):
    """
    pred1: ground segment by gaussian mask
    pred2: ground segment by post-hoc attention
    gt: to get NExT-GQA subset
    """
    def _cb_seg(seg1, seg2, way='uni'):
        if way == 'uni':
            ts = [seg1[0], seg1[1], seg2[0], seg2[1]]
            ts = sorted(ts)
            new_seg = [ts[0], ts[-1]]
        elif way == 'itsc':
            start = seg1[0] if seg1[0] > seg2[0] else seg2[0]
            end = seg1[1] if seg1[1] < seg2[1] else seg2[1]
            if not (start <= end):
                new_seg = seg2.tolist()
            else:
                new_seg = [start, end]
        return new_seg

    cb_ground = {}
    for vqid, seg in pred1.items():
        vid, qid = vqid.split('_')
        if not (vid in gt and qid in gt[vid]['location']):
            continue
        duration = gt[vid]['duration']
        seg = np.round(np.asarray(seg)*duration, 1)
        seg_att = np.asarray(pred2[vqid])
        new_seg  = _cb_seg(seg, seg_att, way='itsc')
        cb_ground[vqid] = new_seg

    return cb_ground


def main(res_dir, filename, gs=False, data_dir=None):
    if data_dir is None:
        data_dir = '../../datasets/nextgqa/'
    dset = filename.split('_')[0]

    sample_list_file = osp.join(data_dir, f'{dset}.csv')
    sample_list = load_file(sample_list_file)

    gt_file = osp.join(data_dir, f'gsub_{dset}.json')
    pred_file = osp.join(res_dir, filename)
    qa_file = osp.join(res_dir, f'{dset}-res.json')
    gt_ground = load_file(gt_file)
    pred_ground = load_file(pred_file)
    pred_qa = load_file(qa_file)

    logging.info(f'Evaluating {filename}')
    eval_ground(gt_ground, pred_ground, pred_qa, subset=None, gs=gs)
    eval_ground_by_type(gt_ground, pred_ground, pred_qa, sample_list, subset=None, gs=gs)

    if 1:
        logging.info('=============post-hoc ground==============')
        pred_file = osp.join(res_dir, f'{dset}_ground_ada.json')
        pred_ground_att = load_file(pred_file)
        eval_ground(gt_ground, pred_ground_att, pred_qa, gs=False)
        eval_ground_by_type(gt_ground, pred_ground_att, pred_qa, sample_list, subset=None, gs=False)

        logging.info('=======Gaussian mask only======')
        gaussian_only_file = osp.join(res_dir, f'{dset}_ground_gaussian_only.json')
        eval_ground(gt_ground, pred_ground, pred_qa, gs=True)
        eval_ground_by_type(gt_ground, pred_ground, pred_qa, sample_list, subset=None, gs=True)
        gaussian_ground_time = {}
        for vqid, seg in pred_ground.items():
            vid, qid = vqid.split('_')
            if vid in gt_ground and qid in gt_ground[vid]['location']:
                duration = gt_ground[vid]['duration']
                seg_time = np.round(np.asarray(seg) * duration, 1).tolist()
                gaussian_ground_time[vqid] = seg_time
        save_to(gaussian_only_file, gaussian_ground_time)

        logging.info('=======merge post-hoc and gauss mask======')
        cb_ground = combine(pred_ground, pred_ground_att, gt_ground)
        cb_ground_file = osp.join(res_dir, f'{dset}_ground_cb.json')
        eval_ground(gt_ground, cb_ground, pred_qa, gs=False)
        eval_ground_by_type(gt_ground, cb_ground, pred_qa, sample_list, subset=None, gs=False)
        save_to(cb_ground_file, cb_ground)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--dir", type=str)
    parser.add_argument("--folder", type=str)
    parser.add_argument("--data_dir", type=str, default=None)
    args = parser.parse_args()

    dir = args.dir
    filename = args.folder
    res_dir = os.path.join(args.dir, args.folder)
    filename = 'test_ground_gs.json'
    main(res_dir, filename, gs=True, data_dir=args.data_dir)
