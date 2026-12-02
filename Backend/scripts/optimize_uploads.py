"""
Mevcut static/uploads klasöründeki görselleri dosya adlarını ve veritabanı
bağlantılarını bozmadan, görsel kaliteyi koruyarak yerinde (in-place) optimize eder.

Kullanım:
  python Backend/scripts/optimize_uploads.py --dry-run
  python Backend/scripts/optimize_uploads.py
"""
import argparse
import os
from io import BytesIO
from PIL import Image, ImageOps


def optimize_file(path: str, max_dimension: int = 1200, quality: int = 85, dry_run: bool = False):
    ext = os.path.splitext(path)[1].lower().lstrip(".")
    if ext not in {"jpg", "jpeg", "png", "webp"}:
        return 0, 0, False

    original_size = os.path.getsize(path)
    with open(path, "rb") as f:
        raw = f.read()

    try:
        with Image.open(BytesIO(raw)) as img:
            img = ImageOps.exif_transpose(img)
            if max(img.size) > max_dimension:
                img.thumbnail((max_dimension, max_dimension), Image.Resampling.LANCZOS)

            out = BytesIO()
            if ext in {"jpg", "jpeg"}:
                img.convert("RGB").save(
                    out, format="JPEG", quality=quality, optimize=True, progressive=True
                )
            elif ext == "png":
                img.save(out, format="PNG", optimize=True, compress_level=9)
            elif ext == "webp":
                has_alpha = img.mode in ("RGBA", "LA") or (
                    img.mode == "P" and "transparency" in img.info
                )
                img.convert("RGBA" if has_alpha else "RGB").save(
                    out, format="WEBP", quality=quality, method=6
                )
            optimized = out.getvalue()
    except Exception as exc:
        print(f"SKIP (error): {os.path.basename(path)} -> {exc}")
        return original_size, original_size, False

    if len(optimized) >= original_size:
        return original_size, original_size, False

    if not dry_run:
        with open(path, "wb") as f:
            f.write(optimized)

    return original_size, len(optimized), True


def main():
    parser = argparse.ArgumentParser(description="Optimize uploaded images in-place.")
    parser.add_argument(
        "--dir",
        default=os.path.join(os.path.dirname(__file__), "..", "static", "uploads"),
        help="Target uploads directory",
    )
    parser.add_argument("--max-dim", type=int, default=1200)
    parser.add_argument("--quality", type=int, default=85)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    target_dir = os.path.abspath(args.dir)
    total_before = 0
    total_after = 0
    changed_count = 0

    for fn in sorted(os.listdir(target_dir)):
        fp = os.path.join(target_dir, fn)
        if not os.path.isfile(fp):
            continue
        before, after, changed = optimize_file(
            fp, max_dimension=args.max_dim, quality=args.quality, dry_run=args.dry_run
        )
        total_before += before
        total_after += after
        if changed:
            changed_count += 1
            pct = (1 - after / before) * 100
            print(f"{'[DRY] ' if args.dry_run else ''}{fn}: {before/1024:.1f} KB -> {after/1024:.1f} KB (-{pct:.1f}%)")

    saved = total_before - total_after
    pct_total = (saved / total_before * 100) if total_before else 0
    print(
        f"\nToplam: {changed_count} dosya optimize edildi | "
        f"{total_before/1024:.1f} KB -> {total_after/1024:.1f} KB "
        f"(Tasarruf: {saved/1024:.1f} KB / %{pct_total:.1f})"
    )


if __name__ == "__main__":
    main()
