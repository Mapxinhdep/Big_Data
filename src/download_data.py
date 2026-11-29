"""Tai du lieu tu Kaggle vao thu muc data/.

Can co token Kaggle tai ~/.kaggle/access_token (xem README).

    docker compose exec app python src/download_data.py            # Sparkov (mac dinh)
    docker compose exec app python src/download_data.py paysim     # PaySim
"""
import subprocess
import sys
from pathlib import Path

DATASETS = {
    # ten: (slug Kaggle, thu muc dich, cac file mong doi)
    "sparkov": ("kartik2112/fraud-detection", "data/sparkov", ["fraudTrain.csv", "fraudTest.csv"]),
    "paysim": ("ealaxi/paysim1", "data/paysim", ["PS_20174392719_1491204439457_log.csv"]),
}


def main() -> int:
    name = sys.argv[1] if len(sys.argv) > 1 else "sparkov"
    if name not in DATASETS:
        print(f"Khong biet bo du lieu '{name}'. Chon: {', '.join(DATASETS)}")
        return 2
    slug, dest, expected = DATASETS[name]
    dest_path = Path(dest)

    if all((dest_path / f).exists() for f in expected):
        print(f"Da co du lieu trong {dest}, bo qua.")
    else:
        dest_path.mkdir(parents=True, exist_ok=True)
        print(f"Dang tai {slug} vao {dest} ...")
        code = subprocess.call(["kaggle", "datasets", "download", "-d", slug, "-p", dest, "--unzip"])
        if code != 0:
            print("Tai that bai. Kiem tra token Kaggle tai ~/.kaggle/access_token.")
            return code

    for f in sorted(dest_path.iterdir()):
        if f.is_file():
            print(f"  {f.name}: {f.stat().st_size / 1e6:.1f} MB")
    missing = [f for f in expected if not (dest_path / f).exists()]
    if missing:
        print(f"Thieu file: {missing}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
