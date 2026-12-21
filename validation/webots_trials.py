"""Prepare disposable Webots layouts and summarize their console logs."""
import argparse
import json
import math
from pathlib import Path

LAYOUTS = {'original': (-5.74141, 3.87054), 'departure': (-4.05, 2.61),
           'approach': (2.15, -2.75)}
LOOP = '    while (robot.step(timeStep) != -1) {'
POSE = '      robot_pose = nav.get_real_pose();'
CONE = 'TrafficCone {\n  translation -5.74141 3.87054 0'
SAMPLE = """
      double[] conePosition = monitoredCone.getPosition();
      String terminal = trial.sample(robot.getTime() - start_time,
          robot_pose.getX(), robot_pose.getY(), conePosition[0], conePosition[1]);
      if (terminal != null) {
        nav.stop();
        System.out.println(terminal);
        break;
      }
"""


def replace_once(text, old, new):
    if text.count(old) != 1:
        raise ValueError('Unsupported source layout or version: ' + old)
    return text.replace(old, new, 1)


def prepare(source, output):
    folder = Path('controllers/MyLab5Controller')
    world = (source / 'worlds/bugworld23.wbt').read_text()
    names = ['MyLab5Controller.java', 'PioneerNav2.java', 'PioneerProxSensors1.java', 'Pose.java']
    common = {n: (source / folder / n).read_text() for n in names}
    common['Trial.java'] = Path(__file__).with_name('Trial.java').read_text()
    controller = common.pop(names[0])
    variants = {}
    for name, (cx, cy) in LAYOUTS.items():
        init = f"""
    com.cyberbotics.webots.controller.Node monitoredCone = robot.getFromDef("TRIAL_CONE");
    if (monitoredCone == null) throw new IllegalStateException("Missing TRIAL_CONE");
    Trial trial = new Trial("{name}", start[0], start[1], target[0], target[1], {cx}, {cy});
"""
        code = replace_once(controller, LOOP, init + LOOP)
        code = replace_once(code, POSE, POSE + SAMPLE)
        layout = replace_once(world, CONE, f'DEF TRIAL_CONE TrafficCone {{\n  translation {cx} {cy} 0')
        variants[name] = (layout, code)
    if output.resolve().is_relative_to(source.resolve()):
        raise ValueError('Choose a new output directory outside the source repository')
    output.mkdir(parents=True, exist_ok=False)
    for name, (layout, code) in variants.items():
        dest = output / name
        (dest / 'worlds').mkdir(parents=True)
        (dest / 'worlds' / 'trial.wbt').write_text(layout)
        (dest / folder).mkdir(parents=True)
        for filename, content in {**common, names[0]: code}.items():
            (dest / folder / filename).write_text(content)


def summarize(lines):
    records = {}
    for line in lines:
        _, marker, row = line.partition('NAV_TRIAL,')
        if not marker:
            continue
        name, status, t, path, error, shift = row.strip().split(',')
        if name not in LAYOUTS or name in records:
            raise ValueError('Unknown or repeated layout')
        t, path, error, shift = map(float, [t, path, error, shift])
        if t <= 0 or not all(math.isfinite(v) and v >= 0 for v in [t, path, error, shift]):
            raise ValueError('Invalid telemetry')
        expected = ('CONE_MOVED' if shift > .01 else 'REACHED' if t <= 240 and error < .05
                    else 'TIMEOUT' if t >= 240 else None)
        if status != expected:
            raise ValueError('Inconsistent termination status')
        records[name] = dict(status=status, seconds=t, sampled_path_m=path,
                             final_error_m=error, cone_shift_m=shift)
    missing = sorted(set(LAYOUTS) - records.keys())
    return dict(planned=len(LAYOUTS), terminal_records=records, missing=missing,
                recorded_goals=sum(r['status'] == 'REACHED' for r in records.values()),
                goal_fraction=None if missing else sum(r['status'] == 'REACHED'
                                                       for r in records.values()) / len(LAYOUTS))


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest='action', required=True)
    make = sub.add_parser('prepare')
    make.add_argument('source', type=Path)
    make.add_argument('output', type=Path)
    sub.add_parser('summarize').add_argument('log', type=Path)
    args = p.parse_args()
    if args.action == 'prepare':
        prepare(args.source, args.output)
    else:
        with args.log.open() as log:
            print(json.dumps(summarize(log), indent=2))
