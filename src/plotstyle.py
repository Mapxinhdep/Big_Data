"""Kieu chung cho moi bieu do trong bao cao (matplotlib).

Bang mau phan loai dung theo thu tu co dinh va da duoc kiem tra kha nang phan biet
voi nguoi mu mau; chu luon dung mau muc, khong dung mau cua chuoi du lieu.
"""
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.ticker import FuncFormatter

# Mau phan loai: xanh, cam, ngoc, vang, hong, luc - luon lay theo thu tu nay
SERIES = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300"]
BLUE, ORANGE = SERIES[0], SERIES[1]
INK, INK2, MUTED, GRID, AXIS = "#0b0b0b", "#52514e", "#898781", "#e1e0d9", "#c3c2b7"
# Thang mot mau (nhat -> dam) cho do lon
SEQ_BLUE = LinearSegmentedColormap.from_list("seq_blue", ["#cde2fb", "#86b6ef", "#3987e5", "#1c5cab", "#0d366b"])


def apply() -> None:
    plt.rcParams.update({
        "figure.dpi": 150, "savefig.bbox": "tight", "figure.facecolor": "white", "axes.facecolor": "white",
        "font.family": "DejaVu Sans", "font.size": 9, "axes.titlesize": 10.5, "axes.titleweight": "bold", "axes.titlelocation": "left",
        "text.color": INK, "axes.labelcolor": INK2, "axes.titlecolor": INK, "xtick.color": MUTED, "ytick.color": MUTED,
        "xtick.labelcolor": INK2, "ytick.labelcolor": INK2, "xtick.major.size": 0, "ytick.major.size": 0,
        "axes.edgecolor": AXIS, "axes.linewidth": 0.8, "axes.spines.top": False, "axes.spines.right": False, "axes.spines.left": False,
        "axes.grid": True, "axes.grid.axis": "y", "grid.color": GRID, "grid.linewidth": 0.8, "grid.linestyle": "-", "axes.axisbelow": True,
        "lines.linewidth": 2, "lines.solid_capstyle": "round", "lines.solid_joinstyle": "round",
        "legend.frameon": False, "legend.fontsize": 8.5,
    })


def vn(x, digits=0) -> str:
    """So theo kieu Viet Nam: 1.234.567,8"""
    return f"{x:,.{digits}f}".replace(",", "_").replace(".", ",").replace("_", ".")


def vn_ticks(axis, digits=0) -> None:
    axis.set_major_formatter(FuncFormatter(lambda v, _: vn(v, digits)))


def hgrid(ax) -> None:
    """Bieu do thanh ngang: luoi doc, bo truc duoi, giu truc trai lam duong goc."""
    ax.grid(axis="x")
    ax.grid(axis="y", visible=False)
    ax.spines["bottom"].set_visible(False)
    ax.spines["left"].set_visible(True)


def save(fig, path) -> None:
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)
