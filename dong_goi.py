"""Tao file nen gui nhom (da dung de tao BTL_BigData_V2.zip ngay 22/11/2026).

    py -I -X utf8 dong_goi.py . BTL_BigData_V3.zip BTL_BigData_V3

Tham so: <thu muc du an> <file zip> <ten thu muc goc trong zip>.
Chi dong goi danh sach co dinh ben duoi (ma nguon, model, ket qua, bao cao, huong dan); tu choi moi file trong data/,
file token Kaggle, file lon hon 50 MB; bo qua __pycache__. Tao xong tu mo lai file zip de kiem tra CRC va chuoi token.
Them file moi vao goi (vi du bai bao): sua ROOT_FILES hoac DIRS.
"""
import os
import sys
import zipfile
from pathlib import Path

ROOT_FILES = [
    ".dockerignore", "constraints.txt", "docker-compose.yml", "Dockerfile", "requirements.txt",
    "README.md", "HUONG_DAN.md", "TIEN_DO.md",
    "BaoCao_RealTimeFraudDetection.docx", "BaoCao_RealTimeFraudDetection.pdf", "MauBaocaoBigData.docx",
]
DIRS = ["src", "dashboard", "baocao", "models", "reports"]
EMPTY_DIRS = ["data/sparkov/"]          # noi dat CSV khi tai tay (HUONG_DAN muc 5, cach B)
SKIP_DIRS = {"__pycache__", ".ipynb_checkpoints"}
SKIP_NAMES = {".gitkeep", "Thumbs.db", ".DS_Store", "desktop.ini"}
FORBIDDEN = ("access_token", "kaggle.json", ".kaggle/")
MAX_BYTES = 50_000_000                   # chan nham file du lieu lon (CSV goc 140-340 MB)


def skip_file(name: str) -> bool:
    return name in SKIP_NAMES or name.startswith("~$") or name.endswith((".pyc", ".tmp"))


def collect(root: Path) -> list:
    files = []
    for f in ROOT_FILES:
        p = root / f
        if not p.is_file():
            raise SystemExit(f"Thieu file: {f}")
        files.append(p)
    for d in DIRS:
        for dirpath, dirnames, filenames in os.walk(root / d):
            dirnames[:] = sorted(x for x in dirnames if x not in SKIP_DIRS)
            files += [Path(dirpath) / n for n in sorted(filenames) if not skip_file(n)]
    for p in files:
        rel = p.relative_to(root).as_posix()
        if any(x in rel.lower() for x in FORBIDDEN) or rel.startswith("data/") or p.stat().st_size > MAX_BYTES:
            raise SystemExit(f"Tu choi dong goi: {rel}")
    return files


def main():
    root, out, top = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve(), sys.argv[3]
    if out.exists():
        raise SystemExit(f"{out.name} da ton tai; xoa hoac doi ten truoc khi tao lai")
    files = collect(root)
    tmp = out.with_suffix(".zip.part")
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for p in files:
            z.write(p, f"{top}/{p.relative_to(root).as_posix()}")
        for d in EMPTY_DIRS:
            z.writestr(zipfile.ZipInfo(f"{top}/{d}"), b"")
    os.replace(tmp, out)

    # Kiem tra lai file vua tao
    with zipfile.ZipFile(out) as z:
        bad = z.testzip()
        if bad:
            raise SystemExit(f"Loi CRC: {bad}")
        infos = z.infolist()
        names = [i.filename for i in infos]
        assert all(n.startswith(top + "/") for n in names), "co muc nam ngoai thu muc goc"
        assert len(names) == len(set(names)), "trung ten muc"
        hits = [i.filename for i in infos if not i.is_dir() and b"KGAT_" in z.read(i)]
        if hits:
            raise SystemExit(f"Co chuoi giong token Kaggle trong: {hits}")
        groups = {}
        for i in infos:
            if i.is_dir():
                continue
            parts = i.filename.split("/")
            key = parts[1] + "/" if len(parts) > 2 else "(goc)"
            n, sz = groups.get(key, (0, 0))
            groups[key] = (n + 1, sz + i.file_size)
        for k in sorted(groups):
            print(f"  {k:<12} {groups[k][0]:>4} file  {groups[k][1] / 1e6:>7.2f} MB")
        total = sum(i.file_size for i in infos)
        print(f"Tong: {sum(n for n, _ in groups.values())} file, {total / 1e6:.1f} MB chua nen -> "
              f"{out.stat().st_size / 1e6:.2f} MB ({out.stat().st_size} byte) | CRC OK | khong co token")


if __name__ == "__main__":
    main()
