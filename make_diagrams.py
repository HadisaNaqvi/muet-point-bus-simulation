"""Draw the conceptual-model diagrams (system overview, bus state diagram, flowchart)."""
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch, Polygon

plt.rcParams.update({"font.family": "serif", "font.serif": ["Times New Roman", "Liberation Serif", "DejaVu Serif"],
                     "font.size": 7.5, "savefig.dpi": 300, "savefig.bbox": "tight", "pdf.fonttype": 42})
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results", "figures")
os.makedirs(OUT, exist_ok=True)

BLUE, GREEN, ORANGE, GREY = "#DCEBF7", "#DDF2E8", "#FBE8C8", "#EEEEEE"


def box(ax, x, y, w, h, text, fc=BLUE, fs=7.5):
    ax.add_patch(FancyBboxPatch((x - w / 2, y - h / 2), w, h, boxstyle="round,pad=0.02,rounding_size=0.08",
                                fc=fc, ec="#333", lw=0.8))
    ax.text(x, y, text, ha="center", va="center", fontsize=fs)


def arrow(ax, p, q, text=None, rad=0.0, tpos=0.5, off=(0, 0.08), fs=6.5, ha="center"):
    ax.add_patch(FancyArrowPatch(p, q, arrowstyle="-|>", mutation_scale=8, lw=0.8, color="#222",
                                 connectionstyle=f"arc3,rad={rad}", shrinkA=0, shrinkB=0))
    if text:
        mx = p[0] + (q[0] - p[0]) * tpos + off[0]
        my = p[1] + (q[1] - p[1]) * tpos + off[1]
        ax.text(mx, my, text, ha=ha, va="center", fontsize=fs, style="italic")


def diamond(ax, x, y, w, h, text, fs=6.8):
    ax.add_patch(Polygon([(x, y + h / 2), (x + w / 2, y), (x, y - h / 2), (x - w / 2, y)],
                         fc=ORANGE, ec="#333", lw=0.8))
    ax.text(x, y, text, ha="center", va="center", fontsize=fs)


def new(w, h, xlim, ylim):
    fig, ax = plt.subplots(figsize=(w, h))
    ax.set_xlim(*xlim)
    ax.set_ylim(*ylim)
    ax.axis("off")
    return fig, ax


def system_overview():
    fig, ax = new(7.1, 2.1, (0, 14.2), (-0.2, 4))
    box(ax, 1.3, 2.0, 2.2, 1.0, "Students\n(NHPP arrivals,\ndaily variation)", GREY)
    box(ax, 4.6, 3.0, 2.4, 0.9, "STC terminal\nqueue (FIFO)")
    box(ax, 4.6, 1.0, 2.4, 0.9, "Main Gate terminal\nqueue (FIFO)")
    box(ax, 7.9, 3.0, 1.9, 0.9, "Loading bay\n+ bus line", GREEN)
    box(ax, 7.9, 1.0, 1.9, 0.9, "Loading bay\n+ bus line", GREEN)
    box(ax, 11.3, 2.0, 2.6, 1.0, "Round trip\nHyderabad route\n(random + incidents)", GREEN)
    arrow(ax, (2.4, 2.35), (3.4, 3.0))
    arrow(ax, (2.4, 1.65), (3.4, 1.0))
    arrow(ax, (5.8, 3.0), (6.95, 3.0), "board")
    arrow(ax, (5.8, 1.0), (6.95, 1.0), "board")
    arrow(ax, (8.85, 3.0), (10.0, 2.35), "depart")
    arrow(ax, (8.85, 1.0), (10.0, 1.65), "depart")
    arrow(ax, (11.3, 1.45), (7.9, 0.5), "bus returns -> allocation rule", rad=-0.25, tpos=0.5, off=(0.6, -1.05))
    ax.text(7.1, 3.85, "Policies under study: dispatch rule  |  bus allocation  |  boarding limit",
            ha="center", fontsize=7, color="#7a3b00")
    fig.savefig(os.path.join(OUT, "diag_system.pdf"))
    fig.savefig(os.path.join(OUT, "diag_system.png"))
    plt.close(fig)


def bus_states():
    fig, ax = new(3.45, 3.3, (0, 7), (0, 7))
    box(ax, 3.5, 6.2, 3.0, 0.8, "Outbound leg\n(travel + incidents)")
    box(ax, 5.9, 3.5, 2.2, 0.8, "Turnaround\n(unload, turn)")
    box(ax, 3.5, 0.8, 3.0, 0.8, "Return leg\n(travel + incidents)")
    box(ax, 1.0, 3.5, 2.0, 0.8, "Waiting in\nbus line", ORANGE)
    box(ax, 3.5, 3.5, 1.6, 0.8, "Loading /\nholding", GREEN)
    arrow(ax, (5.0, 5.9), (5.9, 3.95), "arrive far end", rad=-0.2, off=(0.55, 0.45), fs=5.8)
    arrow(ax, (5.9, 3.05), (5.0, 1.1), "leave", rad=-0.2, off=(0.5, -0.3), fs=5.8)
    arrow(ax, (2.0, 0.8), (1.0, 3.1), "back on campus:\nchoose terminal", rad=-0.15, off=(-0.35, -0.4), fs=5.8)
    arrow(ax, (2.0, 3.5), (2.7, 3.5), "bay free", off=(0, 0.55), fs=5.5)
    arrow(ax, (3.5, 3.9), (3.5, 5.8), "depart (rule)", off=(0.55, 0), fs=5.8)
    fig.savefig(os.path.join(OUT, "diag_bus_states.pdf"))
    fig.savefig(os.path.join(OUT, "diag_bus_states.png"))
    plt.close(fig)


def flowchart():
    fig, ax = new(3.45, 5.3, (0, 7), (-0.3, 11))
    x = 3.0
    box(ax, x, 10.4, 3.6, 0.7, "Bus enters loading bay\nat time t", BLUE)
    box(ax, x, 9.1, 3.8, 0.7, "q = students waiting;  n = min(q, cap)\nready = t + max(dwell, b*n)", BLUE, 6.8)
    diamond(ax, x, 7.6, 3.4, 1.3, "Dispatch\nrule?")
    box(ax, 1.15, 5.8, 2.1, 1.1, "STATIC\ndepart at next\ntimetable slot\n>= ready", GREY, 6.4)
    box(ax, 4.95, 5.8, 2.1, 1.1, "ON-DEMAND\ndepart when q >= theta\nor hold = H_max\n(and >= ready)", GREY, 6.0)
    box(ax, x, 4.1, 3.6, 0.7, "Board min(q at departure, cap)\nstudents (FIFO)", GREEN, 6.8)
    box(ax, x, 2.9, 3.6, 0.7, "Bus makes round trip\n(random outbound + turn + return)", GREEN, 6.8)
    diamond(ax, x, 1.4, 3.6, 1.3, "Allocation\nrule?")
    box(ax, 0.85, 0.2, 1.6, 0.5, "FIXED: home\nterminal", GREY, 6.0)
    box(ax, 5.15, 0.2, 2.0, 0.5, "DYNAMIC: max\nqueue per bus", GREY, 6.0)
    arrow(ax, (x, 10.05), (x, 9.45))
    arrow(ax, (x, 8.75), (x, 8.25))
    arrow(ax, (x - 1.2, 7.35), (1.15, 6.35), "static", off=(-0.2, 0.15), fs=6)
    arrow(ax, (x + 1.2, 7.35), (4.95, 6.35), "on-demand", off=(0.45, 0.15), fs=6)
    arrow(ax, (1.15, 5.25), (x - 0.9, 4.45))
    arrow(ax, (4.95, 5.25), (x + 0.9, 4.45))
    arrow(ax, (x, 3.75), (x, 3.25))
    arrow(ax, (x, 2.55), (x, 2.05))
    arrow(ax, (x - 1.2, 1.2), (0.85, 0.47), "", rad=0.0)
    arrow(ax, (x + 1.2, 1.2), (5.15, 0.47))
    fig.savefig(os.path.join(OUT, "diag_flowchart.pdf"))
    fig.savefig(os.path.join(OUT, "diag_flowchart.png"))
    plt.close(fig)


if __name__ == "__main__":
    system_overview()
    bus_states()
    flowchart()
    print("diagrams written to", OUT)
