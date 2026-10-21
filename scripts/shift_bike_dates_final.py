#!/usr/bin/env python3
"""Shift Endomondo bike records per-user to latest year 2026, drop future rides.

Only preview by default. --apply creates a NEW sibling folder; originals untouched.
Shift each user's entire date history by the same integer year offset so their
latest workout year becomes 2026. Drop whole workouts for invalid calendar dates
(e.g. leap Feb 29 into a non-leap year) or timestamps after cutoff (UTC).
"""
import argparse
import csv
import gzip
import json
import shutil
import sys
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

FILES = ('all_bike_workouts.csv', 'bike_users_summary.csv',
         'all_bike_full_records.jsonl.gz', 'export_report.json')


def uid(row):
    x = row.get('user_id', row.get('userId'))
    if x is None or str(x).strip() == '':
        raise ValueError('缺少 user_id/userId')
    return str(x).strip()


def ride_id(row):
    x = row.get('workout_id', row.get('id'))
    if x is None or str(x).strip() == '':
        raise ValueError('缺少 workout_id/id')
    return str(x).strip()


def replace_year_safe(dt, years):
    try:
        return dt.replace(year=dt.year + years)
    except ValueError:
        raise


def shifted_iso(s, years):
    if s is None or str(s).strip() == '':
        return s
    s = str(s)
    return replace_year_safe(date.fromisoformat(s[:10]), years).isoformat() + s[10:]


def shifted_ts(t, years):
    if isinstance(t, bool) or not isinstance(t, (int, float)) or abs(t) > 1e11:
        raise ValueError(f'非法 Unix 秒时间戳：{t!r}')
    old = datetime.fromtimestamp(t, tz=timezone.utc)
    new = replace_year_safe(old, years)
    return t + (new - old).total_seconds()


def inspect_csv(src, target_year, cutoff):
    latest = {}
    rows = {}
    with (src / FILES[0]).open(encoding='utf-8-sig', newline='') as f:
        reader = csv.DictReader(f)
        if not {'user_id', 'workout_id', 'date', 'start_utc'} <= set(reader.fieldnames or []):
            raise ValueError('all_bike_workouts.csv 缺少必需字段')
        fields = reader.fieldnames
        for r in reader:
            u = uid(r)
            d = date.fromisoformat(r['date'][:10])
            latest[u] = max(latest.get(u, d), d)
            k = (u, ride_id(r))
            if k in rows:
                raise ValueError(f'重复骑行键 {k}')
            rows[k] = r
    if not latest:
        raise ValueError('没有骑行数据')
    offsets = {u: target_year - d.year for u, d in latest.items()}
    future = set()
    invalid_date = set()
    for k, r in rows.items():
        try:
            newdate = date.fromisoformat(shifted_iso(r['date'], offsets[k[0]])[:10])
            # CSV start time must also remain a valid calendar date.
            shifted_iso(r['start_utc'], offsets[k[0]])
        except ValueError:
            invalid_date.add(k)
            continue
        if newdate > cutoff:
            future.add(k)
    return fields, rows, offsets, latest, future, invalid_date


def write_raw(src, dst, rows, offsets, future, invalid_date, cutoff):
    kept = set()
    dropped_raw_future = set()
    dropped_raw_invalid = set()
    point_count = 0
    cutoff_end = datetime.combine(cutoff + timedelta(days=1), datetime.min.time(), tzinfo=timezone.utc).timestamp()
    seen = set()
    with gzip.open(src / FILES[2], 'rt', encoding='utf-8') as fin, \
         gzip.open(dst / FILES[2], 'wt', encoding='utf-8', compresslevel=6) as fout:
        for idx, line in enumerate(fin, 1):
            rec = json.loads(line)
            k = (uid(rec), ride_id(rec))
            if k not in rows or k in seen:
                raise ValueError(f'完整轨迹中存在多余或重复的骑行：{k}')
            seen.add(k)
            if k in future or k in invalid_date:
                continue
            timestamps = rec.get('timestamp')
            if not isinstance(timestamps, list) or not timestamps:
                raise ValueError(f'骑行 {k} 缺失 timestamp')
            years = offsets[k[0]]
            try:
                shifted = [shifted_ts(v, years) for v in timestamps]
            except ValueError:
                dropped_raw_invalid.add(k)
                continue
            # If a source workout has an anomalous far-future point, discard the
            # full workout so *no future point* leaks into the demo dataset.
            if any(t >= cutoff_end for t in shifted):
                dropped_raw_future.add(k)
                continue
            rec['timestamp'] = shifted
            for field in ('date', 'start_utc', 'end_utc', 'start_date', 'end_date'):
                if field in rec:
                    rec[field] = shifted_iso(rec[field], years)
            fout.write(json.dumps(rec, ensure_ascii=False, separators=(',', ':')) + '\n')
            kept.add(k)
            point_count += len(shifted)
            if idx % 10000 == 0:
                print(f'  完整轨迹已扫描 {idx:,} 条...', flush=True)
    if seen != set(rows):
        raise ValueError(f'CSV 与 JSONL 键集合不一致：缺少 {len(set(rows) - seen)} 条')
    return kept, dropped_raw_future, dropped_raw_invalid, point_count


def write_csv_and_summary(src, dst, fields, rows, offsets, kept):
    per_user = {}
    with (dst / FILES[0]).open('w', encoding='utf-8-sig', newline='') as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for k, r in rows.items():
            if k not in kept:
                continue
            r = dict(r)
            for field in ('date', 'start_utc', 'end_utc', 'start_date', 'end_date'):
                if field in r:
                    r[field] = shifted_iso(r[field], offsets[k[0]])
            w.writerow(r)
            d = date.fromisoformat(r['date'][:10])
            p = per_user.setdefault(k[0], [d, d, 0])
            p[0], p[1], p[2] = min(p[0], d), max(p[1], d), p[2] + 1
    with (src / FILES[1]).open(encoding='utf-8-sig', newline='') as fin, \
         (dst / FILES[1]).open('w', encoding='utf-8-sig', newline='') as fout:
        rd = csv.DictReader(fin)
        wr = csv.DictWriter(fout, fieldnames=rd.fieldnames)
        wr.writeheader()
        seen_users = set()
        for r in rd:
            u = uid(r)
            if u in seen_users:
                raise ValueError(f'用户汇总重复：{u}')
            seen_users.add(u)
            if u not in per_user:
                continue
            first, last, count = per_user[u]
            r['bike_workout_count'] = str(count)
            r['first_date'] = first.isoformat()
            r['last_date'] = last.isoformat()
            wr.writerow(r)
        if seen_users != set(offsets):
            raise ValueError('用户汇总与骑行 CSV 用户集合不一致')
    return per_user


def main():
    ap = argparse.ArgumentParser(description='每用户最新骑行移到2026年，删除超过演示截止日的骑行（默认预览）')
    ap.add_argument('--dir', type=Path, required=True, help='原始 output_bike 目录')
    ap.add_argument('--out', type=Path, help='结果目录，默认原目录名加 _shifted_cutoff')
    ap.add_argument('--cutoff', type=date.fromisoformat, default=date(2026, 10, 22))
    ap.add_argument('--apply', action='store_true')
    args = ap.parse_args()
    src = args.dir.expanduser().resolve()
    dst = (args.out or (src.parent / (src.name + '_shifted_cutoff'))).expanduser().resolve()
    if src == dst or src in dst.parents or dst.exists():
        ap.error('输出目录不能覆盖原目录、位于原目录内或已经存在')
    for name in FILES:
        if not (src / name).is_file():
            ap.error(f'找不到 {src / name}')
    fields, rows, offsets, latest, future, invalid_date = inspect_csv(src, args.cutoff.year, args.cutoff)
    print(f'原目录：{src}\n输出目录：{dst}\n演示截止日：{args.cutoff}')
    print(f'原始记录：{len(rows):,}；用户：{len(offsets):,}')
    print(f'平移后日期无效、预定删除：{len(invalid_date):,} 条')
    print(f'平移后开始日期晚于截止日、预定删除：{len(future):,} 条')
    print('规则：每用户最新骑行所在年整体平移至2026；无效日期和未来整条骑行删除；原始文件不修改。')
    for u in sorted(offsets)[:6]:
        try:
            latest_target = replace_year_safe(latest[u], offsets[u]).isoformat()
        except ValueError:
            latest_target = '无效日期，将删除该条'
        print(f'  {u}: 原最新 {latest[u]} -> {latest_target}，平移 {offsets[u]:+d} 年')
    if not args.apply:
        print('预览完成。执行时加 --apply；完整轨迹里异常未来时间点会另外删除整条骑行。')
        return
    dst.mkdir(parents=True)
    try:
        kept, raw_future, raw_invalid, points = write_raw(src, dst, rows, offsets, future, invalid_date, args.cutoff)
        per_user = write_csv_and_summary(src, dst, fields, rows, offsets, kept)
        with (src / FILES[3]).open(encoding='utf-8') as f:
            report = json.load(f)
        detail = {
            'mode': 'per_user_integer_year_shift_then_drop_future_workouts',
            'demo_cutoff_inclusive_utc': args.cutoff.isoformat(),
            'input_workouts': len(rows), 'output_workouts': len(kept),
            'deleted_invalid_calendar_date': len(invalid_date),
            'deleted_invalid_raw_point_date': len(raw_invalid),
            'deleted_future_start_date': len(future),
            'deleted_future_raw_timestamp': len(raw_future),
            'output_users': len(per_user), 'output_timestamp_points': points,
            'offset_years_by_user': offsets,
            'note': '全部日期为演示数据平移。遇到 2 月 29 日在非闰年无效则整条删除，不改成 2 月 28 日。原导出报告统计属于源数据，不保证对筛选后数据适用。'
        }
        report['demo_date_shift_and_filter'] = {k:v for k,v in detail.items() if k != 'offset_years_by_user'}
        with (dst / FILES[3]).open('w', encoding='utf-8') as f:
            json.dump(report, f, ensure_ascii=False, indent=2)
        with (dst / 'date_shift_manifest.json').open('w', encoding='utf-8') as f:
            json.dump(detail, f, ensure_ascii=False, indent=2)
        print(f'完成：保留 {len(kept):,} 条，删除 {len(rows)-len(kept):,} 条；保留用户 {len(per_user):,}。输出 {dst}')
    except Exception:
        shutil.rmtree(dst)
        raise

if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, KeyError, json.JSONDecodeError) as ex:
        print(f'错误：{ex}', file=sys.stderr)
        sys.exit(1)
