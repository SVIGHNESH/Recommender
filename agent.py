#!/usr/bin/env python3
import re
import sys
import shutil
from recommender import DataCleaner, Recommender

BRAND = "\033[1;38;5;45mTravelBot\033[0m"
RESET = "\033[0m"
BOLD = "\033[1m"
DIM = "\033[2m"
GREEN = "\033[38;5;42m"
YELLOW = "\033[38;5;221m"
BLUE = "\033[38;5;45m"
MAGENTA = "\033[38;5;206m"
CYAN = "\033[38;5;87m"
GRAY = "\033[38;5;245m"


def c(text, color=None):
    if color:
        return f"{color}{text}{RESET}"
    return text


def bar(value, width=18):
    filled = int(value * width)
    return '\u2588' * filled + '\u2591' * (width - filled)


def fmt_pct(v):
    return f"{v:.0%}"


def fmt_dollar(v):
    if v >= 1000:
        return f"${v:,.0f}"
    return f"${v:.2f}"


class TravelAgent:
    def __init__(self, recommender):
        self.rec = recommender
        self.destinations = recommender.list_destinations()
        self.dest_set = {d.lower() for d in self.destinations}
        self.welcome_shown = False

    def run(self):
        term_width = shutil.get_terminal_size().columns
        print()
        print(c("\u250c" + "\u2500" * min(term_width - 2, 58) + "\u2510", CYAN))
        msg = "  Welcome to TravelBot \u2708\ufe0f  "
        print(c(f"\u2502{msg:^{min(term_width - 2, 58)}}\u2502", CYAN))
        msg = "  Your AI travel recommendation assistant  "
        print(c(f"\u2502{msg:^{min(term_width - 2, 58)}}\u2502", CYAN))
        msg = "  Ask me about destinations, stats, or recommendations!  "
        print(c(f"\u2502{msg:^{min(term_width - 2, 58)}}\u2502", CYAN))
        print(c("\u2514" + "\u2500" * min(term_width - 2, 58) + "\u2518", CYAN))
        print(f"\n  {DIM}Try: \"show stats\", \"list destinations\", \"tell me about Bali\", \"recommend similar to Paris\"{RESET}")
        print(f"  {DIM}Type /help for all commands, /quit to exit.{RESET}")
        print()

        while True:
            try:
                user_input = input(f"{c('\u25b6', GREEN)} {BOLD}You{RESET}: ").strip()
            except (EOFError, KeyboardInterrupt):
                print()
                self._say("safe travels! \u2708\ufe0f", style='bye')
                break

            if not user_input:
                continue

            response = self._handle(user_input)
            print(response)
            print()

    def _handle(self, text):
        text_stripped = text.strip()

        if text_stripped in ('/quit', '/exit', 'exit', 'quit', 'bye', 'goodbye'):
            return self._say("safe travels! \u2708\ufe0f", style='bye')

        if text_stripped == '/help':
            return self._help()

        if text_stripped in ('/clear', '/cls'):
            print('\033[2J\033[H', end='')
            return ''

        greetings = {'hi', 'hello', 'hey', 'heya', 'howdy', 'sup', 'yo', 'hola'}
        if text_stripped.lower().rstrip('?!.') in greetings:
            return self._say(
                "hey there! \u270b  I can help you explore travel destinations. "
                "Try asking for **stats**, **list destinations**, **info about a place**, or **recommendations**!",
                style='greeting'
            )

        if text_stripped.lower() in ('thanks', 'thank you', 'ty', 'thx'):
            return self._say("you're welcome! happy to help \ud83d\ude0a")

        return self._process_query(text_stripped)

    def _process_query(self, text):
        low = text.lower()

        stats_keywords = ['stats', 'overview', 'summary', 'statistics', 'how many',
                          'male', 'female', 'gender', 'breakdown', 'overall',
                          'average budget', 'avg budget', 'avg cost', 'total trips',
                          'demographic', 'count', 'report']
        if any(kw in low for kw in stats_keywords) and not self._has_dest(low):
            stats = self.rec.overall_stats()
            return self._format_stats_response(stats, text)

        list_keywords = ['list', 'destinations', 'places', 'cities', 'where can i go',
                         'available', 'show all', 'all destinations', 'what are',
                         'options', 'choices', 'show me']
        if any(kw in low for kw in list_keywords) and not self._has_dest(low):
            return self._format_list_response(text)

        extracted_dest = self._extract_destination(text)
        if extracted_dest:
            dest = extracted_dest

            rec_keywords = ['recommend', 'similar', 'like', 'suggest', 'what else',
                            'comparable', 'alternatives', 'other', 'instead']
            is_recommend = any(kw in low for kw in rec_keywords)

            info_keywords = ['tell me about', 'info', 'about', 'details', 'describe',
                             'what is', 'show me', 'profile', 'overview of']
            is_info = any(kw in low for kw in info_keywords) or not is_recommend

            both = is_recommend and (is_info or not any(kw in low for kw in info_keywords + ['']))

            if is_recommend:
                return self._format_recommend_response(dest, text)
            else:
                return self._format_info_response(dest, text)

        dest_from_list = self._match_destination_from_list(low)
        if dest_from_list:
            info_keywords_2 = ['tell me about', 'info', 'about', 'details', 'describe',
                               'what is', 'show me']
            if any(kw in low for kw in info_keywords_2):
                return self._format_info_response(dest_from_list, text)

        return self._say(
            "hmm, I didn't quite catch that. Try asking something like:\n"
            f"  {DIM}\u2022 \"show stats\"\u2500 overview of the dataset{RESET}\n"
            f"  {DIM}\u2022 \"list destinations\"\u2500 all available places{RESET}\n"
            f"  {DIM}\u2022 \"tell me about Bali\"\u2500 destination profile{RESET}\n"
            f"  {DIM}\u2022 \"recommend similar to Paris\"\u2500 top matches{RESET}",
            style='thinking'
        )

    def _has_dest(self, low):
        return any(d in low for d in self.dest_set)

    def _extract_destination(self, text):
        for dest in sorted(self.destinations, key=len, reverse=True):
            if dest.lower() in text.lower():
                return dest
        return None

    def _match_destination_from_list(self, low):
        for dest in self.destinations:
            dl = dest.lower()
            if dl in low or low in dl:
                return dest
        return None

    def _format_stats_response(self, stats, query):
        lines = []
        lines.append(self._say("here's the full dataset breakdown:", style='thinking'))

        total = stats['total_trips']
        lines.append(f"\n  {BOLD}\u2022 Total Trips{RESET}          {total}")
        lines.append(f"  {BOLD}\u2022 Unique Destinations{RESET}    {stats['unique_destinations']}")
        lines.append(f"  {BOLD}\u2022 Average Total Budget{RESET}   {c(fmt_dollar(stats['avg_total_budget']), YELLOW)}")
        lines.append(f"  {BOLD}\u2022 Average Trip Duration{RESET}  {stats['avg_duration']} days")
        lines.append(f"  {BOLD}\u2022 Average Traveler Age{RESET}   {stats['avg_age']} years")

        lines.append(f"\n  {c('\u25b6', MAGENTA)} {BOLD}Gender Distribution{RESET}")
        for gender, count in stats['gender_counts'].items():
            pct = count / total * 100
            lines.append(f"    {gender:12s}  {bar(pct/100)}  {count:3d} ({pct:.0f}%)")

        lines.append(f"\n  {c('\u25b6', MAGENTA)} {BOLD}Top Destinations{RESET}")
        for dest, count in list(stats['top_destinations'].items())[:5]:
            pct = count / total * 100
            lines.append(f"    {dest:20s}  {bar(pct/100, 12)}  {count} trips")

        lines.append(f"\n  {c('\u25b6', MAGENTA)} {BOLD}Accommodation{RESET}")
        for acc, count in sorted(stats['accommodation_counts'].items(), key=lambda x: -x[1]):
            pct = count / total * 100
            lines.append(f"    {acc:20s}  {bar(pct/100, 12)}  {count}")

        lines.append(f"\n  {c('\u25b6', MAGENTA)} {BOLD}Transportation{RESET}")
        for trans, count in sorted(stats['transportation_counts'].items(), key=lambda x: -x[1]):
            pct = count / total * 100
            lines.append(f"    {trans:20s}  {bar(pct/100, 12)}  {count}")

        lines.append(f"\n  {DIM}  Want to know more about a specific destination? Ask me!{RESET}")
        return '\n'.join(lines)

    def _format_list_response(self, query):
        lines = []
        lines.append(self._say(f"I have data on {c(len(self.destinations), YELLOW)} destinations:", style='thinking'))

        cols = 3
        per_col = (len(self.destinations) + cols - 1) // cols
        grid = []
        for i in range(per_col):
            row = []
            for j in range(cols):
                idx = i + j * per_col
                if idx < len(self.destinations):
                    row.append(f"  {c('\u2022', CYAN)} {self.destinations[idx]:18s}")
            if row:
                grid.append(''.join(row))
        lines.extend(grid)

        lines.append(f"\n  {DIM}Try \"tell me about [destination]\" or \"recommend similar to [destination]\"{RESET}")
        return '\n'.join(lines)

    def _format_info_response(self, dest, query):
        info, error = self.rec.destination_info(dest)
        if error:
            return self._say(error, style='error')

        lines = []
        lines.append(self._say(f"here's what I know about {c(dest, YELLOW)}:", style='thinking'))
        lines.append(f"\n  {c('\u2501' * 40, GRAY)}")
        lines.append(f"  {BOLD}{dest}{RESET}")
        lines.append(f"  {c('\u2501' * 40, GRAY)}")
        lines.append(f"  {BOLD}Total trips:{RESET}        {info['total_trips']}")
        lines.append(f"  {BOLD}Avg total budget:{RESET}   {c(fmt_dollar(info['avg_total_cost']), YELLOW)}")
        lines.append(f"  {BOLD}Avg accommodation:{RESET}  {fmt_dollar(info['avg_accommodation_cost'])}")
        lines.append(f"  {BOLD}Avg transport:{RESET}      {fmt_dollar(info['avg_transportation_cost'])}")
        lines.append(f"  {BOLD}Avg duration:{RESET}       {info['avg_duration']} days")
        lines.append(f"  {BOLD}Avg traveler age:{RESET}   {info['avg_age']}")
        m_ratio = info['gender_male_ratio']
        lines.append(f"  {BOLD}Gender split:{RESET}       {c('\u2642', BLUE)} {m_ratio:.0%}  {c('\u2640', MAGENTA)} {1-m_ratio:.0%}")

        if info['accommodation_breakdown']:
            lines.append(f"\n  {BOLD}Accommodation preferences:{RESET}")
            for name, ratio in sorted(info['accommodation_breakdown'].items(), key=lambda x: -x[1]):
                if ratio > 0.05:
                    lines.append(f"    {name:20s} {bar(ratio)} {ratio:.0%}")

        if info['transport_breakdown']:
            lines.append(f"\n  {BOLD}Transportation preferences:{RESET}")
            for name, ratio in sorted(info['transport_breakdown'].items(), key=lambda x: -x[1]):
                if ratio > 0.05:
                    lines.append(f"    {name:20s} {bar(ratio)} {ratio:.0%}")

        lines.append(f"\n  {c('\u25b6', MAGENTA)} {BOLD}Similar destinations:{RESET}")
        results, _ = self.rec.recommend(dest, top_n=5)
        if results:
            for r in results:
                sim_score = r['similarity']
                cost_str = fmt_dollar(r['avg_total_cost'])
                lines.append(
                    f"    {c(r['destination'], CYAN):20s}  "
                    f"{c(f'sim: {sim_score:.2f}', GRAY)}  "
                    f"\u2022 {c(cost_str, YELLOW)} avg  "
                    f"\u2022 {r['avg_duration']:.0f} days  "
                    f"\u2022 {r['common_accommodation']}"
                )

        return '\n'.join(lines)

    def _format_recommend_response(self, dest, query):
        results, error = self.rec.recommend(dest, top_n=5)
        if error:
            return self._say(error, style='error')

        lines = []
        lines.append(self._say(
            f"if you like {c(dest, YELLOW)}, you might also enjoy these {c(len(results), YELLOW)} destinations:",
            style='thinking'
        ))

        lines.append(f"\n  {c('\u2501' * 45, GRAY)}")
        for i, r in enumerate(results, 1):
            sim = r['similarity']
            lines.append(f"  {BOLD}{i}. {r['destination']}{RESET}")
            lines.append(f"     {c(f'similarity: {sim:.3f}', GRAY)}")
            lines.append(f"     \u2022 Avg cost: {c(fmt_dollar(r['avg_total_cost']), YELLOW)}  "
                         f"\u2022 {r['avg_duration']:.0f} days  "
                         f"\u2022 {r['total_trips']} trips")
            lines.append(f"     \u2022 Typically stays in {r['common_accommodation']} and travels by {r['common_transport']}")
            if i < len(results):
                lines.append(f"  {c('\u2500' * 45, GRAY)}")

        return '\n'.join(lines)

    def _help(self):
        lines = []
        lines.append(c(f"\n  {'=' * 45}", CYAN))
        lines.append(c(f"  {BOLD}Available Commands{RESET}", CYAN))
        lines.append(c(f"  {'=' * 45}", CYAN))
        lines.append(f"\n  {c('\u25b6', GREEN)} {BOLD}General{RESET}")
        lines.append(f"    hi / hello                  {DIM}greeting{RESET}")
        lines.append(f"    bye / quit / /quit          {DIM}exit{RESET}")
        lines.append(f"    /clear                      {DIM}clear screen{RESET}")
        lines.append(f"\n  {c('\u25b6', GREEN)} {BOLD}Information{RESET}")
        lines.append(f"    show stats / overview       {DIM}dataset statistics{RESET}")
        lines.append(f"    list destinations / places  {DIM}all available destinations{RESET}")
        lines.append(f"    tell me about [dest]        {DIM}destination profile{RESET}")
        lines.append(f"    info [dest] / details [dest]{DIM}destination profile{RESET}")
        lines.append(f"\n  {c('\u25b6', GREEN)} {BOLD}Recommendations{RESET}")
        lines.append(f"    recommend [dest]            {DIM}top 5 similar destinations{RESET}")
        lines.append(f"    similar to [dest]           {DIM}top 5 similar destinations{RESET}")
        lines.append(f"    what else is like [dest]    {DIM}top 5 similar destinations{RESET}")
        lines.append(f"\n  {DIM}  Examples:{RESET}")
        lines.append(f"    {DIM}\"show stats\"{RESET}")
        lines.append(f"    {DIM}\"list destinations\"{RESET}")
        lines.append(f"    {DIM}\"tell me about Tokyo\"{RESET}")
        lines.append(f"    {DIM}\"recommend similar to Bali\"{RESET}")
        lines.append(f"    {DIM}\"how many female travelers?\"{RESET}")
        lines.append(f"    {DIM}\"what's the average budget?\"{RESET}")
        return '\n'.join(lines)

    def _say(self, message, style='normal'):
        if style == 'thinking':
            prefix = c(f"{BRAND}: ", BLUE)
        elif style == 'error':
            prefix = c(f"{BRAND}: ", YELLOW)
        elif style == 'bye':
            prefix = c(f"{BRAND}: ", MAGENTA)
        elif style == 'greeting':
            prefix = c(f"{BRAND}: ", GREEN)
        else:
            prefix = c(f"{BRAND}: ", CYAN)
        return f"{prefix}{message}"


def main():
    import argparse
    parser = argparse.ArgumentParser(description='TravelBot - Interactive Travel Recommender')
    parser.add_argument('dataset', help='Path to dataset.csv')
    args = parser.parse_args()

    print(f"{DIM}Loading data...{RESET}", end=' ', flush=True)
    cleaner = DataCleaner(args.dataset)
    cleaner.load().clean()
    df = cleaner.get_cleaned_data()
    print(f"{c('\u2713', GREEN)} ({len(df)} trips)")

    print(f"{DIM}Building model...{RESET}", end=' ', flush=True)
    recommender = Recommender(df)
    recommender.fit()
    print(f"{c('\u2713', GREEN)} ({len(recommender.list_destinations())} destinations)")

    agent = TravelAgent(recommender)
    agent.run()


if __name__ == '__main__':
    main()
