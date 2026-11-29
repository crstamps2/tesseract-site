#!/usr/bin/env python3
"""Build the site's app images from raw phone screenshots.

Put full-size screenshots (PNG or WebP, straight off the phone) in
marketing/screens/, named for the shot: home, folder, drawer, shortcuts,
search, private, dots ... Then run, from the repo root:

    python3 marketing/build.py

It writes, for every screenshot:
    assets/shots/<name>-480.webp   (phone frame on the page, 1x)
    assets/shots/<name>-960.webp   (2x / high-DPI screens)
and the link-preview card for social sharing:
    assets/og-image.jpg            (1200x630, drawer behind home-sunset or home)
plus, for posts and the Play listing (not served by the page):
    marketing/out/<name>-framed.png  (screenshot in a phone frame)

Screen recordings (marketing/screens/<name>.mp4, e.g. from adb screenrecord)
become, if ffmpeg is installed:
    assets/shots/<name>.mp4 + .webm  (muted loop for the page, 480px wide)
    assets/shots/<name>-poster-480.webp
    marketing/out/<name>-framed.gif  (framed GIF for social posts)

The page draws the phone frame in CSS (styles.css .phone), so the images
stay plain screenshots and swapping one in is just a rebuild.

Needs Pillow (pip install pillow). The og card uses the Inter font if it can
find it, then falls back to any bold sans the system has.
"""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "marketing" / "screens"
OUT = ROOT / "assets" / "shots"
WIDTHS = (480, 960)

BG = (12, 13, 18)
ACCENT = (139, 124, 255)
ACCENT_2 = (94, 234, 212)
TEXT = (231, 233, 239)
MUTED = (154, 160, 173)
BEZEL = (27, 29, 36)
BEZEL_EDGE = (58, 62, 76)

FONT_CANDIDATES = {
    "bold": [
        "/usr/share/fonts/opentype/inter/Inter-Bold.otf",
        "/Library/Fonts/Inter-Bold.otf",
        str(Path.home() / "Library/Fonts/Inter-Bold.otf"),
        "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    ],
    "regular": [
        "/usr/share/fonts/opentype/inter/Inter-Regular.otf",
        "/Library/Fonts/Inter-Regular.otf",
        str(Path.home() / "Library/Fonts/Inter-Regular.otf"),
        "/System/Library/Fonts/Supplemental/Arial.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ],
}


def font(kind, size):
    for path in FONT_CANDIDATES[kind]:
        if Path(path).exists():
            return ImageFont.truetype(path, size)
    return ImageFont.load_default(size)


MARKETING_OUT = ROOT / "marketing" / "out"


def sources(exts=(".png", ".webp", ".jpg", ".jpeg")):
    files = {}
    for p in sorted(SRC.iterdir()):
        if p.suffix.lower() in exts:
            files[p.stem] = p
    return files


def run(*args):
    subprocess.run(args, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)


def framed_stills(files):
    MARKETING_OUT.mkdir(parents=True, exist_ok=True)
    for name, path in files.items():
        phone = framed_phone(Image.open(path), 720)
        pad = 60
        c = Image.new("RGBA", (phone.width + 2 * pad, phone.height + 2 * pad), BG + (255,))
        drop_shadow(c, phone, (pad, pad - 10), blur=24, offset=14)
        out = MARKETING_OUT / f"{name}-framed.png"
        c.convert("RGB").save(out, optimize=True)
        print(f"  {out.relative_to(ROOT)}  {c.width}x{c.height}")


def recordings(videos):
    if not videos:
        return
    if not shutil.which("ffmpeg"):
        print("  skipped screen recordings: ffmpeg not installed")
        return
    OUT.mkdir(parents=True, exist_ok=True)
    MARKETING_OUT.mkdir(parents=True, exist_ok=True)
    scale = "scale=480:-2:flags=lanczos,fps=30"
    for name, path in videos.items():
        mp4, webm = OUT / f"{name}.mp4", OUT / f"{name}.webm"
        run("ffmpeg", "-y", "-i", str(path), "-an", "-vf", scale, "-c:v", "libx264",
            "-preset", "slow", "-crf", "26", "-pix_fmt", "yuv420p",
            "-movflags", "+faststart", str(mp4))
        run("ffmpeg", "-y", "-i", str(path), "-an", "-vf", scale, "-c:v", "libvpx-vp9",
            "-b:v", "0", "-crf", "38", "-row-mt", "1", str(webm))
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            run("ffmpeg", "-y", "-i", str(path), "-vf", "fps=12,scale=360:-2:flags=lanczos",
                str(tmp / "f%04d.png"))
            frames = sorted(tmp.glob("f*.png"))
            if not frames:
                continue
            first = Image.open(frames[0]).convert("RGB")
            poster = OUT / f"{name}-poster-480.webp"
            first.resize((480, round(first.height * 480 / first.width)), Image.LANCZOS) \
                .save(poster, "WEBP", quality=80, method=6)
            pad = 24
            for f in frames:
                phone = framed_phone(Image.open(f), 360)
                c = Image.new("RGBA", (phone.width + 2 * pad, phone.height + 2 * pad), BG + (255,))
                c.alpha_composite(phone, (pad, pad))
                c.convert("RGB").save(tmp / ("g" + f.name[1:]))
            gif = MARKETING_OUT / f"{name}-framed.gif"
            run("ffmpeg", "-y", "-framerate", "12", "-i", str(tmp / "g%04d.png"),
                "-vf", "split[a][b];[a]palettegen=max_colors=128:stats_mode=diff[p];"
                       "[b][p]paletteuse=dither=sierra2_4a:diff_mode=rectangle",
                "-loop", "0", str(gif))
        for f in (mp4, webm, poster, gif):
            print(f"  {f.relative_to(ROOT)}  {f.stat().st_size // 1024} KB")


def page_images(files):
    OUT.mkdir(parents=True, exist_ok=True)
    for name, path in files.items():
        im = Image.open(path).convert("RGB")
        for w in WIDTHS:
            if im.width < w:
                print(f"  note: {path.name} is only {im.width}px wide; "
                      f"{name}-{w}.webp is upscaled. Send a full-size shot.")
            h = round(im.height * w / im.width)
            out = OUT / f"{name}-{w}.webp"
            im.resize((w, h), Image.LANCZOS).save(out, "WEBP", quality=82, method=6)
            print(f"  {out.relative_to(ROOT)}  {w}x{h}  {out.stat().st_size // 1024} KB")


def rounded_mask(size, radius):
    m = Image.new("L", size, 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, size[0] - 1, size[1] - 1), radius, fill=255)
    return m


def framed_phone(shot, screen_w):
    """A plain phone frame (rounded bezel + punch-hole camera) around a shot."""
    shot = shot.convert("RGB")
    screen_h = round(shot.height * screen_w / shot.width)
    shot = shot.resize((screen_w, screen_h), Image.LANCZOS)
    bez = max(8, screen_w // 34)
    r_screen = screen_w // 9
    w, h = screen_w + 2 * bez, screen_h + 2 * bez
    phone = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(phone)
    d.rounded_rectangle((0, 0, w - 1, h - 1), r_screen + bez, fill=BEZEL + (255,),
                        outline=BEZEL_EDGE + (255,), width=2)
    phone.paste(shot, (bez, bez), rounded_mask((screen_w, screen_h), r_screen))
    cam = max(6, screen_w // 28)
    cx, cy = w // 2, bez + cam * 2
    d.ellipse((cx - cam // 2, cy - cam // 2, cx + cam // 2, cy + cam // 2), fill=(0, 0, 0, 255))
    return phone


def drop_shadow(canvas, phone, xy, blur=28, offset=18, alpha=150):
    sh = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    mask = phone.split()[3].point(lambda a: alpha if a else 0)
    sh.paste((0, 0, 0, 255), (xy[0], xy[1] + offset), mask)
    canvas.alpha_composite(sh.filter(ImageFilter.GaussianBlur(blur)))
    canvas.alpha_composite(phone, xy)


def og_image(files):
    W, H = 1200, 630
    c = Image.new("RGBA", (W, H), BG + (255,))
    # soft brand glows behind the phones
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    g = ImageDraw.Draw(glow)
    g.ellipse((700, 40, 1180, 560), fill=ACCENT + (70,))
    g.ellipse((860, 260, 1260, 700), fill=ACCENT_2 + (40,))
    c.alpha_composite(glow.filter(ImageFilter.GaussianBlur(110)))

    back = next((n for n in ("drawer",) if n in files), None)
    front = next((n for n in ("home-sunset", "home") if n in files), None)
    order = [n for n in (back, front) if n] or list(files)[:2]
    shots = [Image.open(files[n]) for n in order]
    if len(shots) == 2:
        back = framed_phone(shots[0], 250)
        front = framed_phone(shots[1], 270)
        drop_shadow(c, back, (900, 70))
        drop_shadow(c, front, (690, 30))
    elif shots:
        front = framed_phone(shots[0], 270)
        drop_shadow(c, front, (800, 30))

    icon_path = ROOT / "assets" / "icon.png"
    x = 72
    if icon_path.exists():
        icon = Image.open(icon_path).convert("RGBA").resize((96, 96), Image.LANCZOS)
        c.paste(icon, (x, 150), rounded_mask((96, 96), 24))
    d = ImageDraw.Draw(c)
    d.text((x, 270), "Tesseract", font=font("bold", 76), fill=TEXT)
    d.text((x, 368), "A fast, private home screen", font=font("regular", 34), fill=TEXT)
    d.text((x, 412), "for Android.", font=font("regular", 34), fill=TEXT)
    d.text((x, 486), "No trackers  ·  No ads  ·  tesseract.sawnee.works",
           font=font("regular", 22), fill=MUTED)

    # fade the phones' bottom edge into the card
    fade = Image.new("RGBA", (W, 90), (0, 0, 0, 0))
    fd = ImageDraw.Draw(fade)
    for i in range(90):
        fd.line((0, i, W, i), fill=BG + (int(255 * (i / 89) ** 1.6),))
    c.alpha_composite(fade, (0, H - 90))

    out = ROOT / "assets" / "og-image.jpg"
    c.convert("RGB").save(out, "JPEG", quality=86, optimize=True, progressive=True)
    print(f"  {out.relative_to(ROOT)}  {W}x{H}  {out.stat().st_size // 1024} KB")


def main():
    files = sources()
    videos = sources((".mp4", ".mov", ".webm"))
    if not files and not videos:
        sys.exit(f"No screenshots in {SRC}")
    print("Page images:")
    page_images(files)
    print("Social card:")
    og_image(files)
    print("Framed stills:")
    framed_stills(files)
    print("Screen recordings:")
    recordings(videos)


if __name__ == "__main__":
    main()
