#!/usr/bin/env python3
import argparse
import json
import sys
from recommender import DataCleaner, Recommender


def cmd_list(args, recommender):
    destinations = recommender.list_destinations()
    print(f"\nAvailable destinations ({len(destinations)}):")
    for d in destinations:
        print(f"  \u2022 {d}")
    print()


def cmd_stats(args, recommender):
    stats = recommender.overall_stats()
    if args.json:
        print(json.dumps(stats, indent=2))
        return

    print(f"\n{'='*55}")
    print(f"  Dataset Overview")
    print(f"{'='*55}")
    print(f"  Total trips:           {stats['total_trips']}")
    print(f"  Unique destinations:   {stats['unique_destinations']}")
    print(f"  Avg total budget:      ${stats['avg_total_budget']:.2f}")
    print(f"  Avg trip duration:     {stats['avg_duration']:.1f} days")
    print(f"  Avg traveler age:      {stats['avg_age']:.1f}")
    print()
    print(f"  Gender Distribution:")
    for gender, count in stats['gender_counts'].items():
        pct = count / stats['total_trips'] * 100
        print(f"    {gender:12s} {count:3d} ({pct:.0f}%)")
    print()
    print(f"  Top Destinations:")
    for dest, count in list(stats['top_destinations'].items())[:10]:
        print(f"    {dest:20s} {count} trips")
    print()
    print(f"  Accommodation Breakdown:")
    for acc, count in sorted(stats['accommodation_counts'].items(), key=lambda x: -x[1]):
        print(f"    {acc:20s} {count:3d}")
    print()
    print(f"  Transportation Breakdown:")
    for trans, count in sorted(stats['transportation_counts'].items(), key=lambda x: -x[1]):
        print(f"    {trans:20s} {count:3d}")
    print()


def cmd_info(args, recommender):
    info, error = recommender.destination_info(args.destination)
    if error:
        print(error)
        return

    if args.json:
        print(json.dumps(info, indent=2))
        return

    print(f"\n{'='*55}")
    print(f"  Destination: {info['destination']}")
    print(f"{'='*55}")
    print(f"  Total trips:          {info['total_trips']}")
    print(f"  Avg total budget:     ${info['avg_total_cost']:.2f}")
    print(f"  Avg accommodation:    ${info['avg_accommodation_cost']:.2f}")
    print(f"  Avg transportation:   ${info['avg_transportation_cost']:.2f}")
    print(f"  Avg trip duration:    {info['avg_duration']:.1f} days")
    print(f"  Avg traveler age:     {info['avg_age']:.1f}")
    print(f"  Gender ratio (M/F):   {info['gender_male_ratio']:.0%} / {1-info['gender_male_ratio']:.0%}")
    print()
    print(f"  Accommodation Preferences:")
    for name, ratio in sorted(info['accommodation_breakdown'].items(), key=lambda x: -x[1]):
        bar = '\u2588' * int(ratio * 20) + '\u2591' * (20 - int(ratio * 20))
        print(f"    {name:20s} {bar} {ratio:.0%}")
    print()
    print(f"  Transportation Preferences:")
    for name, ratio in sorted(info['transport_breakdown'].items(), key=lambda x: -x[1]):
        bar = '\u2588' * int(ratio * 20) + '\u2591' * (20 - int(ratio * 20))
        print(f"    {name:20s} {bar} {ratio:.0%}")

    print(f"\n  Similar Destinations:")
    results, _ = recommender.recommend(args.destination, top_n=5)
    if results:
        for r in results:
            print(f"    {r['destination']:20s} "
                  f"(sim: {r['similarity']:.2f})  "
                  f"\u2022 ${r['avg_total_cost']:.0f} avg  "
                  f"\u2022 {r['avg_duration']:.0f} days  "
                  f"\u2022 {r['common_accommodation']}")
    print()


def cmd_recommend(args, recommender):
    results, error = recommender.recommend(args.destination, top_n=args.top)
    if error:
        print(error)
        return

    if args.json:
        print(json.dumps(results, indent=2))
        return

    print(f"\n  Top {len(results)} destinations similar to \"{args.destination}\":")
    print(f"  {'─'*55}")
    for i, r in enumerate(results, 1):
        print(f"  {i}. {r['destination']}")
        print(f"     Similarity:       {r['similarity']:.3f}")
        print(f"     Avg total cost:   ${r['avg_total_cost']:.2f}")
        print(f"     Avg duration:     {r['avg_duration']:.0f} days")
        print(f"     Total trips:      {r['total_trips']}")
        print(f"     Typical:          {r['common_accommodation']} + {r['common_transport']}")
        print()


def build_recommender(filepath, quiet=False):
    if not quiet:
        print("Loading and cleaning data...", end=' ', flush=True)
    cleaner = DataCleaner(filepath)
    cleaner.load().clean()
    df = cleaner.get_cleaned_data()
    if not quiet:
        print(f"\u2713 ({len(df)} trips)")

    if not quiet:
        print("Building recommendation model...", end=' ', flush=True)
    recommender = Recommender(df)
    recommender.fit()
    if not quiet:
        print("\u2713")

    return recommender


def main():
    parser = argparse.ArgumentParser(
        description='Travel Destination Recommender',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            'Examples:\n'
            '  python cli.py dataset.csv stats --json\n'
            '  python cli.py dataset.csv list\n'
            '  python cli.py dataset.csv info "Bali"\n'
            '  python cli.py dataset.csv recommend "Paris" --top 5\n'
        )
    )
    parser.add_argument('dataset', help='Path to dataset.csv')

    subparsers = parser.add_subparsers(dest='command', required=True)

    p_list = subparsers.add_parser('list', help='List all destinations')

    p_stats = subparsers.add_parser('stats', help='Show overall dataset statistics')
    p_stats.add_argument('--json', action='store_true', help='Output as JSON')

    p_info = subparsers.add_parser('info', help='Show detailed profile for a destination')
    p_info.add_argument('destination', help='Destination name')
    p_info.add_argument('--json', action='store_true', help='Output as JSON')

    p_rec = subparsers.add_parser('recommend', help='Get destination recommendations')
    p_rec.add_argument('destination', help='Destination to base recommendations on')
    p_rec.add_argument('--top', type=int, default=5, help='Number of recommendations (default: 5)')
    p_rec.add_argument('--json', action='store_true', help='Output as JSON')

    args = parser.parse_args()

    recommender = build_recommender(args.dataset, quiet=getattr(args, 'json', False))

    if args.command == 'list':
        cmd_list(args, recommender)
    elif args.command == 'stats':
        cmd_stats(args, recommender)
    elif args.command == 'info':
        cmd_info(args, recommender)
    elif args.command == 'recommend':
        cmd_recommend(args, recommender)


if __name__ == '__main__':
    main()
