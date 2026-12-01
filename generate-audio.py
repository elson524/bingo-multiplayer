"""Generate Tagalog call-out clips for bingo (public/audio/1.mp3 .. 75.mp3).

Two engines (both need internet access to the provider):

  Google (gTTS, Google Translate voice, no API key):
    pip install gTTS
    python generate-audio.py --engine google

  Microsoft (edge-tts, fil-PH Neural voices, no API key):
    pip install edge-tts
    python generate-audio.py --engine edge
    python generate-audio.py --engine edge --voice fil-PH-AngeloNeural

Other options:
    --only 7 8 22   regenerate specific numbers
    --force         overwrite existing clips
    --slow          (google) slower speech

Each clip says the letter, the Tagalog number, then the nickname if any.
"""

import argparse
import asyncio
import os
import sys

NICK = {1: 'Unat',2: 'Cavite',3: 'Kulot',4: 'anak ng tinapa',5: 'anak ng pitong kuba',6: 'Seven',7: 'Palakol',8: 'Otso Walo Eight',9: 'Bulag',10: 'Dyeskopo',11: 'Uhog',12: 'Kalampagin',13: 'Hudas',14: 'Adik',15: 'Sweldo',16: 'Sweet',17: 'Shoot shoot',18: 'Debut',19: 'Manonoisy',20: 'Regodon',21: 'Pilay',22: 'Madreng nakaluhod',23: 'Jordan',24: 'Kobe',25: 'Jerome, paki ensure ha',26: 'Achoo achoo choo',27: 'Escalate',28: 'Kunting tumbling na lang',29: 'Nasa atin ang bola',30: 'Ligwak ganern',31: 'Kapatid',32: 'Tarantado',33: 'Doble kulot',34: 'Masabon ni Grace',35: 'Breakfast with Grace',36: 'Mag vitamins',37: 'TGNA ko',38: 'Pumuputok, na mahina',39: 'Lagnat',40: 'Shoti',41: 'Angkas',42: 'Lodi',43: 'Poultry',44: 'Gamot',45: 'Pumuputok, na malakas',46: 'Ha, hatdog!',47: 'Mama mo blue',48: 'Muret',49: 'Krung krung',50: 'Pera',51: 'Manamis, namiss kita',52: 'Sabi ng lolo ko, pag tumingin siya sa iba, tumingin ka din sa iba',53: 'Kumain ka na?',54: 'Highway',55: 'Sardinas',56: 'Bumbay',57: 'Budots',58: 'Pano mo nasabe?',59: 'May jowa na si Jerome',60: 'Buntis',61: 'Bakit kasalanan ko?',62: 'Keratin?!',63: 'You know that I love chicken nuggets',64: 'Damn right',65: 'Nerf gun ni Georgia',66: 'Siksik',67: 'Bawal lumabas!',68: 'Sorry na Sanchez',69: 'Baliktaran',70: 'Kalbo',71: 'Bakit ako matatakot?',72: 'Allen kalbo',73: 'Jeohlee',74: 'Anghit ni Shea!',75: 'Matanda'}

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


def make_synth(args):
    """Return an async function synth(text, path) for the chosen engine."""
    if args.engine == 'google':
        try:
            from gtts import gTTS
        except ImportError:
            sys.exit("gTTS is not installed. Run: pip install gTTS")

        async def synth(text, path):
            # 'tl' is Google's Tagalog/Filipino language code.
            await asyncio.to_thread(lambda: gTTS(text, lang='tl', slow=args.slow).save(path))
        return synth

    try:
        import edge_tts
    except ImportError:
        sys.exit("edge-tts is not installed. Run: pip install edge-tts")

    async def synth(text, path):
        await edge_tts.Communicate(text, args.voice, rate=args.rate).save(path)
    return synth


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--engine', choices=['google', 'edge'], default='google')
    ap.add_argument('--voice', default='fil-PH-BlessicaNeural', help='edge engine only')
    ap.add_argument('--rate', default='-5%', help='edge engine only, e.g. -10%% or +0%%')
    ap.add_argument('--slow', action='store_true', help='google engine only')
    ap.add_argument('--out', default=os.path.join('public', 'audio'))
    ap.add_argument('--only', type=int, nargs='*', help='only these numbers')
    ap.add_argument('--force', action='store_true')
    args = ap.parse_args()

    synth = make_synth(args)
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
            await synth(text, path)
            print(f"ok   {n}: {text}")
        except Exception as e:  # network blocked, voice unavailable, etc.
            print(f"FAIL {n}: {e}")
            failed.append(n)
    if failed:
        sys.exit(f"Failed numbers: {failed}")
    print(f"Done. Clips are in {args.out}")


if __name__ == '__main__':
    asyncio.run(main())
