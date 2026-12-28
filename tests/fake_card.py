"""A made-up card for the camera tests, laid out like a real Union Arena one: its number at the bottom left in small
black letters edged in white, its rarity in a lozenge after it; held as the camera's outline frames it; and a photo of
it on a table."""
from PIL import Image, ImageDraw, ImageFont
import random

SANS = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"


def card(number, rarity="SR", seed=1, kind="character", W=1000, border=None):
    random.seed(seed)
    H = round(W * 88 / 63)
    s = W / 600
    im = Image.new("RGB", (W, H), border or {"character": (150, 40, 160), "ap": (240, 100, 20)}.get(kind, (30, 120, 70)))
    g = ImageDraw.Draw(im)
    font = lambda px: ImageFont.truetype(SANS, round(px * s))
    for _ in range(300):   # (a speckled border)
        x, y = random.randint(0, W), random.randint(0, H)
        g.ellipse([x, y, x + 5 * s, y + 5 * s], fill=random.choice([(60, 200, 120), (240, 230, 60), (30, 20, 40)]))
    ax0, ay0, ax1, ay1 = int(.07 * W), int(.13 * H), int(.93 * W), int((.94 if kind == "ap" else .57) * H)
    g.rectangle([ax0, ay0, ax1, ay1], fill=(60, 90, 160))
    for _ in range(60):
        x, y, r = random.randint(ax0, ax1), random.randint(ay0, ay1), random.randint(8, 90)
        g.ellipse([max(ax0, x - r), max(ay0, y - r), min(ax1, x + r), min(ay1, y + r)], fill=tuple(random.randint(0, 255) for _ in range(3)))
    if kind != "ap":
        g.rounded_rectangle([.18 * W, .045 * H, .93 * W, .115 * H], radius=10 * s, fill=(15, 12, 12))
        g.text((.36 * W, .058 * H), "Somebody", font=font(30), fill=(255, 255, 255))
        g.rectangle([ax0, .6 * H, ax1, .9 * H], fill=(92, 84, 82))
        for y in range(int(.62 * H), int(.88 * H), round(25 * s)):
            g.text((.09 * W, y), "Look at the top four cards of your deck. Reveal up to", font=font(13), fill=(255, 255, 255))
        g.text((.07 * W, .905 * H), "2000BP", font=font(38), fill=(255, 255, 255), stroke_width=round(3 * s), stroke_fill=(0, 0, 0))
    f, y = font(11.5), .9705 * H
    g.text((.068 * W, y), number, font=f, fill=(15, 15, 15), stroke_width=max(1, round(1.8 * s)), stroke_fill=(255, 255, 255))
    if rarity:
        x = .068 * W + g.textlength(number, font=f) + 14 * s
        g.rounded_rectangle([x, y - 1 * s, x + 30 * s, y + 14 * s], radius=7 * s, fill=(255, 255, 255))
        g.text((x + 6 * s, y), rarity, font=font(10), fill=(15, 15, 15))
    return im


def held(c, turn=3):
    """The card as the camera's outline frames it: a little room round it, and held a few degrees crooked."""
    out = Image.new("RGB", (int(c.width * 1.06), int(c.height * 1.06)), (40, 40, 40))
    t = c.convert("RGBA").rotate(turn, resample=Image.BICUBIC, expand=False)
    out.paste(t, ((out.width - c.width) // 2, (out.height - c.height) // 2), t)
    return out


def on_table(c, W=3000, H=4000, scale=.62, turn=3):
    bg = Image.new("RGB", (W, H), (150, 120, 90))
    g = ImageDraw.Draw(bg)
    for y in range(0, H, 22):
        g.line([0, y, W, y + 40], fill=(140, 110, 82), width=7)
    s = H * scale / c.height
    cc = c.resize((int(c.width * s), int(c.height * s)), Image.LANCZOS).convert("RGBA").rotate(turn, expand=True, resample=Image.BICUBIC)
    bg.paste(cc, ((W - cc.width) // 2, (H - cc.height) // 2), cc)
    return bg
