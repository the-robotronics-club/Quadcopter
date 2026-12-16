#!/usr/bin/env python3
"""Merge the recordings of one run into a single 1080p video.

    ros2 run airmouse_mission compose_video ~/airmouse_runs/seed_1 --speed 4

All recordings have 15 frames per simulated second and a .start file with the
index of their first frame, so they are aligned exactly on simulated time.
"""
import argparse
import json
import os
import subprocess
import tempfile

from PIL import Image, ImageDraw, ImageFont

FPS = 15
FONT = '/usr/share/fonts/truetype/dejavu/DejaVuSans%s.ttf'
# name: (label, x, y, width, height)
LAYOUT = {
    'rviz_gcs': ('RViz ground control station', 0, 60, 1300, 1020),
    'chase': ('Ignition Gazebo: chase view', 1300, 60, 620, 350),
    'overhead': ('Ignition Gazebo: arena from above (spectators only)', 1300, 410, 620, 670),
}


def font(size, bold=True):
    return ImageFont.truetype(FONT % ('-Bold' if bold else ''), size)


def background(title, speed, path):
    im = Image.new('RGB', (1920, 1080), (14, 17, 22))
    d = ImageDraw.Draw(im)
    d.text((20, 14), title, font=font(26), fill=(235, 238, 242))
    d.text((1900, 18), f'{speed:g}x speed' if speed != 1 else 'real time', font=font(22), fill=(255, 190, 60), anchor='ra')
    im.save(path)


def labels(names, path):
    im = Image.new('RGBA', (1920, 1080), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    for n in names:
        if n == 'rviz_gcs':
            continue                         # its window is self-explanatory
        text, x, y, w, _ = LAYOUT[n]
        tw = d.textlength(text, font=font(15))
        d.rectangle((x + 6, y + 6, x + 18 + tw, y + 30), fill=(0, 0, 0, 170))
        d.text((x + 12, y + 9), text, font=font(15), fill=(255, 255, 255, 255))
    im.save(path)


def score_card(r, title, path):
    im = Image.new('RGB', (1920, 1080), (14, 17, 22))
    d = ImageDraw.Draw(im)
    d.text((960, 90), title, font=font(44), fill='white', anchor='mm')
    d.text((960, 155), f'{r["phase"]}: {r["reason"]}', font=font(28, False), fill=(170, 180, 190), anchor='mm')
    y = 240
    for name, (got, most, note) in r['items'].items():
        ok = got >= most - 1e-6
        d.text((330, y), name, font=font(28), fill='white')
        d.text((1590, y), f'{got:g} / {most:g}', font=font(28), fill=(102, 187, 106) if ok else (239, 108, 80), anchor='ra')
        d.text((330, y + 38), note, font=font(20, False), fill=(150, 160, 170))
        y += 92
    for p in r['penalties']:
        d.text((330, y), f'Penalty: {p[0]}', font=font(26), fill=(239, 83, 80))
        d.text((1590, y), f'{p[1]:g}', font=font(26), fill=(239, 83, 80), anchor='ra')
        y += 46
    d.line((330, y, 1590, y), fill=(90, 100, 110), width=2)
    d.text((330, y + 16), 'Simulated score, NIDAR rulebook sheet', font=font(34), fill='white')
    d.text((1590, y + 16), f'{r["total"]:g} / {r["maximum"]:g}', font=font(34), fill=(255, 210, 60), anchor='ra')
    im.save(path)


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument('run')
    a.add_argument('--speed', type=float, default=1.0)
    a.add_argument('--title')
    a.add_argument('--crf', type=int, default=25)
    a.add_argument('--out')
    a = a.parse_args()
    run = os.path.abspath(os.path.expanduser(a.run))
    with open(os.path.join(run, 'result.json')) as f:
        result = json.load(f)
    title = a.title or f'NIDAR AirMouse: autonomous mission, arena seed {result["seed"]}'
    out = a.out or os.path.join(run, 'mission.mp4')

    names = [n for n in LAYOUT if os.path.exists(os.path.join(run, n + '.mp4'))]
    if not names:
        raise SystemExit(f'no recordings in {run}; launch with record:=true')
    start = {}
    for n in names:
        with open(os.path.join(run, n + '.mp4.start')) as f:
            start[n] = int(f.read())
    first = max(start.values())
    with tempfile.TemporaryDirectory() as tmp:
        bg, lb, card = (os.path.join(tmp, n + '.png') for n in ('bg', 'labels', 'card'))
        background(title, a.speed, bg)
        labels(names, lb)
        score_card(result, title, card)
        cmd = ['ffmpeg', '-y', '-loglevel', 'error', '-loop', '1', '-r', str(FPS), '-i', bg]
        for n in names:
            cmd += ['-i', os.path.join(run, n + '.mp4')]
        cmd += ['-loop', '1', '-r', str(FPS), '-i', lb, '-loop', '1', '-r', '30', '-t', '8', '-i', card]
        graph, last = [], '0:v'
        for k, n in enumerate(names, 1):
            _, x, y, w, h = LAYOUT[n]
            graph.append(f'[{k}:v]trim=start_frame={first - start[n]},setpts=N/{FPS}/TB,'
                         f'scale={w}:{h}:force_original_aspect_ratio=decrease:force_divisible_by=2,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2:color=0x0e1116[s{k}]')
            graph.append(f'[{last}][s{k}]overlay={x}:{y}:shortest=1[o{k}]')
            last = f'o{k}'
        k = len(names) + 1
        graph.append(f'[{last}][{k}:v]overlay=0:0:shortest=1,setpts=PTS/{a.speed},fps=30,format=yuv420p,setsar=1[m]')
        graph.append(f'[{k + 1}:v]format=yuv420p,setsar=1[c]')
        graph.append('[m][c]concat=n=2:v=1[v]')
        cmd += ['-filter_complex', ';'.join(graph), '-map', '[v]', '-c:v', 'libx264', '-preset', 'medium',
                '-crf', str(a.crf), '-movflags', '+faststart', out]
        subprocess.run(cmd, check=True)
    print(out)


if __name__ == '__main__':
    main()
