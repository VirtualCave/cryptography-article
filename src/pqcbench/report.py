"""Informe: figuras (tema claro y oscuro), tablas Markdown y resumen a partir de ``results/``.

Reglas de las figuras: marcas finas, un solo eje por gráfica, el color sigue a la
entidad (familia o serie, nunca su rango), etiquetas directas selectivas y una versión
oscura con sus propios tonos (no una inversión). Cada figura tiene su tabla equivalente
en el README. Paleta validada (CVD, contraste y luminosidad) con la skill de dataviz.
"""

from __future__ import annotations

import json
import logging
import math
import re
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path
from typing import Callable

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib import ticker  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.patches import Patch as MplPatch  # noqa: E402
from matplotlib.path import Path as MplPath  # noqa: E402
from matplotlib.transforms import IdentityTransform  # noqa: E402

from pqcbench import tls_model  # noqa: E402
from pqcbench.quantum import bb84  # noqa: E402

# Las fuentes de reserva no tienen peso 500; matplotlib avisaría en cada figura.
logging.getLogger("matplotlib.font_manager").setLevel(logging.ERROR)

# --------------------------------------------------------------------------------------
# Números en español (norma RAE: coma decimal; espacio para los millares desde 5 cifras)
# --------------------------------------------------------------------------------------

NBSP = " "


def num(x: float | int | None, decimals: int = 0) -> str:
    if x is None or (isinstance(x, float) and not math.isfinite(x)):
        return "—"
    s = f"{abs(x):,.{decimals}f}"
    ent, _, dec = s.partition(".")
    digits = ent.replace(",", "")
    ent = ent.replace(",", NBSP) if len(digits) > 4 else digits
    out = ent + ("," + dec if dec else "")
    return ("−" + out) if x < 0 and float(s.replace(",", "")) != 0 else out


def sig(x: float, digits: int = 3) -> str:
    """Redondea a ``digits`` cifras significativas."""
    if x is None or not math.isfinite(x):
        return "—"
    if x == 0:
        return "0"
    mag = math.floor(math.log10(abs(x)))
    rounded = round(x, digits - 1 - mag)
    mag = math.floor(math.log10(abs(rounded))) if rounded else mag
    return num(rounded, max(0, digits - 1 - mag))


def fmt_time(us: float, digits: int = 3) -> str:
    """Tiempo en la unidad más legible (ns, µs, ms o s)."""
    if us is None or not math.isfinite(us):
        return "—"
    for div, unit in ((1e6, "s"), (1e3, "ms"), (1.0, "µs"), (1e-3, "ns")):
        v = us / div
        if abs(v) >= 1 or unit == "ns":
            v = float(sig(v, digits).replace(NBSP, "").replace(",", ".").replace("−", "-"))
            if v >= 1000 and unit != "s":
                continue
            return f"{sig(v, digits)}{NBSP}{unit}"
    return f"{sig(us, digits)}{NBSP}µs"


def fmt_bytes(n: float) -> str:
    return f"{num(n)}{NBSP}B"


def fmt_kb(n: float) -> str:
    return f"{num(n)}{NBSP}B" if n < 1000 else f"{num(n / 1000, 1)}{NBSP}kB"


def pct(x: float, decimals: int = 1) -> str:
    return f"{num(100 * x, decimals)}{NBSP}%"


def times(x: float) -> str:
    return f"×{sig(x, 2)}"


# --------------------------------------------------------------------------------------
# Temas: claro y oscuro con la paleta de VirtualCave
# --------------------------------------------------------------------------------------
# Paleta de marca (plantilla de vc-articles y tokens vc-* de virtualcave.io): azul marino
# #0A1633 para texto, ejes y la referencia; magenta #C2185B para el protagonista de cada
# figura; blanco de fondo. En modo oscuro el fondo es el azul marino, el texto blanco y el
# magenta pasa a #F06292 (vc-magenta-on-dark). El resto son tintes de esos colores sobre
# el fondo, como las opacidades de la web (navy/10, navy/24…) o tonos de la propia marca
# (#9C1350, vc-magenta-deep). Las combinaciones de cada figura superan ΔE ≥ 15 con visión
# normal y ΔE ≥ 8 con protanopía y deuteranopía (OKLab, Machado 2009); los tintes que
# quedan por debajo de 3:1 frente al fondo van siempre con etiquetas o con tabla.


@dataclass(frozen=True)
class Theme:
    name: str
    suffix: str
    surface: str
    ink: str
    ink2: str
    grid: str
    axis: str
    muted: str
    accent: str  # magenta: el protagonista (postcuántica, Shor, la simulación)
    accent2: str  # segundo magenta, solo en las barras apiladas de TLS
    accent3: str  # tercer magenta, solo en las barras apiladas de TLS
    base: str  # azul marino (blanco en oscuro): la referencia o la opción recomendada
    base_soft: str  # tinte del azul marino: lo secundario o lo que se retira
    ramp4: tuple[str, str, str, str]  # ordinal sobre el azul marino: menos → más


LIGHT = Theme(
    name="light",
    suffix="",
    surface="#ffffff",
    ink="#0a1633",  # navy
    ink2="#4f576c",  # navy al 72 %
    grid="#e6e8eb",  # navy al 10 %
    axis="#c4c7ce",  # navy al 24 %
    muted="#c9ccd2",  # navy al 22 %
    accent="#c2185b",  # magenta editorial
    accent2="#da749d",  # magenta al 60 %
    accent3="#9c1350",  # vc-magenta-deep
    base="#0a1633",  # navy
    base_soft="#a2a6b1",  # navy al 38 %
    ramp4=("#b1b4be", "#8e94a1", "#222d47", "#0a1633"),  # navy al 32, 46, 90 y 100 %
)
DARK = Theme(
    name="dark",
    suffix="-dark",
    surface="#0a1633",  # navy
    ink="#ffffff",
    ink2="#babec6",  # blanco al 72 % sobre navy
    grid="#222d47",  # blanco al 10 %
    axis="#454e64",  # blanco al 24 %
    muted="#454e64",  # blanco al 24 %
    accent="#f06292",  # vc-magenta-on-dark
    accent2="#c2185b",  # magenta editorial
    accent3="#f381a8",  # magenta claro: blanco al 20 % sobre #f06292
    base="#ebecef",  # blanco al 92 %
    base_soft="#4f576c",  # blanco al 28 %
    ramp4=("#454e64", "#c4c7ce", "#e2e3e7", "#ffffff"),  # blanco al 24, 76, 88 y 100 %
)
THEMES = (LIGHT, DARK)

FIG_W = 8.8  # pulgadas: a 200 ppp son 1760 px, que GitHub muestra a unos 880 px
DPI = 200
PX = 0.72  # puntos por píxel CSS cuando la figura se ve a ~880 px de ancho
BAR_PT = 11.0  # grosor de las barras (≈ 15 px CSS, por debajo del máximo de 24)
DOT_MS = 6.5  # diámetro de los marcadores en puntos (≈ 9 px CSS)
FONTS = ["Helvetica Neue", "Helvetica", "Arial", "DejaVu Sans"]


def apply_theme(theme: Theme) -> None:
    plt.rcParams.update(
        {
            "font.family": FONTS,
            "font.size": 9,
            "text.color": theme.ink,
            "figure.facecolor": theme.surface,
            "savefig.facecolor": theme.surface,
            "axes.facecolor": theme.surface,
            "axes.edgecolor": theme.axis,
            "axes.labelcolor": theme.ink2,
            "axes.labelsize": 8.5,
            "axes.linewidth": PX,
            "axes.titlesize": 9.5,
            "axes.titleweight": 500,
            "axes.titlecolor": theme.ink,
            "axes.titlelocation": "left",
            "axes.unicode_minus": True,
            "xtick.color": theme.axis,
            "ytick.color": theme.axis,
            "xtick.labelcolor": theme.ink2,
            "ytick.labelcolor": theme.ink2,
            "xtick.labelsize": 8.5,
            "ytick.labelsize": 8.5,
            "grid.color": theme.grid,
            "grid.linewidth": PX,
            "grid.linestyle": "-",
            "legend.frameon": False,
            "lines.linewidth": 2 * PX,
            "lines.solid_capstyle": "round",
            "lines.solid_joinstyle": "round",
            "path.simplify": False,
        }
    )


# --------------------------------------------------------------------------------------
# Marcas
# --------------------------------------------------------------------------------------


class Bar(MplPatch):
    """Barra de grosor fijo (en puntos), base recta y extremo de datos redondeado (4 px).

    La geometría se calcula al dibujar, en coordenadas de pantalla, para que el grosor,
    el radio y el hueco de 2 px no dependan de la escala de los ejes.
    """

    def __init__(
        self,
        start: float,
        end: float,
        pos: float,
        thickness_pt: float = BAR_PT,
        *,
        horizontal: bool = True,
        round_end: bool = True,
        radius_pt: float = 4 * PX,
        trim_end_pt: float = 0.0,
        **kwargs,
    ):
        kwargs.setdefault("linewidth", 0)
        kwargs.setdefault("edgecolor", "none")
        super().__init__(**kwargs)
        self._geom = (start, end, pos, thickness_pt, horizontal, round_end, radius_pt, trim_end_pt)

    def get_transform(self):
        return IdentityTransform()

    def get_path(self):
        start, end, pos, thick, horizontal, round_end, radius, trim = self._geom
        k = self.axes.figure.dpi / 72
        T = self.axes.transData
        if horizontal:
            (s, c), (e, _) = T.transform([(start, pos), (end, pos)])
        else:
            (c, s), (_, e) = T.transform([(pos, start), (pos, end)])
        sgn = 1.0 if e >= s else -1.0
        e -= sgn * trim * k
        length = (e - s) * sgn
        h = thick * k / 2
        if length <= 0.5:
            return MplPath(np.zeros((0, 2)))
        r = min(radius * k, length, h) if round_end else 0.0
        uv = [
            (s, -h),
            (e - sgn * r, -h),
            (e, -h),
            (e, -h + r),
            (e, h - r),
            (e, h),
            (e - sgn * r, h),
            (s, h),
            (s, -h),
        ]
        codes = [
            MplPath.MOVETO,
            MplPath.LINETO,
            MplPath.CURVE3,
            MplPath.CURVE3,
            MplPath.LINETO,
            MplPath.CURVE3,
            MplPath.CURVE3,
            MplPath.LINETO,
            MplPath.CLOSEPOLY,
        ]
        verts = [(u, c + v) for u, v in uv] if horizontal else [(c + v, u) for u, v in uv]
        return MplPath(np.array(verts), codes)


def add_bar(ax, start, end, pos, color, **kwargs) -> Bar:
    bar = Bar(start, end, pos, facecolor=color, **kwargs)
    ax.add_patch(bar)
    return bar


def dot(ax, theme: Theme, x, y, color, *, hollow: bool = False, ms: float = DOT_MS, zorder: int = 4):
    """Marcador con anillo del color de la superficie (o hueco, para «abortado»)."""
    if hollow:
        return ax.plot(x, y, "o", ms=ms - 1, mfc=theme.surface, mec=color, mew=2 * PX, zorder=zorder, clip_on=False)
    return ax.plot(x, y, "o", ms=ms, mfc=color, mec=theme.surface, mew=2 * PX, zorder=zorder, clip_on=False)


def h_dot(theme: Theme, color, hollow: bool = False):
    if hollow:
        return Line2D([], [], ls="", marker="o", ms=DOT_MS - 1, mfc=theme.surface, mec=color, mew=2 * PX)
    return Line2D([], [], ls="", marker="o", ms=DOT_MS, mfc=color, mec=theme.surface, mew=2 * PX)


def h_line(color, marker: bool = False, theme: Theme | None = None):
    if marker and theme is not None:
        return Line2D([], [], color=color, lw=2 * PX, marker="o", ms=DOT_MS - 1, mfc=color, mec=theme.surface, mew=PX)
    return Line2D([], [], color=color, lw=2 * PX)


def h_swatch(color):
    return MplPatch(facecolor=color, edgecolor="none")


# --------------------------------------------------------------------------------------
# Maquetación
# --------------------------------------------------------------------------------------

MARGIN = 0.2  # margen izquierdo del título y la leyenda, en pulgadas


def new_figure(theme: Theme, height: float):
    apply_theme(theme)
    return plt.figure(figsize=(FIG_W, height))


def header(fig, theme: Theme, title: str, subtitle: str) -> None:
    H = fig.get_figheight()
    fig.text(MARGIN / FIG_W, 1 - 0.18 / H, title, fontsize=12, fontweight=500, color=theme.ink, va="top")
    fig.text(MARGIN / FIG_W, 1 - 0.45 / H, subtitle, fontsize=8.5, color=theme.ink2, va="top", linespacing=1.35)


def legend_row(fig, theme: Theme, handles, labels, y_in: float, ncol: int | None = None) -> None:
    H = fig.get_figheight()
    ncol = ncol or len(handles)
    if ncol < len(handles):  # matplotlib rellena por columnas; se reordena para leer por filas
        nrow = math.ceil(len(handles) / ncol)
        order = [r * ncol + c for c in range(ncol) for r in range(nrow) if r * ncol + c < len(handles)]
        handles, labels = [handles[i] for i in order], [labels[i] for i in order]
    anchor = (MARGIN / FIG_W - 0.004, 1 - y_in / H)
    leg = fig.legend(
        handles,
        labels,
        loc="upper left",
        bbox_to_anchor=anchor,
        ncol=ncol,
        frameon=False,
        fontsize=8.5,
        labelcolor=theme.ink2,
        handlelength=1.3,
        handleheight=0.8,
        handletextpad=0.5,
        columnspacing=1.6,
        borderaxespad=0,
        borderpad=0,
    )
    leg.pqc_anchor = anchor  # fit_bottom() lo recoloca si cambia el alto de la figura


FOOT_GAP = 0.2  # pulgadas entre lo más bajo de los ejes (rótulos incluidos) y el pie


def footnote(fig, theme: Theme, text: str) -> None:
    H = fig.get_figheight()
    t = fig.text(MARGIN / FIG_W, 0.12 / H, text, fontsize=7.5, color=theme.ink2, va="bottom", linespacing=1.35)
    t.set_gid("footnote")


def fit_bottom(fig) -> None:
    """Ajusta el alto de la figura para que el pie quede a ``FOOT_GAP`` de los ejes.

    Título, leyenda y ejes se anclan arriba y el pie abajo, así que crecer o encoger la
    figura por abajo no mueve nada más: el pie nunca pisa los rótulos de los ejes.
    """
    feet = [t for t in fig.texts if t.get_gid() == "footnote"]
    if not feet or not fig.axes:
        return
    renderer = fig.canvas.get_renderer()
    lowest = min(ax.get_tightbbox(renderer).y0 for ax in fig.axes)
    foot_top = max(t.get_window_extent(renderer).y1 for t in feet)
    delta = (foot_top - lowest) / fig.dpi + FOOT_GAP  # pulgadas que faltan (o sobran, si es negativo)
    if abs(delta) < 0.01:
        return
    W, H = fig.get_size_inches()
    H2 = H + delta
    for ax in fig.axes:
        p = ax.get_position(original=True)
        ax.set_position((p.x0, (p.y0 * H + delta) / H2, p.width, p.height * H / H2))
    for t in fig.texts:
        x, y = t.get_position()
        t.set_position((x, y * H / H2 if t.get_gid() == "footnote" else (y * H + delta) / H2))
    for leg in fig.legends:
        x, y = leg.pqc_anchor
        leg.pqc_anchor = (x, (y * H + delta) / H2)
        leg.set_bbox_to_anchor(leg.pqc_anchor, transform=fig.transFigure)
    fig.set_size_inches(W, H2)


def place_axes(fig, *, top, bottom, left, right, ncols=1, gap=0.3, ratios=None, sharey=False, sharex=False):
    W, H = fig.get_size_inches()
    ratios = ratios or [1] * ncols
    usable = W - left - right - gap * (ncols - 1)
    axes, x = [], left
    for r in ratios:
        w = usable * r / sum(ratios)
        kw = {}
        if axes and sharey:
            kw["sharey"] = axes[0]
        if axes and sharex:
            kw["sharex"] = axes[0]
        axes.append(fig.add_axes((x / W, bottom / H, w / W, (H - top - bottom) / H), **kw))
        x += w + gap
    return axes


def style_axes(ax, theme: Theme, grid: str | None = "x", left: bool = False) -> None:
    ax.set_facecolor(theme.surface)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["left"].set_visible(left)
    for side in ("left", "bottom"):
        ax.spines[side].set_color(theme.axis)
        ax.spines[side].set_linewidth(PX)
    if grid:
        ax.grid(axis=grid, color=theme.grid, linewidth=PX)
    ax.set_axisbelow(True)
    ax.tick_params(axis="both", length=0, pad=5, labelcolor=theme.ink2)


def category_labels(ax, theme: Theme, labels: list[str], fontsize: float = 9) -> None:
    ax.set_yticks(range(len(labels)))
    ax.set_yticklabels(labels)
    for t in ax.get_yticklabels():
        t.set_color(theme.ink)
        t.set_fontsize(fontsize)
    ax.set_ylim(len(labels) - 0.5, -0.5)


def value_label(ax, theme: Theme, text: str, x, y, dx: float = 6, dy: float = 0, ha="left", va="center", **kw):
    """Etiqueta directa en tinta de texto, con un fondo del color de la superficie que
    tapa la rejilla que pase por detrás."""
    ax.annotate(
        text,
        (x, y),
        xytext=(dx, dy),
        textcoords="offset points",
        ha=ha,
        va=va,
        fontsize=kw.pop("fontsize", 8),
        color=kw.pop("color", theme.ink2),
        annotation_clip=False,
        bbox=kw.pop("bbox", {"boxstyle": "square,pad=0.15", "fc": theme.surface, "ec": "none"}),
        **kw,
    )


def log_time_axis(axis, unit_us: float = 1.0, step: int = 1) -> None:
    """Eje logarítmico de tiempos con rótulos en µs, ms o s (uno de cada ``step`` décadas)."""
    axis.set_major_locator(ticker.LogLocator(base=10, numticks=15))
    axis.set_minor_locator(ticker.NullLocator())
    first = math.ceil(math.log10(axis.get_view_interval().min()) - 1e-9)

    def fmt(v, _):
        e = round(math.log10(v))
        return fmt_time(v * unit_us, 1) if (e - first) % step == 0 else ""

    axis.set_major_formatter(ticker.FuncFormatter(fmt))


def save(fig, path: Path) -> None:
    fit_bottom(fig)
    fig.savefig(path, dpi=DPI, metadata={"Software": None})
    plt.close(fig)


# --------------------------------------------------------------------------------------
# Catálogo
# --------------------------------------------------------------------------------------

KEM_ORDER = ["RSA-2048", "RSA-3072", "ECDH P-256", "X25519", "ML-KEM-768", "ML-KEM-1024", "X25519MLKEM768"]
SIG_ORDER = [
    "RSA-PSS-2048",
    "RSA-PSS-3072",
    "ECDSA P-256",
    "Ed25519",
    "ML-DSA-44",
    "ML-DSA-65",
    "ML-DSA-87",
    "ML-DSA-44+Ed25519",
]
KEM_OPS = ["keygen", "encaps", "decaps"]
SIG_OPS = ["keygen", "sign", "verify"]
OP_LABEL = {
    "keygen": "Generar claves",
    "encaps": "Encapsular",
    "decaps": "Desencapsular",
    "sign": "Firmar",
    "verify": "Verificar",
    "derive": "Derivar (ECDH)",
}
FAMILIES = ["Clásica", "Postcuántica", "Híbrida"]
# Papel de cada familia: la postcuántica es la protagonista; la híbrida, la opción
# recomendada; la clásica, la que se retira.
FAMILY_ROLE = {"Clásica": "base_soft", "Postcuántica": "accent", "Híbrida": "base"}


def family_color(theme: "Theme", family: str) -> str:
    return getattr(theme, FAMILY_ROLE[family])


def tls_colors(theme: "Theme") -> list[str]:
    """Key share, claves públicas y las tres clases de firma: las firmas, en magenta."""
    return [theme.base_soft, theme.base, theme.accent, theme.accent2, theme.accent3]
FAMILY_LABEL = {
    "Clásica": "Clásica (vulnerable a Shor)",
    "Postcuántica": "Postcuántica (NIST)",
    "Híbrida": "Híbrida (clásica + postcuántica)",
}
TLS_PARTS = [
    ("key_share", "Key share del servidor"),
    ("claves_publicas", "Claves públicas (hoja e intermedia)"),
    ("firmas_certificados", "Firmas de los 2 certificados"),
    ("certificate_verify", "Firma CertificateVerify"),
    ("scts", "2 SCT (Certificate Transparency)"),
]
# Esquemas que intervienen en cada configuración TLS: (KEM, firma de la cadena, firma de los SCT).
TLS_SCHEMES = {
    "X25519 + ECDSA P-256": ("X25519", "ECDSA P-256", "ECDSA P-256"),
    "X25519 + RSA-2048": ("X25519", "RSA-PSS-2048", "ECDSA P-256"),
    "X25519MLKEM768 + ECDSA P-256": ("X25519MLKEM768", "ECDSA P-256", "ECDSA P-256"),
    "ML-KEM-768 + ML-DSA-44": ("ML-KEM-768", "ML-DSA-44", "ML-DSA-44"),
    "ML-KEM-768 + ML-DSA-44 (SCT en ECDSA)": ("ML-KEM-768", "ML-DSA-44", "ECDSA P-256"),
    "ML-KEM-768 + ML-DSA-65": ("ML-KEM-768", "ML-DSA-65", "ML-DSA-65"),
    "ML-KEM-1024 + ML-DSA-87": ("ML-KEM-1024", "ML-DSA-87", "ML-DSA-87"),
}
# (esquema y operación en Python) → (algoritmo y operación en `openssl speed`, nota)
NATIVE_MAP = [
    ("ML-KEM-768", "keygen", "ML-KEM-768", "keygen", ""),
    ("ML-KEM-768", "encaps", "ML-KEM-768", "encaps", ""),
    ("ML-KEM-768", "decaps", "ML-KEM-768", "decaps", ""),
    ("ML-KEM-1024", "keygen", "ML-KEM-1024", "keygen", ""),
    ("ML-KEM-1024", "encaps", "ML-KEM-1024", "encaps", ""),
    ("ML-KEM-1024", "decaps", "ML-KEM-1024", "decaps", ""),
    ("X25519MLKEM768", "keygen", "X25519MLKEM768", "keygen", ""),
    ("X25519MLKEM768", "encaps", "X25519MLKEM768", "encaps", ""),
    ("X25519MLKEM768", "decaps", "X25519MLKEM768", "decaps", ""),
    ("X25519", "keygen", "X25519 (DHKEM)", "keygen", "OpenSSL mide DHKEM (RFC 9180)"),
    ("X25519", "encaps", "X25519 (DHKEM)", "encaps", "OpenSSL mide DHKEM (RFC 9180), que añade HKDF"),
    ("X25519", "decaps", "X25519 (ECDH)", "derive", "OpenSSL: solo la derivación"),
    ("ECDH P-256", "decaps", "ECDH P-256", "derive", "OpenSSL: solo la derivación"),
    ("RSA-2048", "encaps", "RSA-2048 (KEM RSASVE)", "encaps", "Python usa OAEP; OpenSSL, RSASVE"),
    ("RSA-2048", "decaps", "RSA-2048 (KEM RSASVE)", "decaps", "Python usa OAEP; OpenSSL, RSASVE"),
    ("RSA-PSS-2048", "keygen", "RSA-2048 (firma)", "keygen", ""),
    ("RSA-PSS-2048", "sign", "RSA-2048 (firma)", "sign", "Python usa PSS"),
    ("RSA-PSS-2048", "verify", "RSA-2048 (firma)", "verify", "Python usa PSS"),
    ("RSA-PSS-3072", "sign", "RSA-3072 (firma)", "sign", "Python usa PSS"),
    ("RSA-PSS-3072", "verify", "RSA-3072 (firma)", "verify", "Python usa PSS"),
    ("ML-DSA-44", "keygen", "ML-DSA-44", "keygen", ""),
    ("ML-DSA-44", "sign", "ML-DSA-44", "sign", ""),
    ("ML-DSA-44", "verify", "ML-DSA-44", "verify", ""),
    ("ML-DSA-65", "keygen", "ML-DSA-65", "keygen", ""),
    ("ML-DSA-65", "sign", "ML-DSA-65", "sign", ""),
    ("ML-DSA-65", "verify", "ML-DSA-65", "verify", ""),
    ("ML-DSA-87", "keygen", "ML-DSA-87", "keygen", ""),
    ("ML-DSA-87", "sign", "ML-DSA-87", "sign", ""),
    ("ML-DSA-87", "verify", "ML-DSA-87", "verify", ""),
    ("ECDSA P-256", "sign", "ECDSA P-256", "sign", ""),
    ("ECDSA P-256", "verify", "ECDSA P-256", "verify", ""),
    ("Ed25519", "sign", "Ed25519", "sign", ""),
    ("Ed25519", "verify", "Ed25519", "verify", ""),
]
NATIVE_FIGURE = [
    ("ML-KEM-768", "keygen"),
    ("ML-KEM-768", "encaps"),
    ("ML-KEM-768", "decaps"),
    ("X25519MLKEM768", "encaps"),
    ("X25519", "encaps"),
    ("ECDH P-256", "decaps"),
    ("ML-DSA-44", "sign"),
    ("ML-DSA-44", "verify"),
    ("ML-DSA-65", "sign"),
    ("ECDSA P-256", "sign"),
    ("ECDSA P-256", "verify"),
    ("Ed25519", "sign"),
    ("Ed25519", "verify"),
    ("RSA-PSS-2048", "sign"),
    ("RSA-PSS-2048", "verify"),
]
OPENSSL_ORDER = [
    "ML-KEM-512",
    "ML-KEM-768",
    "ML-KEM-1024",
    "X25519MLKEM768",
    "X25519 (DHKEM)",
    "X25519 (ECDH)",
    "ECDH P-256",
    "RSA-2048 (KEM RSASVE)",
    "RSA-3072 (KEM RSASVE)",
    "ML-DSA-44",
    "ML-DSA-65",
    "ML-DSA-87",
    "SLH-DSA-SHA2-128f",
    "SLH-DSA-SHA2-128s",
    "ECDSA P-256",
    "Ed25519",
    "RSA-2048 (firma)",
    "RSA-3072 (firma)",
]
AEAD_ORDER = ["AES-128-GCM", "AES-256-GCM", "ChaCha20-Poly1305"]
HASH_ORDER = ["SHA-256", "SHA-384", "SHA3-256"]
F_CASCADE = 1.2  # eficiencia de referencia de la corrección de errores en las curvas teóricas


# --------------------------------------------------------------------------------------
# Datos
# --------------------------------------------------------------------------------------

CSV_FILES = (
    "asymmetric",
    "sizes",
    "symmetric",
    "tls",
    "openssl",
    "shor_runs",
    "shor_counts",
    "shor_gates",
    "factoring",
    "bb84",
)


def load(out: Path) -> dict:
    d: dict = {}
    for name in CSV_FILES:
        path = out / f"{name}.csv"
        if not path.exists():
            continue
        try:
            dtype = {"N": str, "p": str, "q": str} if name == "factoring" else None
            df = pd.read_csv(path, dtype=dtype)
        except pd.errors.EmptyDataError:
            continue
        if len(df):
            d[name] = df
    for name in ("runs", "environment"):
        path = out / f"{name}.json"
        if path.exists():
            d[name] = json.loads(path.read_text())
    if "asymmetric" in d and "openssl" in d:
        pvn = python_vs_native(d["asymmetric"], d["openssl"])
        if len(pvn):
            d["python_vs_native"] = pvn
    return d


def python_vs_native(asym: pd.DataFrame, openssl: pd.DataFrame) -> pd.DataFrame:
    py = asym.set_index(["scheme", "op"])["mean_us"]
    nat = openssl.groupby(["algorithm", "op"])["us_per_op"].median()
    rows = []
    for scheme, op, alg, nop, note in NATIVE_MAP:
        if (scheme, op) in py.index and (alg, nop) in nat.index:
            p, n = float(py[(scheme, op)]), float(nat[(alg, nop)])
            rows.append(
                {
                    "scheme": scheme,
                    "op": op,
                    "native_algorithm": alg,
                    "native_op": nop,
                    "python_us": p,
                    "native_us": n,
                    "overhead": p / n,
                    "note": note,
                }
            )
    return pd.DataFrame(rows)


def means(asym: pd.DataFrame) -> dict[tuple[str, str], float]:
    """Tiempo medio por operación (µs) de cada (esquema, operación)."""
    return {(r.scheme, r.op): float(r.mean_us) for r in asym.itertuples()}


def tls_cpu(tls: pd.DataFrame, asym: pd.DataFrame | None) -> pd.DataFrame:
    """CPU criptográfica por handshake con los tiempos medidos en Python.

    Servidor: encapsular + firmar el CertificateVerify. Cliente: generar claves +
    desencapsular + verificar 3 firmas de la cadena (CertificateVerify, hoja e
    intermedia) y 2 SCT.
    """
    if asym is None:
        return tls.assign(server_cpu_us=np.nan, client_cpu_us=np.nan)
    m = means(asym)
    server, client = [], []
    for name in tls["config"]:
        kem, chain, sct = TLS_SCHEMES.get(name, (None, None, None))
        try:
            server.append(m[(kem, "encaps")] + m[(chain, "sign")])
            client.append(m[(kem, "keygen")] + m[(kem, "decaps")] + 3 * m[(chain, "verify")] + 2 * m[(sct, "verify")])
        except KeyError:
            server.append(np.nan)
            client.append(np.nan)
    return tls.assign(server_cpu_us=server, client_cpu_us=client)


def finite_threshold(n: int, k: int, f: float = F_CASCADE) -> float:
    """QBER a partir del cual ya no sale clave con n bits y una muestra de k."""
    lo, hi = 0.0, 0.5
    if bb84.finite_key_fraction(0.0, n, k, f) <= 0:
        return 0.0
    for _ in range(60):
        mid = (lo + hi) / 2
        if bb84.finite_key_fraction(mid, n, k, f) > 0:
            lo = mid
        else:
            hi = mid
    return lo


def bb84_theory_bits(n_qubits: float, qber: float, f: float = F_CASCADE, sample_fraction: float = 0.2) -> float:
    sifted = n_qubits / 2
    k = max(1, int(round(sample_fraction * sifted)))
    n = int(sifted - k)
    return n * bb84.finite_key_fraction(qber, n, k, f)


def qubits_for_bits(target: int, qber: float) -> float:
    lo, hi = 100.0, 1e9
    if bb84_theory_bits(hi, qber) < target:
        return float("nan")
    for _ in range(80):
        mid = math.sqrt(lo * hi)
        if bb84_theory_bits(mid, qber) >= target:
            hi = mid
        else:
            lo = mid
    return hi


def true_order(a: int, N: int) -> int:
    r, x = 1, a % N
    while x != 1:
        x = x * a % N
        r += 1
    return r


# --------------------------------------------------------------------------------------
# Figuras
# --------------------------------------------------------------------------------------


def fig_times(theme: Theme, d: dict, kind: str):
    asym = d["asymmetric"]
    df = asym[asym["kind"] == kind]
    order = KEM_ORDER if kind == "kem" else SIG_ORDER
    ops = KEM_OPS if kind == "kem" else SIG_OPS
    schemes = [s for s in order if s in set(df["scheme"])]
    n = len(schemes)
    top, bottom, row = 1.38, 0.78, 0.33
    fig = new_figure(theme, top + bottom + row * n)
    passes = int(df["passes"].max())
    if kind == "kem":
        header(
            fig,
            theme,
            "KEM e intercambio de claves: tiempo por operación",
            "Tiempo medio por operación en escala logarítmica (menos es mejor). Python 3.13 + cryptography, un núcleo.",
        )
    else:
        header(
            fig,
            theme,
            "Firmas digitales: tiempo por operación",
            "Tiempo medio por operación en escala logarítmica (menos es mejor). Python 3.13 + cryptography, un núcleo.",
        )
    fams = [f for f in FAMILIES if f in set(df["family"])]
    legend_row(fig, theme, [h_dot(theme, family_color(theme, f)) for f in fams], [FAMILY_LABEL[f] for f in fams], 0.78)
    axes = place_axes(fig, top=top, bottom=bottom, left=1.62, right=0.15, ncols=3, gap=0.42, sharey=True)
    vals = df["mean_us"].to_numpy()
    lo = math.floor(math.log10(vals.min()))
    hi = math.log10(vals.max()) + 1.25
    for j, (ax, op) in enumerate(zip(axes, ops)):
        style_axes(ax, theme, grid="x")
        ax.set_xscale("log")
        ax.set_xlim(10**lo, 10**hi)
        log_time_axis(ax.xaxis, step=2 if hi - lo > 4 else 1)
        sub = df[df["op"] == op].set_index("scheme")
        for i, s in enumerate(schemes):
            if s not in sub.index:
                continue
            r = sub.loc[s]
            color = family_color(theme, r["family"])
            ax.hlines(i, 10**lo, r["mean_us"], color=theme.grid, lw=PX, zorder=1)
            dot(ax, theme, [r["mean_us"]], [i], color)
            value_label(ax, theme, fmt_time(r["mean_us"]), r["mean_us"], i, dx=6)
        ax.set_title(OP_LABEL[op], pad=7)
        if j == 0:
            category_labels(ax, theme, schemes)
        else:
            ax.tick_params(labelleft=False)
    rsa = "RSA cifra un secreto con OAEP" if kind == "kem" else "RSA usa PSS"
    extra = (
        "«Encapsular» incluye deserializar la clave pública recibida; X25519 y P-256 actúan como ECDH efímero."
        if kind == "kem"
        else "Se firma un mensaje de 128 bytes; ML-DSA firma de forma aleatorizada («hedged»)."
    )
    footnote(
        fig,
        theme,
        f"Lotes de ≥ 1 ms con el recolector de basura desactivado; {passes} {'pasada' if passes == 1 else 'pasadas'} "
        "en orden aleatorio. "
        f"{rsa}.\n{extra}",
    )
    return fig


def fig_sizes(theme: Theme, d: dict):
    sizes = d["sizes"]
    kem = sizes[sizes["kind"] == "kem"].set_index("scheme")
    kem = kem.loc[[s for s in KEM_ORDER if s in kem.index]]
    sig_ = sizes[sizes["kind"] == "sig"].set_index("scheme")
    sig_ = sig_.loc[[s for s in SIG_ORDER if s in sig_.index]]
    row, top, mid, bottom = 0.29, 1.38, 0.62, 0.72
    H = top + row * (len(kem) + len(sig_)) + mid + bottom
    fig = new_figure(theme, H)
    header(
        fig,
        theme,
        "Tamaño de lo que viaja por la red",
        "Bytes de la clave pública y del encapsulado o la firma (menos es mejor). La clave privada no se transmite.",
    )
    c_pk, c_x = theme.base, theme.accent
    legend_row(fig, theme, [h_swatch(c_pk), h_swatch(c_x)], ["Clave pública", "Encapsulado (KEM) o firma"], 0.78)
    W = FIG_W
    left, right = 1.62, 0.75
    h_kem, h_sig = row * len(kem), row * len(sig_)
    ax1 = fig.add_axes((left / W, (bottom + h_sig + mid) / H, (W - left - right) / W, h_kem / H))
    ax2 = fig.add_axes((left / W, bottom / H, (W - left - right) / W, h_sig / H), sharex=ax1)
    xmax = float((sizes["pk"] + sizes["ct_or_sig"]).max()) * 1.04
    for ax, df, title in (
        (ax1, kem, "KEM: clave pública + encapsulado"),
        (ax2, sig_, "Firmas: clave pública + firma"),
    ):
        style_axes(ax, theme, grid="x")
        ax.set_xlim(0, xmax)
        category_labels(ax, theme, list(df.index))
        ax.set_title(title, pad=7)
        for i, (_, r) in enumerate(df.iterrows()):
            pk, x = float(r["pk"]), float(r["ct_or_sig"])
            add_bar(ax, 0, pk, i, c_pk, round_end=False, trim_end_pt=2 * PX)
            add_bar(ax, pk, pk + x, i, c_x)
            value_label(ax, theme, fmt_bytes(pk + x), pk + x, i, dx=5)
    ax1.tick_params(labelbottom=False)
    ax2.xaxis.set_major_formatter(ticker.FuncFormatter(lambda v, _: "0" if v == 0 else f"{num(v)}{NBSP}B"))
    footnote(
        fig,
        theme,
        "RSA: clave pública en SubjectPublicKeyInfo (DER). ECDSA P-256: punto sin comprimir y firma DER (70-72 B). "
        "Postcuánticas: tamaños de FIPS 203 y FIPS 204.",
    )
    return fig


def fig_tls(theme: Theme, d: dict):
    tls = d["tls"].reset_index(drop=True)
    n = len(tls)
    row, top, bottom = 0.36, 1.62, 0.72
    fig = new_figure(theme, top + bottom + row * n)
    header(
        fig,
        theme,
        "TLS 1.3: bytes criptográficos que envía el servidor en un handshake completo",
        "Key share, 2 claves públicas y 5 firmas (cadena de 2 certificados, CertificateVerify y 2 SCT). "
        "Es un modelo, no una captura de red.",
    )
    legend_row(
        fig,
        theme,
        [h_swatch(c) for c in tls_colors(theme)],
        [label for _, label in TLS_PARTS],
        0.78,
        ncol=3,
    )
    ax = place_axes(fig, top=top, bottom=bottom, left=2.72, right=0.62)[0]
    style_axes(ax, theme, grid="x")
    xmax = float(tls["server_bytes"].max()) * 1.04
    ax.set_xlim(0, xmax)
    category_labels(ax, theme, list(tls["config"]), fontsize=8.5)
    for i, r in tls.iterrows():
        x = 0.0
        parts = [(j, float(r[key])) for j, (key, _) in enumerate(TLS_PARTS) if float(r[key]) > 0]
        for p, (j, v) in enumerate(parts):
            last = p == len(parts) - 1
            add_bar(ax, x, x + v, i, tls_colors(theme)[j], round_end=last, trim_end_pt=0 if last else 2 * PX)
            x += v
        value_label(ax, theme, fmt_kb(x), x, i, dx=5)
    cw = tls_model.INITCWND_BYTES
    ax.axvline(cw, color=theme.ink2, lw=1.5 * PX, zorder=1)
    ax.annotate(
        f"Ventana inicial de TCP: 10 × 1448 B = {num(cw)} B",
        xy=(cw, 1),
        xycoords=("data", "axes fraction"),
        xytext=(5, 4),
        textcoords="offset points",
        ha="left",
        va="bottom",
        fontsize=8,
        color=theme.ink2,
    )
    ax.xaxis.set_major_formatter(ticker.FuncFormatter(lambda v, _: "0" if v == 0 else f"{num(v / 1000)}{NBSP}kB"))
    footnote(
        fig,
        theme,
        "No incluye nombres, extensiones ni la estructura de los certificados (1-3 kB más), ni la compresión de "
        "certificados.\nLo que supera la ventana inicial necesita al menos un viaje de ida y vuelta más.",
    )
    return fig


def fig_native(theme: Theme, d: dict):
    pvn = d["python_vs_native"].set_index(["scheme", "op"])
    rows = [k for k in NATIVE_FIGURE if k in pvn.index]
    n = len(rows)
    row, top, bottom = 0.29, 1.12, 0.62
    fig = new_figure(theme, top + bottom + row * n)
    header(
        fig,
        theme,
        "Python frente a «openssl speed»: el binding no es el cuello de botella",
        "Tiempo medio por operación, escala logarítmica. La cifra es el tiempo en Python dividido entre el de "
        "«openssl speed» (×1 = igual).",
    )
    native_c, python_c = theme.base, theme.accent
    legend_row(
        fig,
        theme,
        [h_dot(theme, native_c), h_dot(theme, python_c)],
        ["OpenSSL nativo («openssl speed»)", "Python («cryptography»)"],
        0.78,
    )
    ax = place_axes(fig, top=top, bottom=bottom, left=2.3, right=0.2)[0]
    style_axes(ax, theme, grid="x")
    ax.set_xscale("log")
    allv = np.concatenate([pvn.loc[rows, "python_us"].to_numpy(), pvn.loc[rows, "native_us"].to_numpy()])
    ax.set_xlim(10 ** math.floor(math.log10(allv.min())), 10 ** (math.log10(allv.max()) + 0.55))
    ax.xaxis.set_major_locator(ticker.LogLocator(base=10, subs=(1.0, 2.0, 5.0), numticks=15))
    ax.xaxis.set_minor_locator(ticker.NullLocator())
    ax.xaxis.set_major_formatter(ticker.FuncFormatter(lambda v, _: fmt_time(v, 1)))
    labels = []
    for i, key in enumerate(rows):
        r = pvn.loc[key]
        ax.plot([r["native_us"], r["python_us"]], [i, i], color=theme.axis, lw=2 * PX, zorder=2, solid_capstyle="butt")
        dot(ax, theme, [r["native_us"]], [i], native_c)
        dot(ax, theme, [r["python_us"]], [i], python_c)
        value_label(ax, theme, times(r["overhead"]), max(r["python_us"], r["native_us"]), i, dx=7)
        labels.append(f"{key[0]} · {OP_LABEL[key[1]].lower()}")
    category_labels(ax, theme, labels, fontsize=8.5)
    footnote(
        fig,
        theme,
        "Las dos usan OpenSSL 4.1.1, compilado por separado (el de la rueda de cryptography y el de Homebrew). "
        "Las diferencias,\nen los dos sentidos, dependen más de la compilación y de qué incluye cada medida que de Python.",
    )
    return fig


def fig_symmetric(theme: Theme, d: dict):
    sym = d["symmetric"]
    size = int(sym["size_bytes"].max())
    big = sym[sym["size_bytes"] == size].set_index("algorithm")
    groups = [
        ("Cifrado autenticado", [a for a in AEAD_ORDER if a in big.index]),
        ("Funciones hash", [a for a in HASH_ORDER if a in big.index]),
    ]
    row, top, bottom = 0.34, 1.05, 0.62
    n = max(len(g[1]) for g in groups)
    fig = new_figure(theme, top + bottom + row * n)
    header(
        fig,
        theme,
        "Criptografía simétrica: rendimiento con mensajes de 1 MiB",
        "Gigabytes por segundo cifrados o resumidos (más es mejor). Python 3.13 + cryptography, un núcleo.",
    )
    axes = place_axes(fig, top=top, bottom=bottom, left=1.55, right=0.5, ncols=2, gap=1.55, sharex=True)
    xmax = float(big["gb_per_s"].max()) * 1.05
    color = theme.accent
    for ax, (title, names) in zip(axes, groups):
        style_axes(ax, theme, grid="x")
        ax.set_xlim(0, xmax)
        category_labels(ax, theme, names)
        ax.set_ylim(n - 0.5, -0.5)
        ax.set_title(title, pad=7)
        for i, name in enumerate(names):
            v = float(big.loc[name, "gb_per_s"])
            add_bar(ax, 0, v, i, color)
            value_label(ax, theme, f"{num(v, 2)}{NBSP}GB/s", v, i, dx=5)
        ax.xaxis.set_major_formatter(ticker.FuncFormatter(lambda v, _: num(v)))
        ax.set_xlabel("GB/s", labelpad=4)
    footnote(fig, theme, "AES usa las instrucciones AES de la CPU. Grover reduciría AES-128 a unos 64 bits teóricos y AES-256 a unos 128.")
    return fig


def fig_shor_scaling(theme: Theme, d: dict):
    runs, fact = d["shor_runs"], d["factoring"]
    fig = new_figure(theme, 4.35)
    header(
        fig,
        theme,
        "Simular Shor frente a factorizar en un ordenador clásico",
        "Tiempo para encontrar los factores de N según su tamaño (izquierda) y memoria de la simulación "
        "(derecha), en escala logarítmica.",
    )
    c_shor, c_td, c_pb = theme.accent, theme.base, theme.base_soft
    legend_row(
        fig,
        theme,
        [h_line(c_shor, True, theme), h_line(c_td, True, theme), h_line(c_pb, True, theme), h_line(theme.ink2)],
        [
            "Shor simulado (Qiskit Aer, por base)",
            "División por tentativa",
            "Pollard–Brent (rho)",
            "Vector de estado teórico (16 B × 2^qubits)",
        ],
        0.78,
        ncol=4,
    )
    ax, ax2 = place_axes(fig, top=1.38, bottom=0.62, left=0.85, right=0.2, ncols=2, gap=1.0, ratios=[2.1, 1])
    style_axes(ax, theme, grid="y")
    ax.set_yscale("log")
    shor_t = runs.groupby("bits")["simulate_s"].median()
    series = [(shor_t, c_shor, "Shor simulado")]
    for method, color in (("División por tentativa", c_td), ("Pollard–Brent", c_pb)):
        g = fact[fact["method"] == method].groupby("bits")["seconds"].median()
        series.append((g, color, method))
    for s, color, label in series:
        ax.plot(s.index, s.values, "-", color=color, lw=2 * PX, zorder=3)
        dot(ax, theme, s.index, s.values, color, ms=DOT_MS - 1)
        value_label(ax, theme, label, s.index[-1], s.values[-1], dx=0, dy=9, ha="center", va="bottom", color=theme.ink)
    yv = np.concatenate([s.values for s, _, _ in series])
    ax.set_ylim(10 ** math.floor(math.log10(yv.min())), 10 ** (math.ceil(math.log10(yv.max())) + 0.3))
    ax.set_xlim(0, max(fact["bits"].max(), runs["bits"].max()) + 6)
    log_time_axis(ax.yaxis, unit_us=1e6, step=2)
    ax.set_xlabel("Bits de N", labelpad=4)
    if len(shor_t) >= 2:
        growth = (shor_t.iloc[-1] / shor_t.iloc[-2]) ** (1 / (shor_t.index[-1] - shor_t.index[-2]))
        b0, b1 = int(shor_t.index[-2]), int(shor_t.index[-1])
        growth_label = f"{times(growth)} de {b0} a {b1} bits" if b1 - b0 == 1 else f"{times(growth)} por bit, de {b0} a {b1} bits"
        value_label(
            ax,
            theme,
            growth_label,
            shor_t.index[-1],
            shor_t.values[-1],
            dx=10,
            dy=-2,
            ha="left",
            va="top",
        )
    style_axes(ax2, theme, grid="y")
    ax2.set_yscale("log")
    mem = runs.groupby("bits").agg(peak=("peak_rss_bytes", "max"), sv=("statevector_bytes", "max"))
    ax2.plot(mem.index, mem["sv"] / 2**20, "-", color=theme.ink2, lw=2 * PX, zorder=2)
    ax2.plot(mem.index, mem["peak"] / 2**20, "-", color=c_shor, lw=2 * PX, zorder=3)
    dot(ax2, theme, mem.index, mem["peak"] / 2**20, c_shor, ms=DOT_MS - 1)
    value_label(
        ax2, theme, "Pico de memoria\ndel proceso", mem.index[0], mem["peak"].iloc[0] / 2**20, dx=0, dy=9,
        ha="left", va="bottom", color=theme.ink,
    )
    ax2.set_xlim(mem.index.min() - 0.4, mem.index.max() + 0.4)
    ax2.xaxis.set_major_locator(ticker.MultipleLocator(1))
    ax2.yaxis.set_major_locator(ticker.LogLocator(base=10, numticks=12))
    ax2.yaxis.set_minor_locator(ticker.NullLocator())
    ax2.yaxis.set_major_formatter(ticker.FuncFormatter(lambda v, _: fmt_mib(v) if v >= 1 else f"{sig(v, 1)}{NBSP}MiB"))
    ax2.set_xlabel("Bits de N", labelpad=4)
    qubits = runs.groupby("bits")["qubits"].max()
    footnote(
        fig,
        theme,
        f"Shor «compilado»: el oráculo se construye clásicamente. Con n bits se simulan 3n qubits "
        f"(de {qubits.min()} a {qubits.max()}); cada bit más multiplica por 8 el vector de estado.\n"
        "Las líneas clásicas factorizan semiprimos aleatorios en Python puro; los primeros puntos son los mismos N que Shor.",
    )
    return fig


def fmt_mib(v: float) -> str:
    if v >= 1024:
        return f"{num(v / 1024)}{NBSP}GiB"
    if v >= 1:
        return f"{num(v)}{NBSP}MiB"
    return f"{num(v * 1024)}{NBSP}KiB"


def fig_shor_hist(theme: Theme, d: dict):
    counts = d["shor_counts"]
    Ns = [N for N in (15, 21) if N in set(counts["N"])]
    fig = new_figure(theme, 3.55)
    header(
        fig,
        theme,
        "Lo que mide el algoritmo de Shor",
        "Probabilidad de cada valor m del registro de conteo. Los picos están cerca de m = (s/r)·2^t: "
        "las fracciones continuas recuperan el orden r.",
    )
    legend_row(
        fig,
        theme,
        [h_swatch(theme.accent), h_swatch(theme.muted)],
        ["La medida revela r y los factores", "No los revela"],
        0.78,
    )
    axes = place_axes(fig, top=1.38, bottom=0.62, left=0.75, right=0.25, ncols=len(Ns), gap=0.6)
    for ax, N in zip(axes, Ns):
        sub = counts[counts["N"] == N]
        t, a = int(sub["t"].iloc[0]), int(sub["a"].iloc[0])
        r = true_order(a, N)
        style_axes(ax, theme, grid="y")
        ymax = float(sub["probability"].max()) * 1.3
        ax.set_ylim(0, ymax)
        ax.set_xlim(-0.03 * 2**t, 1.03 * 2**t)
        ax.set_title(f"N = {N}, a = {a}: {t} qubits de conteo, orden r = {r}", pad=7)
        sparse = len(sub) <= 16
        for row_ in sub.itertuples():
            color = theme.accent if row_.useful else theme.muted
            if sparse:
                add_bar(ax, 0, row_.probability, row_.m, color, horizontal=False, thickness_pt=12)
                frac = Fraction(int(row_.m), 2**t)
                value_label(
                    ax, theme, f"m = {row_.m}\n≈ {frac.numerator}/{frac.denominator}" if row_.m else "m = 0",
                    row_.m, row_.probability, dx=0, dy=4, ha="center", va="bottom", fontsize=7.5,
                )
            else:
                ax.vlines(row_.m, 0, row_.probability, color=color, lw=1.4 * PX, zorder=3)
        if not sparse:  # con muchos valores, se rotula solo el máximo de cada pico s/r
            probs = sub.set_index("m")["probability"]
            for s_ in range(r):
                near = probs[np.abs(probs.index.to_numpy() - s_ * 2**t / r) <= 2]
                if near.empty:
                    continue
                frac = Fraction(s_, r)
                text = "m = 0" if s_ == 0 else f"≈ {frac.numerator}/{frac.denominator}"
                value_label(
                    ax, theme, text, int(near.idxmax()), float(near.max()), dx=-2 if s_ == 0 else 0, dy=4,
                    ha="left" if s_ == 0 else "center", va="bottom", fontsize=7.5,
                )
        ax.xaxis.set_major_locator(ticker.MultipleLocator(2**t / 4))
        ax.xaxis.set_major_formatter(ticker.FuncFormatter(lambda v, _: num(v)))
        ax.yaxis.set_major_formatter(ticker.FuncFormatter(lambda v, _: pct(v, 0)))
        ax.set_xlabel(f"Valor medido m (de 0 a {num(2**t - 1)})", labelpad=4)
    shots = int(counts.groupby("N")["count"].sum().max())
    footnote(fig, theme, f"{num(shots)} shots por histograma en Qiskit Aer (vector de estado). m = 0 no aporta información.")
    return fig


def fig_bb84_qber(theme: Theme, d: dict):
    b = d["bb84"]
    e = b[b["sweep"] == "eve"]
    fig = new_figure(theme, 4.0)
    header(
        fig,
        theme,
        "BB84: un espía que intercepta y reenvía deja huella",
        "Tasa de error (QBER) que miden Alice y Bob según la fracción de qubits que intercepta Eve.",
    )
    c = theme.accent
    legend_row(
        fig,
        theme,
        [h_dot(theme, c), h_dot(theme, c, hollow=True), h_line(theme.ink2)],
        ["Simulación: se obtiene clave", "Simulación: el protocolo aborta", "Teoría: 25 % de lo interceptado"],
        0.78,
    )
    ax = place_axes(fig, top=1.22, bottom=0.62, left=0.8, right=0.3)[0]
    style_axes(ax, theme, grid="y")
    xs = np.linspace(0, 1, 50)
    ax.plot(xs, 0.25 * xs, color=theme.ink2, lw=2 * PX, zorder=2)
    for r in e.itertuples():
        dot(ax, theme, [r.eve_fraction], [r.qber_sample], c, hollow=bool(r.aborted))
    n = int(round(e["n_key"].mean()))
    k = int(round(e["n_sample"].mean()))
    q_star = finite_threshold(n, k)
    ax.axhline(q_star, color=theme.axis, lw=1.5 * PX, zorder=1)
    value_label(
        ax, theme, f"Umbral de aborto con {num(n)} bits para clave: {pct(q_star)}", 1.0, q_star,
        dx=0, dy=4, ha="right", va="bottom",
    )
    ax.set_xlim(-0.02, 1.02)
    ax.set_ylim(0, 0.3)
    ax.xaxis.set_major_formatter(ticker.FuncFormatter(lambda v, _: pct(v, 0)))
    ax.yaxis.set_major_formatter(ticker.FuncFormatter(lambda v, _: pct(v, 0)))
    ax.set_xlabel("Fracción de qubits interceptados por Eve", labelpad=4)
    ax.set_ylabel("QBER medido", labelpad=6)
    nq = int(e["n_qubits"].iloc[0])
    seeds = e.groupby("eve_fraction").size().max()
    footnote(
        fig,
        theme,
        f"{num(nq)} qubits por ejecución, {seeds} {'semilla' if seeds == 1 else 'semillas'} por punto, "
        "Qiskit Aer (stabilizer). "
        "El umbral sale del análisis de clave finita con f = 1,2.",
    )
    return fig


def fig_bb84_fraction(theme: Theme, d: dict):
    b = d["bb84"]
    r = b[b["sweep"] == "ruido"]
    n_sim = int(round(r["n_key"].mean()))
    k_sim = int(round(r["n_sample"].mean()))
    fig = new_figure(theme, 4.1)
    header(
        fig,
        theme,
        "BB84: cuánta clave secreta queda según el ruido del canal",
        "Bits de clave final por cada bit tamizado (más es mejor). Con pocos bits, la estadística se come la clave.",
    )
    curves = [
        (n_sim, k_sim, f"Teoría, {num(n_sim)} bits (como la simulación)"),
        (100_000, 25_000, "Teoría, 100 000 bits"),
        (1_000_000, 250_000, "Teoría, 1 000 000 bits"),
        (None, None, "Teoría, bits infinitos (asintótico)"),
    ]
    pts = r.groupby("depol").agg(q=("qber_sample", "mean"), frac=("final_bits", "sum"), nk=("n_key", "sum"))
    c_pts = theme.accent
    legend_row(
        fig,
        theme,
        [h_line(theme.ramp4[i]) for i in range(4)] + [h_dot(theme, c_pts)],
        [lbl for *_, lbl in curves] + ["Simulación (Qiskit Aer + Cascade)"],
        0.78,
        ncol=3,
    )
    ax = place_axes(fig, top=1.38, bottom=0.62, left=0.8, right=0.3)[0]
    style_axes(ax, theme, grid="y")
    qs = np.linspace(0, 0.13, 521)
    for (n, k, _), color in zip(curves, theme.ramp4):
        if n is None:
            ys = [bb84.asymptotic_key_fraction(q, F_CASCADE) for q in qs]
        else:
            ys = [bb84.finite_key_fraction(q, n, k, F_CASCADE) for q in qs]
        ax.plot(qs, ys, color=color, lw=2 * PX, zorder=2)
    dot(ax, theme, pts["q"], pts["frac"] / pts["nk"], c_pts)
    ax.set_xlim(0, 0.13)
    ax.set_ylim(0, 1.0)
    ax.xaxis.set_major_formatter(ticker.FuncFormatter(lambda v, _: pct(v, 0)))
    ax.yaxis.set_major_formatter(ticker.FuncFormatter(lambda v, _: num(v, 1)))
    ax.set_xlabel("QBER del canal (ruido despolarizante, sin espía)", labelpad=4)
    ax.set_ylabel("Clave final / bits tamizados", labelpad=6)
    footnote(
        fig,
        theme,
        "Teoría: análisis de clave finita simplificado (Tomamichel et al., 2012) con ε_sec = 10⁻¹⁰, ε_cor = 10⁻¹⁵ "
        "y fuga de corrección f = 1,2.",
    )
    return fig


def fig_bb84_length(theme: Theme, d: dict):
    b = d["bb84"]
    L = b[b["sweep"] == "longitud"]
    q = float(L["qber_theory"].iloc[0])
    fig = new_figure(theme, 4.0)
    header(
        fig,
        theme,
        "BB84: bits de clave final según los qubits enviados",
        f"Canal con un {pct(q, 0)} de QBER y sin espía. Por debajo de cierto tamaño, el protocolo no puede garantizar nada.",
    )
    c = theme.accent
    legend_row(
        fig,
        theme,
        [h_dot(theme, c), h_dot(theme, c, hollow=True), h_line(theme.ink2)],
        ["Simulación", "Simulación: aborta (0 bits)", "Teoría (clave finita, f = 1,2)"],
        0.78,
    )
    ax = place_axes(fig, top=1.22, bottom=0.62, left=0.9, right=0.3)[0]
    style_axes(ax, theme, grid="y")
    ax.set_xscale("log", base=2)
    xs = np.geomspace(L["n_qubits"].min() * 0.8, L["n_qubits"].max() * 1.25, 300)
    ax.plot(xs, [bb84_theory_bits(x, q) for x in xs], color=theme.ink2, lw=2 * PX, zorder=2)
    for r in L.itertuples():
        dot(ax, theme, [r.n_qubits], [r.final_bits], c, hollow=bool(r.aborted))
    ymax = max(float(L["final_bits"].max()), bb84_theory_bits(xs[-1], q)) * 1.08
    n256 = qubits_for_bits(256, q)
    ax.plot([n256], [256], "o", ms=4, mfc=theme.ink2, mec=theme.surface, mew=PX, zorder=5)
    ax.annotate(
        f"256 bits (una clave AES-256):\nhacen falta unos {num(round(n256, -2))} qubits",
        xy=(n256, 256),
        xytext=(xs[0] * 1.06, 0.3 * ymax),
        ha="left",
        va="bottom",
        fontsize=8,
        color=theme.ink2,
        linespacing=1.35,
        arrowprops={"arrowstyle": "-", "color": theme.axis, "lw": PX, "shrinkA": 3, "shrinkB": 4},
        bbox={"boxstyle": "square,pad=0.15", "fc": theme.surface, "ec": "none"},
    )
    ticks = sorted(set(int(v) for v in L["n_qubits"]))
    ax.set_xticks(ticks)
    ax.xaxis.set_minor_locator(ticker.NullLocator())
    ax.xaxis.set_major_formatter(ticker.FuncFormatter(lambda v, _: num(v)))
    ax.set_xlim(xs[0], xs[-1])
    ax.set_ylim(0, ymax)
    ax.yaxis.set_major_formatter(ticker.FuncFormatter(lambda v, _: num(v)))
    ax.set_xlabel("Qubits enviados por Alice", labelpad=4)
    ax.set_ylabel("Bits de clave final", labelpad=6)
    footnote(
        fig,
        theme,
        "La mitad de los qubits se descarta al cribar las bases y el 20 % de lo restante se publica para estimar el QBER.",
    )
    return fig


FIGURES: list[tuple[str, Callable, tuple[str, ...]]] = [
    ("kem_times", lambda t, d: fig_times(t, d, "kem"), ("asymmetric",)),
    ("signature_times", lambda t, d: fig_times(t, d, "sig"), ("asymmetric",)),
    ("sizes", fig_sizes, ("sizes",)),
    ("tls_bytes", fig_tls, ("tls",)),
    ("python_vs_native", fig_native, ("python_vs_native",)),
    ("symmetric", fig_symmetric, ("symmetric",)),
    ("shor_scaling", fig_shor_scaling, ("shor_runs", "factoring")),
    ("shor_histogram", fig_shor_hist, ("shor_counts",)),
    ("bb84_qber", fig_bb84_qber, ("bb84",)),
    ("bb84_key_fraction", fig_bb84_fraction, ("bb84",)),
    ("bb84_key_length", fig_bb84_length, ("bb84",)),
]


# --------------------------------------------------------------------------------------
# Tablas Markdown
# --------------------------------------------------------------------------------------


def md_table(headers: list[str], rows: list[list[str]], align: str) -> str:
    sep = {"l": ":---", "r": "---:", "c": ":---:"}
    lines = ["| " + " | ".join(headers) + " |", "| " + " | ".join(sep[a] for a in align) + " |"]
    lines += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    return "\n".join(lines)


def yes_no(v) -> str:
    return "Sí" if bool(v) else "No"


def table_env(d: dict) -> str:
    e, runs = d.get("environment", {}), d.get("runs", {})
    if not e:
        return "_Sin datos del entorno: ejecuta `python -m pqcbench all`._"
    pk = e.get("packages", {})
    power = e.get("power", {}) or {}
    lpm = power.get("low_power_mode")
    drift = e.get("drift")
    rows = [
        [
            "Equipo",
            f"{e.get('hw_model') or '—'} · {e.get('cpu') or '—'} · {e.get('performance_cores') or '?'} núcleos de "
            f"rendimiento y {e.get('efficiency_cores') or '?'} de eficiencia · {num(e.get('memory_gb'))} GiB",
        ],
        ["Sistema", f"macOS {e.get('macos')} ({e.get('machine')})" if e.get("macos") else e.get("platform", "—")],
        [
            "Alimentación",
            f"{power.get('source') or '—'} · modo de bajo consumo: "
            + ("sí" if lpm else "no" if lpm is not None else "—"),
        ],
        ["Python", e.get("python", "—")],
        [
            "Bibliotecas",
            f"cryptography {pk.get('cryptography')} ({e.get('pyca_openssl')}) · Qiskit {pk.get('qiskit')} · "
            f"Qiskit Aer {pk.get('qiskit-aer')} · NumPy {pk.get('numpy')}",
        ],
        ["OpenSSL nativo", (runs.get("openssl") or {}).get("version", "no disponible")],
        [
            "Perfil",
            ", ".join(f"{k}: {v['mode']}" for k, v in runs.items() if isinstance(v, dict) and "mode" in v)
            + f" · semilla {e.get('seed')}",
        ],
    ]
    if drift:
        rows.append(
            [
                "Deriva (X25519 nativo)",
                f"{num(drift['start_ops_per_s'])} ops/s al empezar y {num(drift['end_ops_per_s'])} al acabar "
                f"({'+' if drift['change'] >= 0 else '−'}{num(abs(100 * drift['change']), 1)}{NBSP}%)",
            ]
        )
    rows.append(["Fecha", e.get("timestamp", "—")[:10]])
    rows.append(["Huella del código de medición (SHA-256 de `src/`, sin `report.py`)", f"`{e.get('source_sha256', '')[:16]}`"])
    return md_table(["", "Valor"], rows, "ll")


def _asym_table(d: dict, kind: str) -> str:
    asym, sizes = d["asymmetric"], d.get("sizes")
    order = KEM_ORDER if kind == "kem" else SIG_ORDER
    ops = KEM_OPS if kind == "kem" else SIG_OPS
    m = means(asym)
    meta = asym.drop_duplicates("scheme").set_index("scheme")
    sz = sizes.set_index("scheme") if sizes is not None else None
    rows = []
    for s in order:
        if s not in meta.index:
            continue
        r = [s, meta.loc[s, "family"], yes_no(meta.loc[s, "quantum_safe"])]
        r += [fmt_time(m.get((s, op), float("nan"))) for op in ops]
        if sz is not None and s in sz.index:
            r += [num(sz.loc[s, "pk"]), num(sz.loc[s, "ct_or_sig"])]
        else:
            r += ["—", "—"]
        rows.append(r)
    sub = asym[asym["kind"] == kind]
    passes = int(sub["passes"].max())
    spread = sub["pass_spread"]
    headers = ["Esquema", "Familia", "¿Resiste a Shor?"] + [OP_LABEL[o] for o in ops]
    headers += ["Clave pública (B)", "Encapsulado (B)" if kind == "kem" else "Firma (B)"]
    note = (
        f"\n\n<sub>Tiempo medio por operación (tiempo total entre número de operaciones), medido en lotes de "
        f"≥ 1 ms; una mediana de {num(int(sub['n_samples'].median()))} lotes por operación"
    )
    if passes > 1:
        worst = sub.loc[spread.idxmax()]
        note += (
            f"; {passes} pasadas en orden aleatorio. Dispersión entre pasadas: mediana {pct(spread.median())}, "
            f"máxima {pct(spread.max())} ({worst['scheme']}, {OP_LABEL[worst['op']].lower()})"
        )
    note += ".</sub>"
    return md_table(headers, rows, "lll" + "r" * (len(headers) - 3)) + note


def table_tls(d: dict) -> str:
    tls = tls_cpu(d["tls"], d.get("asymmetric"))
    base = float(tls["server_bytes"].iloc[0])
    rows = []
    for r in tls.itertuples():
        rows.append(
            [
                r.config,
                f"{num(r.client_key_share)} / {num(r.key_share)}",
                num(r.server_bytes),
                times(r.server_bytes / base),
                f"{yes_no(r.fits_initcwnd)} ({r.tcp_segments} {'segmento' if r.tcp_segments == 1 else 'segmentos'})",
                fmt_time(r.server_cpu_us, 2),
                fmt_time(r.client_cpu_us, 2),
            ]
        )
    return md_table(
        [
            "Configuración",
            "Key share cliente / servidor (B)",
            "Bytes del servidor",
            "Frente a la primera",
            "¿Cabe en la ventana inicial (14 480 B)?",
            "CPU del servidor",
            "CPU del cliente",
        ],
        rows,
        "lrrrlrr",
    ) + (
        "\n\n<sub>CPU: tiempos medios medidos en Python. Servidor: encapsular y firmar el CertificateVerify. "
        "Cliente: generar claves, desencapsular y verificar 5 firmas (CertificateVerify, 2 certificados y 2 SCT).</sub>"
    )


def table_native(d: dict) -> str:
    pvn = d["python_vs_native"]
    rows = [
        [r.scheme, OP_LABEL[r.op], fmt_time(r.native_us), fmt_time(r.python_us), times(r.overhead), r.note or ""]
        for r in pvn.itertuples()
    ]
    return md_table(["Esquema", "Operación", "OpenSSL nativo", "Python", "Sobrecarga", "Nota"], rows, "llrrrl") + (
        f"\n\n<sub>Sobrecarga mediana del binding: {times(float(pvn['overhead'].median()))}.</sub>"
    )


def table_openssl(d: dict) -> str:
    o = d["openssl"]
    o = o[o["kind"] != "rsa"]
    piv = o.groupby(["algorithm", "op"])["us_per_op"].median()
    algs = [a for a in OPENSSL_ORDER if a in set(o["algorithm"])]
    algs += sorted(set(o["algorithm"]) - set(algs))
    rows = []
    for a in algs:

        def get(*ops):
            for op in ops:
                if (a, op) in piv.index:
                    return fmt_time(float(piv[(a, op)]))
            return "—"

        rows.append([a, get("keygen"), get("encaps", "sign"), get("decaps", "verify", "derive")])
    version = (d.get("runs", {}).get("openssl") or {}).get("version", "OpenSSL")
    return md_table(
        ["Algoritmo", "Generar claves", "Encapsular / firmar", "Desencapsular / verificar / derivar"], rows, "lrrr"
    ) + f"\n\n<sub>{version}, `openssl speed -elapsed -mr`, un proceso.</sub>"


def table_sym(d: dict) -> str:
    sym = d["symmetric"]
    sizes = sorted(sym["size_bytes"].unique())
    piv = sym.set_index(["algorithm", "size_bytes"])["gb_per_s"]
    info = sym.drop_duplicates("algorithm").set_index("algorithm")
    rows = []
    for a in AEAD_ORDER + HASH_ORDER:
        if a not in info.index:
            continue
        rows.append(
            [a, info.loc[a, "kind"], info.loc[a, "quantum_note"]]
            + [num(float(piv[(a, s)]), 2) if (a, s) in piv.index else "—" for s in sizes]
        )
    heads = [f"{s // 1024} KiB (GB/s)" if s < 2**20 else f"{s // 2**20} MiB (GB/s)" for s in sizes]
    return md_table(["Algoritmo", "Tipo", "Seguridad frente a Grover"] + heads, rows, "lll" + "r" * len(sizes))


def table_shor(d: dict) -> str:
    runs = d["shor_runs"]
    g = runs.groupby("N").agg(
        bits=("bits", "first"),
        qubits=("qubits", "first"),
        bases=("a", "count"),
        succ=("success_prob", "mean"),
        sim=("simulate_s", "median"),
        sv=("statevector_bytes", "first"),
        peak=("peak_rss_bytes", "max"),
    )
    rows = [
        [
            str(int(N)),
            str(int(r.bits)),
            str(int(r.qubits)),
            str(int(r.bases)),
            pct(r.succ, 0),
            fmt_time(r.sim * 1e6, 2),
            fmt_mib(r.sv / 2**20),
            fmt_mib(r.peak / 2**20),
        ]
        for N, r in g.iterrows()
    ]
    return md_table(
        ["N", "Bits", "Qubits", "Bases probadas", "Éxito por shot", "Simulación por base", "Vector de estado", "Pico de memoria"],
        rows,
        "rrrrrrrr",
    ) + "\n\n<sub>Éxito por shot: fracción de medidas cuyo orden r da un factor no trivial (media sobre las bases probadas).</sub>"


def table_shor_gates(d: dict) -> str:
    g = d["shor_gates"]
    rows = [
        [str(r.N), str(r.qubits_multiplier), num(r.cx), num(r.total_gates), num(r.depth), str(r.multipliers_in_circuit)]
        for r in g.itertuples()
    ]
    return md_table(
        ["N", "Qubits del multiplicador", "CNOT", "Puertas en total", "Profundidad", "Multiplicadores en el circuito"],
        rows,
        "rrrrrr",
    ) + "\n\n<sub>Un multiplicador controlado sintetizado como matriz densa (puertas cx, rz, sx y x). No es una estimación de recursos de Shor.</sub>"


def table_factoring(d: dict) -> str:
    f = d["factoring"]
    f = f[f["bits"] >= 12]
    piv = f.groupby(["bits", "method"])["seconds"].median().unstack()
    example = f.groupby("bits")["N"].first()
    rows = []
    for bits, r in piv.iterrows():
        rows.append(
            [
                str(bits),
                num(int(example[bits])),
                fmt_time(r.get("División por tentativa", float("nan")) * 1e6, 2),
                fmt_time(r.get("Pollard–Brent", float("nan")) * 1e6, 2),
            ]
        )
    return md_table(["Bits de N", "Ejemplo de N", "División por tentativa", "Pollard–Brent"], rows, "rrrr") + (
        "\n\n<sub>Mediana sobre semiprimos aleatorios con dos factores de tamaño parecido, Python puro y un núcleo.</sub>"
    )


def ec_f(b: pd.DataFrame) -> pd.Series:
    """Eficiencia de la corrección de errores: bits que revela Cascade / (n·h(QBER real de la clave)).

    1 es el límite de Shannon. No cuenta los bits de la verificación por hash, y queda en
    NaN cuando no hubo corrección (aborto previo o clave sin errores).
    """
    leak = b["ec_leak_bits"] - bb84.VERIFY_BITS
    ideal = b["n_key"] * b["qber_key_true"].map(bb84.h2)
    return (leak / ideal).where((b["ec_leak_bits"] > 0) & (b["qber_key_true"] > 0))


def table_bb84(d: dict) -> str:
    b = d["bb84"].assign(f_true=lambda x: ec_f(x))
    picks = [
        ("Sin espía ni ruido", "ruido", 0.0, 0.0),
        ("Ruido λ = 0,04", "ruido", 0.0, 0.04),
        ("Ruido λ = 0,10", "ruido", 0.0, 0.10),
        ("Ruido λ = 0,16", "ruido", 0.0, 0.16),
        ("Eve intercepta el 10 %", "eve", 0.1, 0.0),
        ("Eve intercepta el 30 %", "eve", 0.3, 0.0),
        ("Eve intercepta el 100 %", "eve", 1.0, 0.0),
    ]
    rows = []
    for label, sweep, eve, depol in picks:
        sub = b[(b["sweep"] == sweep) & np.isclose(b["eve_fraction"], eve) & np.isclose(b["depol"], depol)]
        if sub.empty:
            continue
        r = sub.iloc[0]
        f = "—" if pd.isna(r["f_true"]) else num(r["f_true"], 2)
        result = "Aborta" if r["aborted"] else ("Claves idénticas" if r["keys_match"] else "Claves distintas")
        rows.append(
            [
                label,
                pct(r["qber_theory"]),
                pct(r["qber_sample"]),
                num(r["n_key"]),
                f,
                num(r["final_bits"]),
                result,
            ]
        )
    nq = int(b[b["sweep"] == "eve"]["n_qubits"].iloc[0])
    return md_table(
        ["Escenario", "QBER teórico", "QBER medido", "Bits para clave", "Eficiencia de la CE (f)", "Bits finales", "Resultado"],
        rows,
        "lrrrrrl",
    ) + (
        f"\n\n<sub>{num(nq)} qubits enviados por ejecución; primera semilla de cada escenario. f = bits que revela "
        "Cascade / (n·h(QBER real de la clave)), sin contar los 64 de la verificación; 1 sería el límite de Shannon.</sub>"
    )


def table_bb84_length(d: dict) -> str:
    b = d["bb84"]
    L = b[b["sweep"] == "longitud"]
    g = L.groupby("n_qubits").agg(
        sifted=("n_sifted", "mean"), final=("final_bits", "mean"), aborted=("aborted", "mean"), q=("qber_sample", "mean")
    )
    rows = [
        [num(n), num(r.sifted), pct(r.q, 2), num(r.final), num(r.final / n, 3), pct(r.aborted, 0)]
        for n, r in g.iterrows()
    ]
    return md_table(
        ["Qubits enviados", "Bits tamizados", "QBER medido", "Bits finales (media)", "Bits finales por qubit", "Ejecuciones abortadas"],
        rows,
        "rrrrrr",
    )


TABLES: list[tuple[str, Callable[[dict], str], tuple[str, ...]]] = [
    ("env", table_env, ("environment",)),
    ("kem", lambda d: _asym_table(d, "kem"), ("asymmetric",)),
    ("sig", lambda d: _asym_table(d, "sig"), ("asymmetric",)),
    ("tls", table_tls, ("tls",)),
    ("native", table_native, ("python_vs_native",)),
    ("openssl", table_openssl, ("openssl",)),
    ("sym", table_sym, ("symmetric",)),
    ("shor", table_shor, ("shor_runs",)),
    ("shor_gates", table_shor_gates, ("shor_gates",)),
    ("factoring", table_factoring, ("factoring",)),
    ("bb84", table_bb84, ("bb84",)),
    ("bb84_length", table_bb84_length, ("bb84",)),
]


# --------------------------------------------------------------------------------------
# Resumen numérico (para citar cifras en el texto sin copiarlas a mano)
# --------------------------------------------------------------------------------------


def make_summary(d: dict) -> dict:
    s: dict = {}
    if "asymmetric" in d:
        m = means(d["asymmetric"])
        s["mean_us"] = {f"{k[0]} · {k[1]}": round(v, 3) for k, v in sorted(m.items())}

        def ratio(a, b):
            return round(m[a] / m[b], 3) if a in m and b in m else None

        s["ratios"] = {
            "ML-KEM-768/X25519 keygen": ratio(("ML-KEM-768", "keygen"), ("X25519", "keygen")),
            "ML-KEM-768/X25519 encaps": ratio(("ML-KEM-768", "encaps"), ("X25519", "encaps")),
            "ML-KEM-768/X25519 decaps": ratio(("ML-KEM-768", "decaps"), ("X25519", "decaps")),
            "X25519MLKEM768/X25519 encaps": ratio(("X25519MLKEM768", "encaps"), ("X25519", "encaps")),
            "RSA-2048/ML-KEM-768 decaps": ratio(("RSA-2048", "decaps"), ("ML-KEM-768", "decaps")),
            "RSA-2048/ML-KEM-768 keygen": ratio(("RSA-2048", "keygen"), ("ML-KEM-768", "keygen")),
            "ML-DSA-44/ECDSA sign": ratio(("ML-DSA-44", "sign"), ("ECDSA P-256", "sign")),
            "ML-DSA-44/ECDSA verify": ratio(("ML-DSA-44", "verify"), ("ECDSA P-256", "verify")),
            "ML-DSA-44/Ed25519 sign": ratio(("ML-DSA-44", "sign"), ("Ed25519", "sign")),
            "ML-DSA-44/Ed25519 verify": ratio(("ML-DSA-44", "verify"), ("Ed25519", "verify")),
            "ML-DSA-65/ECDSA sign": ratio(("ML-DSA-65", "sign"), ("ECDSA P-256", "sign")),
            "RSA-PSS-2048/ML-DSA-44 sign": ratio(("RSA-PSS-2048", "sign"), ("ML-DSA-44", "sign")),
            "RSA-PSS-2048/ML-DSA-44 verify": ratio(("RSA-PSS-2048", "verify"), ("ML-DSA-44", "verify")),
        }
        sub = d["asymmetric"]
        s["pass_spread"] = {"median": round(float(sub["pass_spread"].median()), 4), "max": round(float(sub["pass_spread"].max()), 4)}
    if "sizes" in d:
        z = d["sizes"].set_index("scheme")
        s["wire_bytes"] = {k: int(z.loc[k, "pk"] + z.loc[k, "ct_or_sig"]) for k in z.index}
    if "tls" in d:
        t = tls_cpu(d["tls"], d.get("asymmetric")).set_index("config")
        s["tls"] = {
            k: {
                "server_bytes": int(t.loc[k, "server_bytes"]),
                "fits_initcwnd": bool(t.loc[k, "fits_initcwnd"]),
                "server_cpu_us": None if pd.isna(t.loc[k, "server_cpu_us"]) else round(float(t.loc[k, "server_cpu_us"]), 2),
                "client_cpu_us": None if pd.isna(t.loc[k, "client_cpu_us"]) else round(float(t.loc[k, "client_cpu_us"]), 2),
            }
            for k in t.index
        }
    if "python_vs_native" in d:
        p = d["python_vs_native"]
        s["binding_overhead"] = {
            "median": round(float(p["overhead"].median()), 3),
            "min": round(float(p["overhead"].min()), 3),
            "max": round(float(p["overhead"].max()), 3),
        }
    if "openssl" in d:
        o = d["openssl"]
        s["native_us"] = {f"{r.algorithm} · {r.op}": round(float(r.us_per_op), 3) for r in o.itertuples() if r.kind != "rsa"}
    if "symmetric" in d:
        y = d["symmetric"]
        big = y[y["size_bytes"] == y["size_bytes"].max()].set_index("algorithm")["gb_per_s"]
        s["symmetric_gbps_1MiB"] = {k: round(float(v), 3) for k, v in big.items()}
        if {"AES-128-GCM", "AES-256-GCM"} <= set(big.index):
            s["aes256_vs_aes128_slowdown"] = round(float(big["AES-128-GCM"] / big["AES-256-GCM"]), 3)
    if "shor_runs" in d:
        r = d["shor_runs"]
        g = r.groupby("bits").agg(
            sim=("simulate_s", "median"), qubits=("qubits", "max"), peak=("peak_rss_bytes", "max"), succ=("success_prob", "mean")
        )
        s["shor"] = {
            int(b): {
                "simulate_s": round(float(x.sim), 4),
                "qubits": int(x.qubits),
                "peak_mib": round(float(x.peak) / 2**20, 1),
                "success": round(float(x.succ), 3),
            }
            for b, x in g.iterrows()
        }
        s["shor_N"] = sorted(int(n) for n in r["N"].unique())
    if "factoring" in d:
        f = d["factoring"]
        s["factoring_s"] = {
            f"{int(b)} · {m}": round(float(v), 6) for (b, m), v in f.groupby(["bits", "method"])["seconds"].median().items()
        }
    if "bb84" in d:
        b = d["bb84"]
        e = b[b["sweep"] == "eve"]
        L = b[b["sweep"] == "longitud"]
        n = int(round(e["n_key"].mean()))
        k = int(round(e["n_sample"].mean()))
        ok = b[~b["aborted"]]
        s["bb84"] = {
            "qber_full_eve": round(float(e[np.isclose(e["eve_fraction"], 1.0)]["qber_sample"].mean()), 4),
            "threshold_for_n": {"n": n, "k": k, "qber": round(finite_threshold(n, k), 4)},
            "asymptotic_threshold_f1.2": round(finite_threshold(10**12, 10**12), 4),
            "ec_efficiency_median": round(float(ec_f(ok).median()), 3) if ec_f(ok).notna().any() else None,
            "ec_efficiency_range": [round(float(ec_f(ok).min()), 3), round(float(ec_f(ok).max()), 3)]
            if ec_f(ok).notna().any()
            else None,
            "all_keys_match": bool(ok["keys_match"].all()) if len(ok) else None,
            "qubits_for_256_bits_theory": round(qubits_for_bits(256, float(L["qber_theory"].iloc[0])), -1) if len(L) else None,
            "final_bits_by_length": {int(n_): float(v) for n_, v in L.groupby("n_qubits")["final_bits"].mean().items()},
            "runs": int(len(b)),
        }
    return s


# --------------------------------------------------------------------------------------
# Punto de entrada
# --------------------------------------------------------------------------------------


def inject(readme: Path, tables: dict[str, str]) -> list[str]:
    """Sustituye el contenido entre ``<!-- RESULTS:clave:start -->`` y ``…:end -->``."""
    text = readme.read_text()
    updated = []
    for key, md in tables.items():
        pattern = re.compile(rf"(<!-- RESULTS:{re.escape(key)}:start -->)(.*?)(<!-- RESULTS:{re.escape(key)}:end -->)", re.S)
        if pattern.search(text):
            text = pattern.sub(lambda m, md=md: f"{m.group(1)}\n{md.strip()}\n{m.group(3)}", text)
            updated.append(key)
    readme.write_text(text)
    return updated


def build(out: Path, readme: Path | None = None) -> dict:
    d = load(out)
    figdir = out / "figures"
    figdir.mkdir(parents=True, exist_ok=True)
    made = []
    for name, fn, needs in FIGURES:
        if all(k in d for k in needs):
            for theme in THEMES:
                save(fn(theme, d), figdir / f"{name}{theme.suffix}.png")
            made.append(name)
    tables = {key: fn(d) for key, fn, needs in TABLES if all(k in d for k in needs)}
    (out / "tables.md").write_text(
        "# Tablas generadas\n\n" + "\n\n".join(f"## {k}\n\n{v}" for k, v in tables.items()) + "\n"
    )
    summary = make_summary(d)
    (out / "summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n")
    print(f"\nInforme: {len(made)} figuras (claro y oscuro) en {figdir}, {len(tables)} tablas en {out / 'tables.md'}")
    if readme is not None:
        if readme.exists():
            updated = inject(readme, tables)
            print(f"README actualizado: {', '.join(updated) if updated else 'no se encontraron marcadores'}")
        else:
            print(f"AVISO: no existe {readme}; no se inyectan tablas")
    return summary
