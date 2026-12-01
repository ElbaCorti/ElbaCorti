#!/usr/bin/env python3
"""
Genera una tarjeta Bento SVG en paleta rosa pastel con el calendario anual
de contribuciones de GitHub para ElbaCorti (assets/contributions-calendar.svg).

Funciona sin dependencias externas (solo librería estándar de Python 3).
"""

import datetime
import json
import os
import re
import urllib.request
from xml.sax.saxutils import escape

USERNAME = os.environ.get("GH_USERNAME", "ElbaCorti")
TOKEN = os.environ.get("CONTRIB_TOKEN", "").strip()
ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUTPUT_PATH = os.path.join(ROOT_DIR, "assets", "contributions-calendar.svg")

FONT_STACK = "'Segoe UI', -apple-system, BlinkMacSystemFont, 'Helvetica Neue', Arial, sans-serif"

MONTHS_ES = {
    1: "Ene", 2: "Feb", 3: "Mar", 4: "Abr", 5: "May", 6: "Jun",
    7: "Jul", 8: "Ago", 9: "Sep", 10: "Oct", 11: "Nov", 12: "Dic",
}

# Paleta aesthetic girly: nivel 0 (vacío) -> nivel 4 (máxima actividad)
LEVEL_COLORS = {
    0: "#fff7fa",
    1: "#f9a8d4",
    2: "#f472b6",
    3: "#db2777",
    4: "#831843",
}
LEVEL_STROKES = {
    0: "#fbcfe8",
    1: "#f472b6",
    2: "#ec4899",
    3: "#be185d",
    4: "#500724",
}


def fetch_via_graphql(username: str, token: str):
    """Consulta la API GraphQL de GitHub (incluye privadas si el token tiene read:user)."""
    query = """
    query($login: String!) {
      user(login: $login) {
        contributionsCollection {
          contributionCalendar {
            totalContributions
            weeks {
              contributionDays {
                date
                contributionCount
                contributionLevel
              }
            }
          }
        }
      }
    }
    """
    level_map = {
        "NONE": 0,
        "FIRST_QUARTILE": 1,
        "SECOND_QUARTILE": 2,
        "THIRD_QUARTILE": 3,
        "FOURTH_QUARTILE": 4,
    }
    payload = json.dumps({"query": query, "variables": {"login": username}}).encode("utf-8")
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=payload,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "ElbaCorti-Profile-Calendar",
        },
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        data = json.loads(resp.read().decode("utf-8"))

    cal = data["data"]["user"]["contributionsCollection"]["contributionCalendar"]
    total = int(cal["totalContributions"])
    days = []
    for week in cal["weeks"]:
        for d in week["contributionDays"]:
            days.append((d["date"], level_map.get(d["contributionLevel"], 0)))
    return total, days


def fetch_via_public_page(username: str):
    """Lee el calendario oficial de contribuciones de github.com/users/<user>/contributions."""
    url = f"https://github.com/users/{username}/contributions"
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (compatible; ElbaCorti-Profile-Calendar)",
            "Accept": "text/html",
        },
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        html = resp.read().decode("utf-8", errors="replace")

    total_match = re.search(r"([\d,\.]+)\s+contributions\s+in\s+the\s+last\s+year", html)
    total = int(re.sub(r"[^\d]", "", total_match.group(1))) if total_match else 0

    cells = re.findall(r'data-date="(\d{4}-\d{2}-\d{2})"[^>]*data-level="(\d)"', html)
    days = sorted(((d, int(lvl)) for d, lvl in cells), key=lambda x: x[0])
    return total, days


def sparkle(cx, cy, r=5.5, fill="#ec4899", opacity=0.75):
    ir = r * 0.28
    pts = [
        f"{cx},{cy-r}", f"{cx+ir},{cy-ir}", f"{cx+r},{cy}", f"{cx+ir},{cy+ir}",
        f"{cx},{cy+r}", f"{cx-ir},{cy+ir}", f"{cx-r},{cy}", f"{cx-ir},{cy-ir}",
    ]
    return f'<polygon points="{" ".join(pts)}" fill="{fill}" opacity="{opacity}"/>'


def build_calendar_svg(total: int, days: list):
    """Renderiza una tarjeta Bento de 900x218 con el heatmap anual en tonos rosa/magenta."""
    # Agrupar por semanas (domingo=0 .. sábado=6, igual que GitHub)
    weeks = []
    current_week = {}
    for date_str, level in days:
        dt = datetime.date.fromisoformat(date_str)
        # En Python weekday(): lun=0..dom=6 -> convertir a dom=0..sab=6
        dow = (dt.weekday() + 1) % 7
        if dow == 0 and current_week:
            weeks.append(current_week)
            current_week = {}
        current_week[dow] = (dt, level)
    if current_week:
        weeks.append(current_week)

    # Limitar a las últimas 53 semanas para mantener simetría exacta en 900px
    weeks = weeks[-53:]
    num_weeks = len(weeks)

    grid_x0 = 64.0
    grid_y0 = 78.0
    cell_size = 11.4
    col_step = 15.15
    row_step = 14.6

    rects = []
    month_labels = []
    last_month = None
    last_label_x = -999.0

    for w_idx, week in enumerate(weeks):
        x = grid_x0 + w_idx * col_step
        # Etiqueta de mes al inicio de cada cambio de mes
        first_dt = week[min(week.keys())][0]
        if first_dt.month != last_month and (x - last_label_x) >= 34:
            # Evitar cortar la última etiqueta al borde derecho
            if w_idx < num_weeks - 1:
                month_labels.append(
                    f'<text x="{x:.1f}" y="69" class="monthLbl">{MONTHS_ES[first_dt.month]}</text>'
                )
                last_label_x = x
            last_month = first_dt.month

        for dow in range(7):
            if dow not in week:
                continue
            dt, lvl = week[dow]
            lvl = max(0, min(4, lvl))
            y = grid_y0 + dow * row_step
            fill = LEVEL_COLORS[lvl]
            stroke = LEVEL_STROKES[lvl]
            s_op = "0.55" if lvl == 0 else "0.35"
            rects.append(
                f'<rect x="{x:.1f}" y="{y:.1f}" width="{cell_size}" height="{cell_size}" '
                f'rx="3" fill="{fill}" stroke="{stroke}" stroke-opacity="{s_op}" stroke-width="0.7">'
                f'<title>{dt.isoformat()}</title></rect>'
            )

    # Etiquetas de días (Lun=1, Mié=3, Vie=5)
    day_labels = [
        (1, "Lun"),
        (3, "Mié"),
        (5, "Vie"),
    ]
    day_lbl_svg = "\n    ".join(
        f'<text x="54" y="{grid_y0 + dow * row_step + 9.2:.1f}" text-anchor="end" class="dayLbl">{lbl}</text>'
        for dow, lbl in day_labels
    )

    # Leyenda inferior derecha: Menos [5 cuadros] Más
    legend_squares = []
    for idx in range(5):
        lx = 774 + idx * 14.5
        legend_squares.append(
            f'<rect x="{lx:.1f}" y="189" width="11" height="11" rx="2.8" '
            f'fill="{LEVEL_COLORS[idx]}" stroke="{LEVEL_STROKES[idx]}" stroke-opacity="0.45" stroke-width="0.7"/>'
        )
    legend_svg = "\n    ".join(legend_squares)

    total_fmt = f"{total:,}".replace(",", ".")
    count_label = f"{total_fmt} contribuciones en el último año"
    badge_w = max(210, len(count_label) * 6.0 + 38)
    badge_x = 872 - badge_w

    svg = f'''<svg width="900" height="218" viewBox="0 0 900 218" fill="none" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Calendario de contribuciones de {escape(USERNAME)}: {escape(count_label)}">
  <defs>
    <linearGradient id="calBg" x1="0" y1="0" x2="900" y2="218" gradientUnits="userSpaceOnUse">
      <stop offset="0%" stop-color="#fff1f2"/>
      <stop offset="55%" stop-color="#fdf2f8"/>
      <stop offset="100%" stop-color="#f5f0ff"/>
    </linearGradient>
    <clipPath id="calClip">
      <rect x="0.75" y="0.75" width="898.5" height="216.5" rx="22"/>
    </clipPath>
    <style>
      .eyebrow {{ font-family: {FONT_STACK}; font-size: 10.8px; font-weight: 700; letter-spacing: 1.4px; fill: #be185d; }}
      .title {{ font-family: {FONT_STACK}; font-size: 16.5px; font-weight: 800; fill: #831843; }}
      .countLbl {{ font-family: {FONT_STACK}; font-size: 11.5px; font-weight: 700; fill: #831843; }}
      .monthLbl {{ font-family: {FONT_STACK}; font-size: 10.5px; font-weight: 600; fill: #9d174d; }}
      .dayLbl {{ font-family: {FONT_STACK}; font-size: 10px; font-weight: 600; fill: #be185d; }}
      .legendLbl {{ font-family: {FONT_STACK}; font-size: 10.5px; font-weight: 600; fill: #9d174d; }}
    </style>
  </defs>

  <g clip-path="url(#calClip)">
    <rect x="0.75" y="0.75" width="898.5" height="216.5" rx="22" fill="url(#calBg)"/>
    <circle cx="872" cy="24" r="56" fill="#f3e8ff" opacity="0.55"/>

    <!-- Header Row -->
    <rect x="28" y="20" width="132" height="25" rx="12.5" fill="#fce7f3" stroke="#f9a8d4" stroke-width="1"/>
    <text x="94" y="36.5" text-anchor="middle" class="eyebrow">CONTRIBUCIONES</text>
    <text x="174" y="38" class="title">Calendario Anual</text>

    <!-- Total Count Pill -->
    <rect x="{badge_x:.0f}" y="20" width="{badge_w:.0f}" height="25" rx="12.5" fill="#ffffff" stroke="#f9a8d4" stroke-width="1.1"/>
    {sparkle(badge_x + 15, 32.5, 4.8, "#ec4899", 0.85)}
    <text x="{badge_x + 26:.0f}" y="36.5" class="countLbl">{escape(count_label)}</text>

    <!-- Month & Weekday Labels -->
    {" ".join(month_labels)}
    {day_lbl_svg}

    <!-- 52-Week Heatmap Grid -->
    {" ".join(rects)}

    <!-- Bottom Legend Row -->
    <text x="64" y="198" class="legendLbl">Actividad diaria en GitHub · @{escape(USERNAME)}</text>
    <text x="766" y="198" text-anchor="end" class="legendLbl">Menos</text>
    {legend_svg}
    <text x="853" y="198" class="legendLbl">Más</text>
  </g>

  <rect x="0.75" y="0.75" width="898.5" height="216.5" rx="22" stroke="#f9a8d4" stroke-width="1.5"/>
</svg>
'''
    return svg


def main():
    if TOKEN:
        print(f"Fetching contributions for {USERNAME} via GitHub GraphQL API...")
        total, days = fetch_via_graphql(USERNAME, TOKEN)
    else:
        print(f"Fetching public contributions calendar for {USERNAME}...")
        total, days = fetch_via_public_page(USERNAME)

    os.makedirs(os.path.dirname(OUTPUT_PATH), exist_ok=True)
    svg = build_calendar_svg(total, days)
    with open(OUTPUT_PATH, "w", encoding="utf-8", newline="\n") as f:
        f.write(svg)

    # Actualiza query string ?v= en README.md para evitar caché vieja de GitHub
    readme_path = os.path.join(ROOT_DIR, "README.md")
    if os.path.exists(readme_path):
        with open(readme_path, "r", encoding="utf-8") as f:
            readme = f.read()
        updated = re.sub(
            r"(\./assets/contributions-calendar\.svg)(\?v=[^\"]*)?",
            f"\\1?v={total}",
            readme,
        )
        if updated != readme:
            with open(readme_path, "w", encoding="utf-8", newline="\n") as f:
                f.write(updated)

    print(f"Generated {OUTPUT_PATH} ({total} contributions, {len(days)} days)")


if __name__ == "__main__":
    main()
