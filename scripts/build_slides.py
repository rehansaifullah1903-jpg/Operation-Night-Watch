"""Build the 10-slide submission deck: docs/Operation-Nightfall-Slides.pptx

    .venv/bin/pip install python-pptx
    python scripts/build_slides.py

Night-ops HUD look, every text at 24 pt or more (course rule), native charts,
morph transitions and staged entrance animations written as PowerPoint XML.
Screenshots come from docs/img/ (taken from the running game).
"""
import copy
import os

from lxml import etree
from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Emu, Inches, Pt

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IMG = os.path.join(ROOT, "docs", "img")
OUT = os.path.join(ROOT, "docs", "Operation-Nightfall-Slides.pptx")

GITHUB = "github.com/rehansaifullah1903-jpg/Operation-Nightfall"
YOUTUBE = "[YouTube link: added after upload]"
TEAM = [("Muhammad Rehan", "[Reg No.]"), ("Abdul Rahman Haider", "[Reg No.]"), ("Abdullah Ijaz", "[Reg No.]")]

BG, PANEL, LINE = "0B1118", "131D28", "2A3C4E"
GREEN, AMBER, RED = "5AE68C", "F0C83C", "FF6B5A"
TEXT, MUTED = "EAF0F4", "A9B8C6"
SANS, MONO = "Arial", "Courier New"
BODY = 24          # the course's minimum readable size

prs = Presentation()
prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
BLANK = prs.slide_layouts[6]


def rgb(h):
    return RGBColor.from_string(h)


# ---------------------------------------------------------------- primitives
def text(shapes, x, y, w, h, paras, size=BODY, color=TEXT, font=SANS, bold=False,
         align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP, name=None, space_after=6):
    """paras: a string, or a list of paragraphs; a paragraph is a string or a list of
    (text, {size, color, font, bold}) runs."""
    box = shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = box.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = anchor
    if isinstance(paras, str):
        paras = [paras]
    for i, para in enumerate(paras):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        p.space_after = Pt(space_after)
        runs = [(para, {})] if isinstance(para, str) else para
        for t, o in runs:
            r = p.add_run()
            r.text = t
            f = r.font
            f.size = Pt(o.get("size", size))
            f.bold = o.get("bold", bold)
            f.name = o.get("font", font)
            f.color.rgb = rgb(o.get("color", color))
    if name:
        box.name = name
    return box


def rect(shapes, x, y, w, h, fill=PANEL, line=LINE, shape=MSO_SHAPE.RECTANGLE, alpha=None, line_w=1.0):
    s = shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    if fill:
        s.fill.solid()
        s.fill.fore_color.rgb = rgb(fill)
        if alpha is not None:
            clr = s.fill._xPr.find(".//" + qn("a:srgbClr"))
            etree.SubElement(clr, qn("a:alpha")).set("val", str(int(alpha * 100000)))
    else:
        s.fill.background()
    if line:
        s.line.color.rgb = rgb(line)
        s.line.width = Pt(line_w)
    else:
        s.line.fill.background()
    s.shadow.inherit = False
    s.text_frame.text = ""
    return s


def seg(shapes, x1, y1, x2, y2, color=GREEN, w=2.25):
    c = shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2))
    c.line.color.rgb = rgb(color)
    c.line.width = Pt(w)
    return c


def brackets(shapes, x, y, w, h, color=GREEN, k=0.24):
    """The motif: HUD corner brackets."""
    for cx, cy, dx, dy in ((x, y, 1, 1), (x + w, y, -1, 1), (x, y + h, 1, -1), (x + w, y + h, -1, -1)):
        seg(shapes, cx, cy, cx + dx * k, cy, color)
        seg(shapes, cx, cy, cx, cy + dy * k, color)


def card(slide, x, y, w, h, color=GREEN, fill=PANEL):
    g = slide.shapes.add_group_shape()
    rect(g.shapes, x, y, w, h, fill=fill, line=LINE)
    brackets(g.shapes, x, y, w, h, color)
    return g


def picture(slide, path, x, y, w, h, color=GREEN):
    g = slide.shapes.add_group_shape()
    g.shapes.add_picture(path, Inches(x), Inches(y), Inches(w), Inches(h))
    rect(g.shapes, x, y, w, h, fill=None, line=LINE)
    brackets(g.shapes, x - 0.08, y - 0.08, w + 0.16, h + 0.16, color)
    return g


def new_slide(n, label, title, notes):
    s = prs.slides.add_slide(BLANK)
    s.background.fill.solid()
    s.background.fill.fore_color.rgb = rgb(BG)
    if n > 1:
        text(s.shapes, 0.6, 0.38, 9.5, 0.45, f"// {n:02d}  {label}", font=MONO, bold=True, color=GREEN, name="!!tag")
        text(s.shapes, 10.6, 0.38, 2.13, 0.45, f"{n:02d} / 10", font=MONO, color=MUTED, align=PP_ALIGN.RIGHT,
             name="!!count")
        text(s.shapes, 0.6, 0.88, 12.13, 0.7, title, size=40, bold=True, name="!!title")
    s.notes_slide.notes_text_frame.text = notes
    s._fx = []
    return s


def fx(slide, shape, kind="fade", delay=0, dur=500):
    slide._fx.append((shape.shape_id, kind, delay, dur))


def stagger(slide, shapes, start=300, step=220, kind="fade", dur=450):
    for i, sh in enumerate(shapes):
        fx(slide, sh, kind, start + i * step, dur)
    return start + len(shapes) * step


# ---------------------------------------------------------------- charts
def style_chart(frame, colors, label_fmt='0.0"%"', cat_size=BODY, horizontal=False, vmax=None):
    ch = frame.chart
    ch.has_legend = False
    ch.font.size = Pt(cat_size)
    ch.font.name = SANS
    ch.font.color.rgb = rgb(TEXT)
    plot = ch.plots[0]
    plot.gap_width = 55
    plot.vary_by_categories = False
    for i, pt in enumerate(plot.series[0].points):
        pt.format.fill.solid()
        pt.format.fill.fore_color.rgb = rgb(colors[i % len(colors)])
        pt.format.line.fill.background()
    plot.has_data_labels = True
    dl = plot.data_labels
    dl.number_format, dl.number_format_is_linked = label_fmt, False
    dl.position = XL_LABEL_POSITION.OUTSIDE_END
    dl.font.size, dl.font.bold = Pt(28 if not horizontal else BODY), True
    dl.font.color.rgb = rgb(TEXT)
    va, ca = ch.value_axis, ch.category_axis
    va.visible = False
    va.has_major_gridlines = False
    va.minimum_scale = 0
    if vmax:
        va.maximum_scale = vmax
    ca.tick_labels.font.size = Pt(cat_size)
    ca.tick_labels.font.color.rgb = rgb(TEXT)
    ca.format.line.color.rgb = rgb(LINE)
    ca.has_major_gridlines = False
    if horizontal:
        ca.reverse_order = True
    # transparent chart area and plot area
    cs = ch._chartSpace
    for parent in (cs, cs.find(qn("c:chart")).find(qn("c:plotArea"))):
        sp = parent.find(qn("c:spPr"))
        if sp is None:
            sp = etree.SubElement(parent, qn("c:spPr"))
            if parent is cs:   # spPr must come before txPr in chartSpace
                tx = cs.find(qn("c:txPr"))
                if tx is not None:
                    tx.addprevious(sp)
        etree.SubElement(sp, qn("a:noFill"))
        ln = etree.SubElement(sp, qn("a:ln"))
        etree.SubElement(ln, qn("a:noFill"))


# ---------------------------------------------------------------- animation XML
P_NS = "http://schemas.openxmlformats.org/presentationml/2006/main"
MC_NS = "http://schemas.openxmlformats.org/markup-compatibility/2006"


def finish(slide, morph=True):
    sld = slide._element
    trans = (
        f'<mc:AlternateContent xmlns:mc="{MC_NS}" xmlns:p="{P_NS}">'
        '<mc:Choice xmlns:p159="http://schemas.microsoft.com/office/powerpoint/2015/09/main" Requires="p159">'
        '<p:transition xmlns:p14="http://schemas.microsoft.com/office/powerpoint/2010/main" spd="slow" p14:dur="1000">'
        '<p159:morph option="byObject"/></p:transition></mc:Choice>'
        '<mc:Fallback><p:transition spd="slow"><p:fade/></p:transition></mc:Fallback></mc:AlternateContent>'
    ) if morph else f'<p:transition xmlns:p="{P_NS}" spd="slow"><p:fade/></p:transition>'
    sld.append(etree.fromstring(trans))
    if not slide._fx:
        return
    ids = iter(range(3, 10000))
    effects = []
    for spid, kind, delay, dur in slide._fx:
        if kind == "spin":
            effects.append(
                f'<p:par><p:cTn id="{next(ids)}" fill="hold"><p:stCondLst><p:cond delay="0"/></p:stCondLst><p:childTnLst>'
                f'<p:par><p:cTn id="{next(ids)}" presetID="8" presetClass="emph" presetSubtype="0" repeatCount="indefinite" '
                f'fill="hold" nodeType="withEffect"><p:stCondLst><p:cond delay="{delay}"/></p:stCondLst><p:childTnLst>'
                f'<p:animRot by="21600000"><p:cBhvr><p:cTn id="{next(ids)}" dur="{dur}" fill="hold"/>'
                f'<p:tgtEl><p:spTgt spid="{spid}"/></p:tgtEl><p:attrNameLst><p:attrName>r</p:attrName></p:attrNameLst>'
                f'</p:cBhvr></p:animRot></p:childTnLst></p:cTn></p:par></p:childTnLst></p:cTn></p:par>')
            continue
        preset, sub, filt = {"fade": (10, 0, "fade"), "wipe_up": (22, 4, "wipe(up)"),
                             "wipe_right": (22, 8, "wipe(right)"), "wipe_down": (22, 1, "wipe(down)")}[kind]
        effects.append(
            f'<p:par><p:cTn id="{next(ids)}" fill="hold"><p:stCondLst><p:cond delay="0"/></p:stCondLst><p:childTnLst>'
            f'<p:par><p:cTn id="{next(ids)}" presetID="{preset}" presetClass="entr" presetSubtype="{sub}" fill="hold" '
            f'nodeType="withEffect"><p:stCondLst><p:cond delay="{delay}"/></p:stCondLst><p:childTnLst>'
            f'<p:set><p:cBhvr><p:cTn id="{next(ids)}" dur="1" fill="hold"><p:stCondLst><p:cond delay="0"/></p:stCondLst>'
            f'</p:cTn><p:tgtEl><p:spTgt spid="{spid}"/></p:tgtEl><p:attrNameLst><p:attrName>style.visibility</p:attrName>'
            f'</p:attrNameLst></p:cBhvr><p:to><p:strVal val="visible"/></p:to></p:set>'
            f'<p:animEffect transition="in" filter="{filt}"><p:cBhvr><p:cTn id="{next(ids)}" dur="{dur}"/>'
            f'<p:tgtEl><p:spTgt spid="{spid}"/></p:tgtEl></p:cBhvr></p:animEffect>'
            f'</p:childTnLst></p:cTn></p:par></p:childTnLst></p:cTn></p:par>')
    timing = (
        f'<p:timing xmlns:p="{P_NS}"><p:tnLst><p:par><p:cTn id="1" dur="indefinite" restart="never" nodeType="tmRoot">'
        '<p:childTnLst><p:seq concurrent="1" nextAc="seek"><p:cTn id="2" dur="indefinite" nodeType="mainSeq"><p:childTnLst>'
        f'<p:par><p:cTn id="{next(ids)}" fill="hold"><p:stCondLst><p:cond delay="indefinite"/>'
        '<p:cond evt="onBegin" delay="0"><p:tn val="2"/></p:cond></p:stCondLst><p:childTnLst>'
        + "".join(effects) +
        '</p:childTnLst></p:cTn></p:par></p:childTnLst></p:cTn>'
        '<p:prevCondLst><p:cond evt="onPrev" delay="0"><p:tgtEl><p:sldTgt/></p:tgtEl></p:cond></p:prevCondLst>'
        '<p:nextCondLst><p:cond evt="onNext" delay="0"><p:tgtEl><p:sldTgt/></p:tgtEl></p:cond></p:nextCondLst>'
        '</p:seq></p:childTnLst></p:cTn></p:par></p:tnLst></p:timing>')
    sld.append(etree.fromstring(timing))


def tag_line(shapes, x, y, w, label, color=GREEN):
    return text(shapes, x, y, w, 0.45, label, font=MONO, bold=True, color=color)


# ================================================================= 1. TITLE
s = new_slide(1, "", "", (
    "Rehan: Assalam o Alaikum. We are Muhammad Rehan, Abdul Rahman Haider and Abdullah Ijaz, and this is Operation "
    "Nightfall: an AI security commander that plans its defences, randomises its patrols, tracks intruders it cannot "
    "see, and hunts them down. Everything it does comes from an algorithm in this course, and you can watch it think "
    "inside a playable stealth game."))
t_tag = tag_line(s.shapes, 0.6, 0.45, 11.5, "// CS-272 ARTIFICIAL INTELLIGENCE · SEMESTER PROJECT")
t_title = text(s.shapes, 0.6, 0.95, 7.6, 2.25, ["OPERATION", "NIGHTFALL"], size=66, bold=True, name="!!title", space_after=0)
t_sub = text(s.shapes, 0.6, 3.22, 7.3, 1.0, "An AI security commander that plans, randomises, tracks and hunts",
             size=28, color=MUTED)
team = text(s.shapes, 0.6, 4.3, 7.3, 1.4,
            [[(n, {"bold": True}), (f"   {r}", {"color": MUTED, "font": MONO})] for n, r in TEAM], space_after=4)
info = text(s.shapes, 0.6, 5.78, 12.1, 0.45,
            [[("Instructor ", {"font": MONO, "color": GREEN}), ("Dr. Sohail Iqbal  ·  NUST SEECS  ·  15 December 2026",
                                                                  {"color": MUTED})]])
links = text(s.shapes, 0.6, 6.28, 12.1, 0.95,
             [[("GitHub   ", {"font": MONO, "color": GREEN, "bold": True}), (GITHUB, {})],
              [("YouTube  ", {"font": MONO, "color": GREEN, "bold": True}), (YOUTUBE, {"color": MUTED})]],
             space_after=4)
# radar
cx, cy, R = 10.55, 3.05, 2.05
radar = s.shapes.add_group_shape()
rect(radar.shapes, cx - R, cy - R, 2 * R, 2 * R, fill="0F2A1E", line=GREEN, shape=MSO_SHAPE.OVAL, line_w=1.5)
for k in (0.66, 0.33):
    rect(radar.shapes, cx - R * k, cy - R * k, 2 * R * k, 2 * R * k, fill=None, line="2F7A52", shape=MSO_SHAPE.OVAL)
seg(radar.shapes, cx - R, cy, cx + R, cy, "2F7A52", 1)
seg(radar.shapes, cx, cy - R, cx, cy + R, "2F7A52", 1)
sweep = rect(s.shapes, cx - R, cy - R, 2 * R, 2 * R, fill=GREEN, line=None, shape=MSO_SHAPE.PIE, alpha=0.28)
sweep.adjustments[0], sweep.adjustments[1] = -90.0, -45.0
blips = [rect(s.shapes, bx - 0.09, by - 0.09, 0.18, 0.18, fill=c, line=None, shape=MSO_SHAPE.OVAL)
         for bx, by, c in ((cx + 0.9, cy - 0.7, AMBER), (cx - 1.1, cy + 0.5, RED), (cx + 0.3, cy + 1.25, AMBER),
                           (cx - 0.5, cy - 1.2, GREEN))]
fx(s, t_tag, "wipe_right", 0, 600)
fx(s, t_title, "fade", 200, 700)
fx(s, t_sub, "fade", 650)
fx(s, radar, "fade", 300, 800)
fx(s, sweep, "fade", 700, 500)
fx(s, sweep, "spin", 700, 4000)
stagger(s, blips, start=1100, step=450, dur=300)
fx(s, team, "fade", 1000)
fx(s, info, "fade", 1300)
fx(s, links, "fade", 1500)
finish(s, morph=False)

# ================================================================= 2. PROBLEM
s = new_slide(2, "PROBLEM", "Defend a site you can’t fully see", (
    "Rehan: The problem. A security team has limited guards, cameras and drones. It has to decide what to buy, where "
    "to put it, how to patrol without being predictable, how to find an intruder it can only sense through unreliable "
    "sensors, and how to catch them. Our users are security planners, for airports, depots or campuses, and game "
    "designers who need enemies that act on what they sense instead of cheating. It matters because predictable "
    "patrols get exploited: Los Angeles airport schedules its checkpoints with game theory for exactly this reason."))
steps = [("01", "Buy", "defences"), ("02", "Place", "them"), ("03", "Patrol", "unpredictably"),
         ("04", "Track", "the unseen"), ("05", "Catch", "intruders")]
chips = []
for i, (n, a, b) in enumerate(steps):
    x = 0.6 + i * 2.45
    g = card(s, x, 1.85, 2.3, 1.6, AMBER if i == 2 else GREEN)
    text(g.shapes, x + 0.22, 1.98, 1.95, 1.4,
         [[(n, {"font": MONO, "color": GREEN, "bold": True})], [(a, {"size": 28, "bold": True})],
          [(b, {"color": MUTED})]], space_after=0)
    chips.append(g)
who = card(s, 0.6, 3.8, 5.95, 3.0)
tag_line(who.shapes, 0.9, 4.0, 5.4, "FOR WHOM")
text(who.shapes, 0.9, 4.55, 5.4, 2.2,
     [[("Security planners: ", {"bold": True}), ("airports, depots, campuses", {"color": MUTED})],
      [("Game designers: ", {"bold": True}), ("enemies that sense, not cheat", {"color": MUTED})]], space_after=14)
why = card(s, 6.78, 3.8, 5.95, 3.0, AMBER)
tag_line(why.shapes, 7.08, 4.0, 5.4, "WHY IT MATTERS", AMBER)
text(why.shapes, 7.08, 4.55, 5.4, 2.2,
     [[("Predictable patrols ", {"bold": True}), ("get exploited", {"color": MUTED})],
      [("Randomised patrols ", {"bold": True}), ("guard LAX airport (ARMOR, Pita et al. 2008)", {"color": MUTED})]],
     space_after=14)
end = stagger(s, chips, start=300, step=250)
fx(s, who, "fade", end + 100)
fx(s, why, "fade", end + 400)
finish(s)

# ================================================================= 3. RELATED WORK
s = new_slide(3, "RELATED WORK", "What exists, and our baseline", (
    "Abdul Rahman: Three lines of existing work. Game AI like F.E.A.R. uses state machines and planners; it looks smart "
    "but enemies usually know where you are. Security games like ARMOR at LAX randomise patrols with game theory, but "
    "they do not track intruders. Hidden Markov models and particle filters track a hidden target from noisy sensors, "
    "but are not tied to planning a defence. We combine all three in one commander. Our baseline is a simple "
    "rule-based enemy: drones go to the raw alarm, reinforcements are random, drones fly straight at you, and they "
    "don't share sightings."))
works = [("GAME AI", "Scripted enemies", "State machines and planning (Orkin 2006)", "Often all-seeing, predictable"),
         ("SECURITY GAMES", "ARMOR at LAX", "Random patrols from game theory (Pita 2008)", "Plans, but doesn’t track"),
         ("TRACKING", "HMM trackers", "Hidden position from noisy sensors (Rabiner 1989)",
          "Not tied to defence")]
cards = []
for i, (tg, head, body, gap) in enumerate(works):
    x = 0.6 + i * 4.11
    g = card(s, x, 1.8, 3.91, 3.55)
    tag_line(g.shapes, x + 0.25, 1.98, 3.5, tg)
    text(g.shapes, x + 0.25, 2.48, 3.45, 2.8,
         [[(head, {"size": 28, "bold": True})], [(body, {"color": MUTED})], [("Gap: ", {"color": AMBER, "bold": True}),
                                                                           (gap, {"color": AMBER})]], space_after=8)
    cards.append(g)
base = card(s, 0.6, 5.6, 12.13, 1.45, AMBER, fill="1E1A0E")
tag_line(base.shapes, 0.9, 5.75, 11.5, "OUR BASELINE: A RULE-BASED ENEMY", AMBER)
text(base.shapes, 0.9, 6.22, 11.6, 0.8,
     "Raw-alarm drones · random reinforcement · straight chase · no sharing")
end = stagger(s, cards, start=300, step=300)
fx(s, base, "wipe_right", end + 200, 600)
finish(s)

# ================================================================= 4. ENVIRONMENT
s = new_slide(4, "DATA / ENVIRONMENT", "A self-built simulator, fully reproducible", (
    "Abdul Rahman: We built our own environment, so there is no external dataset. The game world is three thousand by "
    "two thousand four hundred pixels, split into a forty by thirty grid, which is twelve hundred cells for search and "
    "the HMM, and forty-eight sectors for the CSP. About forty-seven motion sensors fire with a probability that "
    "depends on distance and on how loud the squad is. Every level comes from a seed, at three difficulties, so every "
    "result is reproducible. Pre-processing turns the map into a danger grid for UCS, sensor readings into "
    "likelihood grids for the HMM, and the board into a grid game for minimax. A headless bot plays a mission in "
    "about a tenth of a second, which is how we ran over a thousand test missions."))
img = picture(s, os.path.join(IMG, "env.png"), 0.68, 1.9, 5.6, 4.2)
stats = [("1,200", "grid cells"), ("48", "CSP sectors"), ("~47", "noisy sensors"), ("0.1 s", "per mission")]
cells = []
for i, (big, lab) in enumerate(stats):
    x, y = 6.75 + (i % 2) * 3.05, 1.85 + (i // 2) * 1.62
    g = card(s, x, y, 2.93, 1.48)
    text(g.shapes, x + 0.22, y + 0.12, 2.6, 1.3, [[(big, {"size": 44, "bold": True, "color": GREEN})], [(lab, {"color": MUTED})]],
         space_after=0)
    cells.append(g)
notes4 = text(s.shapes, 6.75, 5.2, 5.98, 1.9,
              [[("No dataset: ", {"bold": True}), ("seeded levels, 3 difficulties", {"color": MUTED})],
               [("Pre-processing: ", {"bold": True}), ("map → danger grid, sensors → likelihoods", {"color": MUTED})]],
              space_after=10)
fx(s, img, "fade", 200, 700)
end = stagger(s, cells, start=500, step=200)
fx(s, notes4, "fade", end + 100)
finish(s)

# ================================================================= 5. AI APPROACH
s = new_slide(5, "AI APPROACH", "How the commander thinks", (
    "Abdullah: Our approach is one commander built as a pipeline, where each sub-problem gets the course technique that "
    "fits it. Before the mission, the Simplex method decides what defences to buy within a budget; a CSP with MRV and "
    "arc consistency places them; map colouring gives each sector an alarm channel; uniform cost search finds the safest "
    "route; and a Nash mixed strategy, solved with the same LP, picks which corridor to reinforce, because no level "
    "has a saddle point. During the mission, sensors fire with a probability, an HMM filter keeps a belief over where "
    "the squad is, a utility decision dispatches drones, drones travel with A star and chase with minimax and "
    "alpha-beta, and after the mission Viterbi reconstructs the squad's most likely route."))
rows = [("BEFORE THE MISSION · designs the base", AMBER,
         [("Simplex", "buy defences"), ("CSP", "place them"), ("Colouring", "alarm channels"),
          ("UCS", "safest route"), ("Nash mix", "pick corridor")]),
        ("DURING THE MISSION · every 0.25 s", GREEN,
         [("Sensors", "P(fire | noise)"), ("HMM filter", "belief map"), ("Utility", "send a drone?"),
          ("A* + αβ", "travel, chase"), ("Viterbi", "replay route")])]
order = []
for r, (label, col, boxes) in enumerate(rows):
    y0 = 1.75 + r * 2.2
    lab = tag_line(s.shapes, 0.6, y0, 12.1, label, col)
    order.append(lab)
    for i, (name, role) in enumerate(boxes):
        x = 0.6 + i * 2.5
        g = card(s, x, y0 + 0.5, 2.12, 1.6, col)
        text(g.shapes, x + 0.15, y0 + 0.6, 1.88, 1.45, [[(name, {"size": 26, "bold": True})], [(role, {"color": MUTED})]],
             space_after=2)
        order.append(g)
        if i < 4:
            a = rect(s.shapes, x + 2.17, y0 + 1.15, 0.28, 0.3, fill=col, line=None, shape=MSO_SHAPE.RIGHT_ARROW)
            order.append(a)
why5 = text(s.shapes, 0.6, 6.4, 12.1, 0.7,
            [[("Why: ", {"bold": True, "color": GREEN}),
              ("each sub-problem gets the technique that fits it, all written from scratch", {"color": MUTED})]])
end = stagger(s, order, start=200, step=150, dur=350)
fx(s, why5, "fade", end + 150)
finish(s)

# ================================================================= 6. IMPLEMENTATION
s = new_slide(6, "IMPLEMENTATION", "Built from scratch, tested like software", (
    "Abdullah: We wrote it in Python 3.12 with pygame for the game, numpy for arrays, matplotlib for graphs and pytest "
    "for tests. The main design choice: no AI libraries, every algorithm is hand-written and checked against a "
    "textbook example, thirty-nine tests in total, run on every push by GitHub Actions. The game rules run headless, "
    "so the same code drives the window, the test bot and the experiments. Rehan built search, the CSP, the LP and "
    "the level design; Abdul Rahman built adversarial search and game theory, including walls in the chase; and I "
    "built the agents, the probability model, the HMM and Viterbi."))
tools = card(s, 0.6, 1.8, 5.95, 5.2)
tag_line(tools.shapes, 0.9, 2.0, 5.4, "TOOLS")
text(tools.shapes, 0.9, 2.5, 5.4, 0.95, "Python 3.12 · pygame · numpy · matplotlib · pytest", color=MUTED)
tag_line(tools.shapes, 0.9, 3.55, 5.4, "DESIGN CHOICES")
text(tools.shapes, 0.9, 4.05, 5.4, 2.9,
     [[("No AI libraries: ", {"bold": True}), ("all hand-written", {"color": MUTED})],
      [("39 textbook tests, ", {"bold": True}), ("CI on every push", {"color": MUTED})],
      [("Headless world: ", {"bold": True}), ("one engine for game, bot, tests", {"color": MUTED})]], space_after=10)
members = [("Muhammad Rehan", "Search · CSP · LP · level design"), ("Abdul Rahman Haider", "Minimax · game theory · walls"),
           ("Abdullah Ijaz", "Agents · Bayes · HMM · Viterbi")]
mcards = []
for i, (n, topics) in enumerate(members):
    y = 1.8 + i * 1.78
    g = card(s, 6.78, y, 5.95, 1.6)
    text(g.shapes, 7.08, y + 0.18, 5.4, 1.3, [[(n, {"size": 26, "bold": True})], [(topics, {"color": MUTED})]],
         space_after=4)
    mcards.append(g)
fx(s, tools, "fade", 200, 600)
stagger(s, mcards, start=600, step=300)
finish(s)

# ================================================================= 7. RESULTS
s = new_slide(7, "RESULTS", "The AI commander stops more intruders", (
    "Rehan: The results. Our metric is intruder success: the share of missions a sneaking bot wins on the same one "
    "hundred and fifty seeded levels, so lower means a better defence. Against the rule-based baseline the intruder "
    "gets through sixty percent of the time; against our AI commander, thirty-nine percent. That is twenty-one points "
    "lower, and the ninety-five percent confidence intervals don't overlap. Drones catch the intruder in thirty-four "
    "percent of missions instead of seven. Each algorithm also beats its own simple baseline: A star expands fifteen "
    "times fewer nodes than uniform cost search, alpha-beta searches eight times fewer nodes than minimax, and "
    "Viterbi locates the squad six times more often than live filtering."))
lab7 = text(s.shapes, 0.6, 1.72, 6.6, 0.45, [[("Intruder success ", {"color": MUTED}),
                                              ("(lower is better)", {"color": GREEN})]])
cd = CategoryChartData()
cd.categories = ["Rule-based baseline", "AI commander"]
cd.add_series("Intruder success", (60.0, 39.3))
chart = s.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, Inches(0.6), Inches(2.2), Inches(6.5), Inches(3.25), cd)
style_chart(chart, [AMBER, GREEN], vmax=75)
big1 = text(s.shapes, 7.55, 1.75, 5.2, 1.75,
            [[("−21 pts", {"size": 60, "bold": True, "color": GREEN})],
             [("intruder success, 60% → 39%", {"color": MUTED})]], space_after=0)
big2 = text(s.shapes, 7.55, 3.6, 5.2, 1.75,
            [[("4.7×", {"size": 60, "bold": True, "color": GREEN})], [("more drone catches, 7% → 34%", {"color": MUTED})]],
            space_after=0)
chips7 = []
for i, (big, lab) in enumerate((("15× fewer", "nodes: A* vs UCS"), ("8× fewer", "nodes: αβ vs minimax"),
                                ("6× better", "Viterbi vs filter"))):
    x = 0.6 + i * 4.11
    g = card(s, x, 5.72, 3.91, 1.33)
    text(g.shapes, x + 0.22, 5.8, 3.55, 1.2, [[(big, {"size": 32, "bold": True, "color": GREEN})], [(lab, {"color": MUTED})]],
         space_after=0)
    chips7.append(g)
fx(s, lab7, "fade", 100)
fx(s, chart, "wipe_up", 300, 900)
fx(s, big1, "fade", 1200)
fx(s, big2, "fade", 1600)
stagger(s, chips7, start=2000, step=250)
finish(s)

# ================================================================= 8. ANALYSIS
s = new_slide(8, "ANALYSIS", "What worked, what didn’t, what limits it", (
    "Abdul Rahman: To see which parts matter, we removed one component at a time. Without the HMM tracker the "
    "intruder's success jumps from thirty-nine to fifty-one percent, so tracking under uncertainty is the biggest "
    "gain. Removing the Nash strategy or alarm sharing also helps the intruder, less clearly. What didn't work: "
    "minimax was no better than a straight chase on an open map, because the shortest path is already optimal there, "
    "so I added walls, where detours matter. The limits: we test against one bot policy, the HMM ignores which way the "
    "squad is heading, and sensors are sparse, so live tracking is rough."))
lab8 = text(s.shapes, 0.6, 1.72, 6.4, 0.45, [[("Remove one part → intruder success", {"color": MUTED})]])
cd = CategoryChartData()
cd.categories = ["Full AI", "No HMM", "No Nash", "No sharing", "No minimax"]
cd.add_series("Intruder success", (39.3, 51.3, 45.3, 42.7, 36.7))
chart8 = s.shapes.add_chart(XL_CHART_TYPE.BAR_CLUSTERED, Inches(0.6), Inches(2.25), Inches(6.3), Inches(4.75), cd)
style_chart(chart8, [GREEN, RED, AMBER, AMBER, MUTED], horizontal=True, vmax=62)
blocks = []
for i, (tg, col, head, body) in enumerate((
        ("WORKED", GREEN, "HMM tracking", "+12 pts for the intruder without it"),
        ("DIDN’T", AMBER, "Minimax no better", "than a straight chase; walls fix it"),
        ("LIMITS", RED, "One bot, sparse sensors", "HMM ignores heading"))):
    y = 1.8 + i * 1.75
    g = card(s, 7.2, y, 5.53, 1.6, col)
    text(g.shapes, 7.42, y + 0.12, 5.2, 1.45,
         [[(tg + "  ", {"font": MONO, "bold": True, "color": col}), (head, {"bold": True})], [(body, {"color": MUTED})]],
         space_after=2)
    blocks.append(g)
fx(s, lab8, "fade", 100)
fx(s, chart8, "wipe_right", 300, 900)
stagger(s, blocks, start=1200, step=350)
finish(s)

# ================================================================= 9. DEMO
s = new_slide(9, "DEMO", "See it think: the working system", (
    "Abdullah: Here is the working system. The briefing replays how the commander built this level: the LP budget, "
    "the CSP filling the sectors and the Nash draw. In think mode you see a drone's minimax tree while it chases you. "
    "When you win, the end screen compares your real path with the commander's Viterbi guess. And when you are "
    "careless, like here, a drone catches you and the mission fails. The video shows all of this live."))
shots = [("briefing.png", "BRIEFING", GREEN, "LP, CSP and Nash build the level"),
         ("think.png", "THINK MODE", GREEN, "Minimax tree in a chase"),
         ("win.png", "SUCCESS", GREEN, "Your path vs Viterbi guess"),
         ("fail.png", "FAILURE", RED, "Caught by a drone")]
cells9 = []
for i, (f, tg, col, cap) in enumerate(shots):
    x, y = 0.6 + (i % 2) * 6.17, 1.8 + (i // 2) * 2.72
    g = picture(s, os.path.join(IMG, f), x + 0.08, y + 0.08, 3.25, 2.44, col)
    tag_line(g.shapes, x + 3.55, y + 0.15, 2.4, tg, col)
    text(g.shapes, x + 3.55, y + 0.65, 2.4, 1.8, cap, color=MUTED)
    cells9.append(g)
stagger(s, cells9, start=200, step=350, dur=500)
finish(s)

# ================================================================= 10. CONCLUSION
s = new_slide(10, "CONCLUSION & REFERENCES", "Findings, next steps, sources", (
    "Rehan: To conclude. Our AI commander cuts intruder success from sixty to thirty-nine percent compared with a "
    "rule-based enemy. Tracking under uncertainty matters most, and being unpredictable beats being fixed. Next, we "
    "would let the commander learn how loud the squad is, make the HMM aware of heading, and test against human "
    "players. Our sources are on the slide; the project started from an earlier student game whose genetic "
    "algorithm we kept only as a baseline. The code, results and this video are on GitHub. Thank you."))
left = card(s, 0.6, 1.8, 5.95, 5.25)
tag_line(left.shapes, 0.9, 1.98, 5.4, "KEY FINDINGS")
text(left.shapes, 0.9, 2.48, 5.4, 2.4,
     [[("60% → 39% ", {"bold": True, "color": GREEN}), ("intruder success", {"color": MUTED})],
      [("Tracking ", {"bold": True}), ("under uncertainty matters most", {"color": MUTED})],
      [("Randomising ", {"bold": True}), ("beats being predictable", {"color": MUTED})]], space_after=8)
tag_line(left.shapes, 0.9, 5.0, 5.4, "FUTURE WORK", AMBER)
text(left.shapes, 0.9, 5.5, 5.4, 1.5, "Learn loudness · heading-aware HMM · human playtests", color=MUTED)
right = card(s, 6.78, 1.8, 5.95, 5.25)
tag_line(right.shapes, 7.08, 1.98, 5.4, "REFERENCES")
text(right.shapes, 7.08, 2.48, 5.5, 2.6,
     ["[1] Russell & Norvig, AIMA, 2020", "[2] Pita et al., ARMOR, 2008", "[3] Orkin, F.E.A.R. AI, 2006",
      "[4] Rabiner, HMMs, 1989", "[5] Thrun et al., Prob. Robotics"], color=MUTED, space_after=2)
tag_line(right.shapes, 7.08, 5.0, 5.4, "CREDITS", AMBER)
text(right.shapes, 7.08, 5.5, 5.5, 1.5, "Code base: The_Annoying_Traps (MIT) · assets CC0", color=MUTED)
fx(s, left, "fade", 200, 600)
fx(s, right, "fade", 700, 600)
finish(s)

os.makedirs(os.path.dirname(OUT), exist_ok=True)
prs.save(OUT)
print("saved", OUT)
