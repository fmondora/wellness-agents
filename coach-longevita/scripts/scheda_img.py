#!/usr/bin/env python3
"""Prepara le illustrazioni degli esercizi per la scheda (markdown/PDF/Telegram).

    python3 ${CLAUDE_PLUGIN_ROOT}/scripts/scheda_img.py SLUG [SLUG ...] \
        [--dest data/coach-longevita/daily/img] [--png]

Per ogni slug del catalogo mette in --dest i frame (frame-1 = partenza,
frame-2 = fine, a volte frame-3): SVG bryllim, oppure .webp generati da esercizio_img.py per il
vocabolario CrossFit (voci con `frames`). Ordine delle fonti:
  1. già presenti in --dest → non li tocca (possono essere stati ritoccati)
  2. bundle del plugin (assets/img/, già ricolorati per fondo chiaro)
  3. download da `_svg_url` del catalogo, ricolorati: gli originali sono
     disegnati in bianco per un sito a fondo scuro, su carta sono invisibili.

--png converte anche in PNG (Telegram non accetta SVG come foto) in
--dest/png/<file>.svg.png: qlmanage su macOS, altrimenti rsvg-convert o cairosvg.

Stampa una riga TSV per frame: slug, svg, png — path relativi alla cartella
che contiene --dest (dove stanno il .md e il .telegram.json del giorno).
"""
import argparse
import json
import re
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BUNDLE = ROOT / "assets" / "img"
CATALOG = ROOT / "knowledge" / "exercise-catalog.json"
INK = "#1a1a1a"
WHITE_FILL = re.compile(r'fill="(?:#fff|#ffffff|white)"', re.I)
SLUG = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
# Un SVG scaricato finisce nel renderer del PDF: niente script, handler,
# foreignObject né riferimenti esterni.
ACTIVE = re.compile(r"<script|<foreignObject|\son[a-z]+\s*=|(?:href|src)\s*=\s*[\"'](?!#)", re.I)


def recolor(svg: str) -> str:
    return WHITE_FILL.sub(f'fill="{INK}"', svg)


def known_slugs(catalog: dict) -> set[str]:
    bundled = {f.name.split("-frame-")[0].removesuffix(f.suffix) for f in BUNDLE.glob("*.*")
               if f.suffix in (".svg", ".webp")}
    return {e["slug"] for e in catalog["exercises"]} | bundled | mobility_slugs()


def mobility_slugs() -> set[str]:
    """Slug del catalogo di mobilità: esercizi, test (`fms-<test>`) e archetipi (`arch-<slug>`). Le figure si
    generano con esercizio_img.py: finché non ci sono, l'esercizio resta in scheda senza figura."""
    f = CATALOG.parent / "mobility-catalog.json"
    if not f.exists():
        return set()
    m = json.loads(f.read_text(encoding="utf-8"))
    return ({e["slug"] for e in m.get("exercises", [])} | {"fms-" + t["slug"] for t in m["screen"]["tests"]}
            | {"arch-" + a["slug"] for a in m.get("archetypes", [])})


def fetch(url: str) -> str:
    # curl prima: usa il trust store di sistema, quindi passa anche dietro
    # proxy con ispezione TLS (CA aziendale nel portachiavi, non in certifi).
    if shutil.which("curl"):
        r = subprocess.run(["curl", "-fsSL", "--max-time", "30", url],
                           capture_output=True, check=True)
        return r.stdout.decode("utf-8")
    with urllib.request.urlopen(url, timeout=30) as r:
        return r.read().decode("utf-8")


def download(slug: str, url_tpl: str, dest: Path) -> list[Path]:
    got = []
    for n in (1, 2, 3):
        url = url_tpl.replace("{slug}", slug).replace("frame-1", f"frame-{n}")
        try:
            svg = fetch(url)
        except Exception:
            if n <= 2:
                print(f"# {slug}: frame-{n} non scaricabile ({url})", file=sys.stderr)
            continue
        if not svg.lstrip().startswith("<svg") or ACTIVE.search(svg):
            print(f"# {slug}: frame-{n} scartato (non è un SVG statico)", file=sys.stderr)
            continue
        out = dest / f"{slug}-frame-{n}.svg"
        out.write_text(recolor(svg), encoding="utf-8")
        got.append(out)
    return got


def frames(slug: str, dest: Path, url_tpl: str, generated: bool = False) -> list[Path]:
    """generated = voce col vocabolario CrossFit (pose in `frames`): figure .webp di esercizio_img.py, mai bryllim."""
    for ext in ("svg", "webp"):
        have = sorted(dest.glob(f"{slug}-frame-*.{ext}")) or sorted(dest.glob(f"{slug}.{ext}"))
        if have:
            return have
    for ext in ("svg", "webp"):
        bundled = sorted(BUNDLE.glob(f"{slug}-frame-*.{ext}")) or sorted(BUNDLE.glob(f"{slug}.{ext}"))
        if bundled:
            for f in bundled:
                shutil.copy2(f, dest / f.name)
            return [dest / f.name for f in bundled]
    return [] if generated else download(slug, url_tpl, dest)


def to_png(svg: Path, png_dir: Path) -> Path | None:
    out = png_dir / f"{svg.name}.png"
    if out.exists() and out.stat().st_mtime >= svg.stat().st_mtime:
        return out
    if svg.suffix == ".webp":          # figura generata: raster, basta convertirla
        try:
            from PIL import Image
            Image.open(svg).convert("RGB").save(out, "PNG")
        except Exception:  # noqa: BLE001 — senza PIL prova sips (macOS)
            if shutil.which("sips"):
                subprocess.run(["sips", "-s", "format", "png", str(svg), "--out", str(out)],
                               check=False, capture_output=True)
        return out if out.exists() else None
    if shutil.which("qlmanage"):
        subprocess.run(["qlmanage", "-t", "-s", "900", "-o", str(png_dir), str(svg)],
                       check=False, capture_output=True)
    elif shutil.which("rsvg-convert"):
        subprocess.run(["rsvg-convert", "-w", "900", "-o", str(out), str(svg)], check=False)
    else:
        try:
            import cairosvg
            cairosvg.svg2png(url=str(svg), write_to=str(out), output_width=900)
        except ImportError:
            pass
    return out if out.exists() else None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("slugs", nargs="+")
    ap.add_argument("--dest", default="data/coach-longevita/daily/img")
    ap.add_argument("--png", action="store_true")
    a = ap.parse_args()

    dest = Path(a.dest)
    dest.mkdir(parents=True, exist_ok=True)
    png_dir = dest / "png"
    if a.png:
        png_dir.mkdir(exist_ok=True)
    catalog = json.loads(CATALOG.read_text(encoding="utf-8"))
    url_tpl = catalog["_svg_url"]
    allowed = known_slugs(catalog)
    generated = {e["slug"] for e in catalog["exercises"] if e.get("frames")} | mobility_slugs()
    base = dest.parent

    missing = 0
    for slug in a.slugs:
        if not SLUG.match(slug) or slug not in allowed:
            print(f"# {slug}: slug sconosciuto (non nel catalogo né nel bundle)", file=sys.stderr)
            missing += 1
            continue
        found = frames(slug, dest, url_tpl, slug in generated)
        if not found:
            hint = f" — si genera con esercizio_img.py {slug}" if slug in generated else ""
            print(f"# {slug}: nessuna immagine (né in bundle né scaricabile){hint}", file=sys.stderr)
            missing += 1
            continue
        for svg in found:
            png = to_png(svg, png_dir) if a.png else None
            if a.png and png is None:
                print(f"# {svg.name}: conversione PNG non riuscita", file=sys.stderr)
            print("\t".join([slug, str(svg.relative_to(base)),
                             str(png.relative_to(base)) if png else ""]))
    return 1 if missing else 0


if __name__ == "__main__":
    sys.exit(main())
