"""Generate Tagalog call-out clips for bingo (public/audio/1.mp3 .. 75.mp3).

Usage (on a network that can reach Microsoft's speech service):
    pip install edge-tts
    python generate-audio.py                 # female voice (Blessica)
    python generate-audio.py --voice fil-PH-AngeloNeural
    python generate-audio.py --only 7 8 22   # regenerate specific numbers
    python generate-audio.py --force         # overwrite existing clips

Each clip says the letter, the Tagalog number, then the nickname if any.
"""
import argparse
import asyncio
import os
import sys

try:
    import edge_tts
except ImportError:
    sys.exit("edge-tts is not installed. Run: pip install edge-tts")

NICK = {1: 'Unat', 2: 'Cavite', 3: 'Kulot', 6: 'Seksi', 7: 'Palakol', 8: 'Otso Walo Eight',
        9: 'Bulag', 10: 'Dyeskopo', 11: 'Uhog', 13: 'Hudas', 14: 'Adik', 15: 'Sweldo',
        16: 'Sweet', 18: 'Debut', 21: 'Pilay', 22: 'Madreng nakaluhod', 23: 'Jordan',
        24: 'Kobe', 32: 'Tarantado', 33: 'Doble kulot', 38: 'Pumuputok, na mahina',
        43: 'Poultry', 44: 'Gamot', 45: 'Pumuputok, na malakas', 48: 'Muret', 50: 'Pera',
        54: 'Highway', 55: 'Sardinas', 56: 'Bumbay', 60: 'Buntis', 66: 'Siksik',
        69: 'Baliktaran', 70: 'Kalbo', 75: 'Matanda'}

UNITS = ['', 'isa', 'dalawa', 'tatlo', 'apat', 'lima', 'anim', 'pito', 'walo', 'siyam']
TEENS = {10: 'sampu', 11: 'labing-isa', 12: 'labindalawa', 13: 'labintatlo', 14: 'labing-apat',
         15: 'labinlima', 16: 'labing-anim', 17: 'labimpito', 18: 'labingwalo', 19: 'labinsiyam'}
TENS = {20: 'dalawampu', 30: 'tatlumpu', 40: 'apatnapu', 50: 'limampu', 60: 'animnapu', 70: 'pitumpu'}
LETTER_SOUND = ['Bee', 'Ay', 'En', 'Gee', 'Oh']  # B I N G O


def tagalog(n):
    if n < 10:
        return UNITS[n]
    if n < 20:
        return TEENS[n]
    tens, unit = n // 10 * 10, n % 10
    return TENS[tens] if unit == 0 else f"{TENS[tens]} at {UNITS[unit]}"


def phrase(n):
    letter = LETTER_SOUND[(n - 1) // 15]
    text = f"{letter}, {tagalog(n)}."
    if n in NICK:
        text += f" {NICK[n]}."
    return text


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--voice', default='fil-PH-BlessicaNeural')
    ap.add_argument('--rate', default='-5%', help='speech rate, e.g. -10%% or +0%%')
    ap.add_argument('--out', default=os.path.join('public', 'audio'))
    ap.add_argument('--only', type=int, nargs='*', help='only these numbers')
    ap.add_argument('--force', action='store_true')
    args = ap.parse_args()

    os.makedirs(args.out, exist_ok=True)
    numbers = args.only or range(1, 76)
    failed = []
    for n in numbers:
        path = os.path.join(args.out, f"{n}.mp3")
        if os.path.exists(path) and not args.force and not args.only:
            print(f"skip {n} (exists)")
            continue
        text = phrase(n)
        try:
            await edge_tts.Communicate(text, args.voice, rate=args.rate).save(path)
            print(f"ok   {n}: {text}")
        except Exception as e:  # network blocked, voice unavailable, etc.
            print(f"FAIL {n}: {e}")
            failed.append(n)
    if failed:
        sys.exit(f"Failed numbers: {failed}")
    print(f"Done. Clips are in {args.out}")


if __name__ == '__main__':
    asyncio.run(main())
