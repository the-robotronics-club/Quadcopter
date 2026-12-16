#!/usr/bin/env python3
"""Fine-tune YOLOv8n-pose (one keypoint: torso) on images from make_dataset.py.

    python3 train_detector.py --data ~/airmouse_data/data.yaml --base yolov8n-pose.pt
The best weights are copied to ../models/survivor_pose.pt.
"""
import argparse
import os
import shutil

from ultralytics import YOLO


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--data', required=True)
    p.add_argument('--base', default='yolov8n-pose.pt')
    p.add_argument('--epochs', type=int, default=40)
    p.add_argument('--batch', type=int, default=16)
    p.add_argument('--project', default='runs')
    o = p.parse_args()
    m = YOLO(o.base)
    m.train(data=o.data, epochs=o.epochs, imgsz=640, batch=o.batch, project=os.path.abspath(o.project), name='survivor',
            exist_ok=True, degrees=5, hsv_v=0.5, hsv_s=0.5, scale=0.4, mosaic=0.6, close_mosaic=8, workers=6, plots=False,
            verbose=False)
    r = m.val(data=o.data, plots=False, verbose=False)
    print(f'box mAP50 {r.box.map50:.3f}  precision {r.box.mp:.3f}  recall {r.box.mr:.3f}  torso mAP50 {r.pose.map50:.3f}')
    dst = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'models', 'survivor_pose.pt')
    shutil.copy(os.path.join(os.path.abspath(o.project), 'survivor', 'weights', 'best.pt'), dst)


if __name__ == '__main__':
    main()
