"""NIDAR AirMouse Final Mission score sheet (rulebook v2.2, Phase 4D)."""
from .gridmap import N, OPEN, WALL


def correct_cells(truth, report):
    """Cells whose four adjoining edges (wall or opening) are all mapped correctly."""
    ok = [[True] * N for _ in range(N)]
    for i in range(N):
        for j in range(N):
            for name, a, b in (('V', i, j), ('V', i + 1, j), ('H', i, j), ('H', i, j + 1)):
                if report[name][a][b] != (WALL if truth[name][a][b] else OPEN):
                    ok[i][j] = False
    return ok


def score(truth, report, gcs_ok, exited, seconds, contacts, landed_in_zone, breaches, crashed, completed,
          interventions=0):
    """Return {criterion: (marks, maximum, note)} plus the penalty list and total.

    completed: the whole arena was searched and the drone came back by itself.  A
    recalled or aborted flight earns neither the time bonus nor the safety marks.
    """
    tagged = [tuple(s['cell']) for s in report['survivors']]
    actual = [tuple(s['cell']) for s in truth['survivors']]
    hit = sum(c in tagged for c in actual)
    false = sum(c not in actual for c in tagged)
    ok = sum(map(sum, correct_cells(truth, report)))
    items = {
        'Survivor detection & localisation': (40 * hit, 40 * len(actual),
                                              f'{hit}/{len(actual)} in the correct 1 m cell, {false} false tags'),
        '2D grid mapping accuracy': (round(220 * ok / (N * N), 1), 220, f'{ok}/{N * N} cells correct'),
        'GCS / mission planner display': (50 if gcs_ok else 0, 50, 'map, pose, tags, progress and video live'),
        'Autonomous exit from designated point': (50 if exited else 0, 50, ''),
        'Fast completion bonus (< 15 min)': (25 if completed and seconds < 900 else 0, 25,
                                             f'{int(seconds) // 60}m{int(seconds) % 60:02d}s' if seconds >= 60
                                             else f'{seconds:.0f} s'),
        'Safe mission completion': (15 if completed and not contacts and not crashed else 0, 15,
                                    f'{contacts} wall / obstacle contacts'),
    }
    pen = []
    if not landed_in_zone:
        pen.append(('Landing outside the zone', -10))
    if breaches:
        pen.append((f'Geofence breach x{breaches}', -20 * breaches - (20 if breaches > 1 else 0)))
    if interventions:
        pen.append((f'Manual intervention x{interventions}', -50 * interventions))
    if crashed:
        pen.append(('Crash', -50))
    total = sum(v[0] for v in items.values()) + max(-150, sum(p[1] for p in pen))
    return {'items': items, 'penalties': pen, 'total': round(total, 1), 'maximum': sum(v[1] for v in items.values())}
