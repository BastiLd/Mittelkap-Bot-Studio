"""Zeichnet die Knetfiguren Jarvis und Ultron für die Webseite.

Alles entsteht aus Formeln in dieser Datei, es gibt keine Vorlagen und keine Texturen.
Gebraucht werden Blender ab 5.0 und ein normales Python mit Pillow (siehe requirements.txt).

    python figuren_rendern.py ZIELORDNER --blender PFAD/ZU/blender
    python figuren_rendern.py ZIELORDNER --blender ... --nur jarvis-hallo,ultron-froh
    python figuren_rendern.py ZIELORDNER --blender ... --groesse 480 --proben 32    (schneller Entwurf)

Im Zielordner liegen danach sechzehn Figuren (640 x 640) und zwei Köpfe (256 x 256) als WebP
mit durchsichtigem Hintergrund. Die Posen stehen weiter unten in POSEN.

Bewegte Figuren (400 x 400, endlos, unter 260 kB, das erste Bild ist das Standbild):

    python figuren_rendern.py ZIELORDNER/bewegt --blender ... --bewegt --einzelbilder ORDNER [--nur jarvis-hallo]

Was sich wie bewegt, steht in BEWEGUNG, die Pausen in ablauf und ablauf_ultron. In ORDNER bleibt jedes gerechnete Bild
liegen: Ein abgebrochener Lauf geht dort weiter. Wer eine Bewegung ändert, löscht vorher ORDNER/FIGUR,
sonst kommen die alten Bilder wieder. Wer nur Zeiten ändert, löscht nichts. Zum Ausprobieren reichen
--groesse 320 --proben 24 mit einem anderen ORDNER und einem anderen Ziel. In voller Güte dauert eine Figur
auf einer kleinen Grafikkarte etwa zwei Minuten.

Längen sind in Blender-Einheiten, eine Figur ist gut zwei Einheiten hoch.
"Links" und "rechts" meinen immer die Seite im Bild.
"""
import argparse
import io
import math
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

try:
    import bpy
except ImportError:      # normales Python: startet Blender und wandelt nur die Bilder um
    bpy = None
else:
    import numpy as np
    import openvdb
    from mathutils import Euler, Matrix, Vector

# ------------------------------------------------------------------ Farben
BERNSTEIN, ORANGE, CREME, TINTE = '#F2A33A', '#CF6A1C', '#FFF1D6', '#2B1B14'
WANGE, ZUNGE, MUND = '#F2733A', '#E2604A', '#3A1710'
GRAU, HELLGRAU, DUNKEL, BRAUE, NAHT = '#8F949C', '#A3A8B0', '#4C5059', '#33363D', '#C2161C'
ROT_MITTE, ROT_RAND, GOLD_MITTE, GOLD_RAND = '#FF2416', '#B8000C', '#FFD75C', '#FF8A00'
BRAUN, KNOPFRING, SCHWARZ, MUND_ULTRON, ZUNGE_ULTRON = '#7A3A12', '#96430F', '#1E1F24', '#26161A', '#B23038'
BLAU, WEINROT, SILBER = '#2F62C9', '#8E1219', '#D9DEE6'
HOEHE_BILD = 2.27          # so viele Blender-Einheiten zeigt das quadratische Bild


def srgb(h):
    h = h.lstrip('#')
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4 for x in c) + (1,)


# ------------------------------------------------------------------ Formen als Abstandsfelder
def smin(a, b, k):
    """Zwei Formen weich verbinden. k ist die Breite der Rundung."""
    h = np.maximum(k - np.abs(a - b), 0) / k
    return np.minimum(a, b) - h * h * k * .25


def smax(a, b, k):
    """Schnittmenge mit weicher Kante. smax(a, -b, k) drückt b in a hinein."""
    return -smin(-a, -b, k)


def lokal(p, c, R=None):
    """Punkte in das Achsenkreuz R an der Stelle c umrechnen."""
    q = [p[i] - c[i] for i in range(3)]
    if R is None:
        return q
    return [q[0] * R[0][i] + q[1] * R[1][i] + q[2] * R[2][i] for i in range(3)]


def ell(p, c, r, R=None):
    """Ellipsoid."""
    q = lokal(p, c, R)
    k0 = np.sqrt(sum((q[i] / r[i]) ** 2 for i in range(3)))
    k1 = np.sqrt(sum((q[i] / r[i] ** 2) ** 2 for i in range(3)))
    return k0 * (k0 - 1) / np.maximum(k1, 1e-6)


def rolle(p, pts, rad):
    """Gerollte Wurst durch die Punkte, mit wechselnder Dicke."""
    d = None
    for i in range(len(pts) - 1):
        a, b = pts[i], pts[i + 1]
        ab = [b[j] - a[j] for j in range(3)]
        L = max(sum(v * v for v in ab), 1e-9)
        q = [p[j] - a[j] for j in range(3)]
        t = np.clip((q[0] * ab[0] + q[1] * ab[1] + q[2] * ab[2]) / L, 0, 1)
        e = np.sqrt(sum((q[j] - t * ab[j]) ** 2 for j in range(3))) - (rad[i] + (rad[i + 1] - rad[i]) * t)
        d = e if d is None else np.minimum(d, e)
    return d


def reif(p, c, R, radius, dicke):
    q = lokal(p, c, R)
    return np.sqrt((np.sqrt(q[0] ** 2 + q[2] ** 2) - radius) ** 2 + q[1] ** 2) - dicke


def delle(d, p, punkt, n, r, tief, k=.035):
    """Daumenabdruck: flache Kugelschale eindrücken."""
    gross = (r * r + tief * tief) / (2 * tief)
    c = [punkt[i] + n[i] * (gross - tief) for i in range(3)]
    return smax(d, gross - np.sqrt(sum((p[i] - c[i]) ** 2 for i in range(3))), k)


def wackel(p, s=0., a=.010, f=3.7):
    """Den Raum leicht verbiegen, damit nichts maschinell gerade wirkt."""
    x, y, z = p
    return (x + a * np.sin(f * z + 1.3 + s) + a * .6 * np.sin(f * 2.1 * y + s * 2),
            y + a * np.sin(f * x + .4 + s * 1.7),
            z + a * np.sin(f * y * 1.2 + 2.2 + s) + a * .6 * np.sin(f * 1.9 * x + s))


def bogen(a, m, b, n=14):
    """Weiche Kurve von a durch m nach b."""
    a, m, b = Vector(a), Vector(m), Vector(b)
    c = m * 2 - (a + b) / 2
    return [tuple(a * (1 - t) ** 2 + c * 2 * t * (1 - t) + b * t * t) for t in (i / (n - 1) for i in range(n))]


def netz(name, f, mat, v=.011, M=None):
    """Aus der Form f ein Netz mit der Maschenweite v bauen."""
    lo, hi = np.array((-1.3, -1.1, -.95)), np.array((1.3, 1.1, 2.4))
    g = .06
    ach = [np.arange(lo[i], hi[i], g, dtype=np.float32) for i in range(3)]
    G = np.meshgrid(*ach, indexing='ij')
    innen = np.argwhere(f(G) < g * 1.2)
    if not len(innen):
        raise RuntimeError('leeres Teil ' + name)
    a = lo + innen.min(0) * g - g * .6
    b = lo + innen.max(0) * g + g * .6
    ach = [np.arange(a[i], b[i], v, dtype=np.float32) for i in range(3)]
    G = np.meshgrid(*ach, indexing='ij')
    d = np.asarray(f(G), dtype=np.float32)
    grid = openvdb.FloatGrid(1.0)
    grid.copyFromArray(d)
    pts, _, quad = grid.convertToPolygons(0.0, 0.0)
    pts = pts * v + a
    me = bpy.data.meshes.new(name)
    me.vertices.add(len(pts))
    me.vertices.foreach_set('co', pts.astype(np.float32).ravel())
    me.loops.add(len(quad) * 4)
    me.loops.foreach_set('vertex_index', quad.astype(np.int32).ravel())
    me.polygons.add(len(quad))
    me.polygons.foreach_set('loop_start', np.arange(0, len(quad) * 4, 4, dtype=np.int32))
    me.polygons.foreach_set('use_smooth', np.ones(len(quad), dtype=bool))
    me.update(calc_edges=True); me.validate()
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    if M is not None:
        o.matrix_world = M
    s = o.modifiers.new('glatt', 'SMOOTH'); s.factor = .5; s.iterations = 3
    me.materials.append(mat)
    o['teil'] = _teil[0]
    return o


_teil = ['']            # Name des Körperteils, der gerade gebaut wird. Nur die Bewegung liest ihn.


# ------------------------------------------------------------------ Knete
_mat = {}


def knete(col, rough=.55, sss=.35, weit=.03, beule=.05, spec=.4, abdruck=(), korn=.35, beulgroesse=1.):
    key = (col, rough, sss, weit, beule, spec, abdruck, korn, beulgroesse)
    if key in _mat:
        return _mat[key]
    m = bpy.data.materials.new('knete'); m.use_nodes = True
    nt = m.node_tree; N = nt.nodes; L = nt.links
    b = [n for n in N if n.type == 'BSDF_PRINCIPLED'][0]; o = [n for n in N if n.type == 'OUTPUT_MATERIAL'][0]
    co = N.new('ShaderNodeTexCoord').outputs['Object']

    def put(s, v):
        if isinstance(v, (int, float, tuple)):
            s.default_value = v
        else:
            L.new(v, s)

    def M(op, a, b_=None):
        n = N.new('ShaderNodeMath'); n.operation = op; put(n.inputs[0], a)
        if b_ is not None:
            put(n.inputs[1], b_)
        return n.outputs[0]

    def V(op, a, b_=None):
        n = N.new('ShaderNodeVectorMath'); n.operation = op; put(n.inputs[0], a)
        if b_ is not None:
            put(n.inputs[1], b_)
        return n.outputs['Value'] if op == 'LENGTH' else n.outputs[0]


    def noise(s, d, r=.5, vec=None):
        n = N.new('ShaderNodeTexNoise'); n.inputs['Scale'].default_value = s; n.inputs['Detail'].default_value = d
        n.inputs['Roughness'].default_value = r; L.new(vec or co, n.inputs['Vector']); return n.outputs[0]

    def dot(a, b_):
        n = N.new('ShaderNodeVectorMath'); n.operation = 'DOT_PRODUCT'; put(n.inputs[0], a); put(n.inputs[1], tuple(b_)); return n.outputs['Value']

    def druck(ort, nach, dreh):
        """Ein Fingerabdruck an einer festen Stelle. Gibt Rillen und Fläche zurück."""
        A = achsen(nach, math.radians(dreh))
        q = V('SUBTRACT', co, tuple(ort))
        x, t, y = dot(q, A.col[0]), dot(q, A.col[1]), dot(q, A.col[2])

        def vec(a, b_, c):
            n = N.new('ShaderNodeCombineXYZ')
            for i, v in enumerate((a, b_, c)):
                put(n.inputs[i], v)
            return n.outputs[0]
        r = V('LENGTH', vec(M('DIVIDE', x, .082), M('DIVIDE', t, .13), M('DIVIDE', y, .115)))
        mr = N.new('ShaderNodeMapRange'); mr.interpolation_type = 'SMOOTHSTEP'; put(mr.inputs['Value'], r)
        for k, v in (('From Min', .55), ('From Max', 1.05), ('To Min', 1), ('To Max', 0)):
            mr.inputs[k].default_value = v
        maske = mr.outputs['Result']
        weit_ = V('LENGTH', vec(x, 0., M('MULTIPLY', M('ADD', y, .072), .62)))
        rille = M('SINE', M('MULTIPLY', M('ADD', weit_, M('MULTIPLY', noise(5., 1), .085)), 2 * math.pi / .0125))
        return M('MULTIPLY', M('MULTIPLY', rille, maske), M('ADD', M('MULTIPLY', noise(38, 2, .6), .9), .35)), maske

    grain = noise(55, 4, .65)
    b1 = N.new('ShaderNodeBump'); b1.inputs['Strength'].default_value = korn; b1.inputs['Distance'].default_value = .012; L.new(grain, b1.inputs['Height'])
    rauh = M('ADD', M('MULTIPLY', M('SUBTRACT', grain, .5), .2), rough)
    if abdruck:
        rillen, masken = zip(*(druck(*d) for d in abdruck))
        hoehe, flaech = rillen[0], masken[0]
        for x, y in zip(rillen[1:], masken[1:]):
            hoehe = M('ADD', hoehe, x); flaech = M('MAXIMUM', flaech, y)
        b2 = N.new('ShaderNodeBump'); b2.inputs['Strength'].default_value = .40; b2.inputs['Distance'].default_value = .003
        L.new(hoehe, b2.inputs['Height']); L.new(b1.outputs[0], b2.inputs['Normal']); L.new(b2.outputs[0], b.inputs['Normal'])
        rauh = M('SUBTRACT', rauh, M('MULTIPLY', flaech, .10))
    else:
        L.new(b1.outputs[0], b.inputs['Normal'])
    L.new(rauh, b.inputs['Roughness'])
    hs = N.new('ShaderNodeHueSaturation'); hs.inputs['Color'].default_value = srgb(col)
    L.new(M('ADD', M('MULTIPLY', noise(2.5, 3), .3), .85), hs.inputs['Value']); L.new(hs.outputs[0], b.inputs['Base Color'])
    b.inputs['Subsurface Weight'].default_value = sss; b.inputs['Subsurface Scale'].default_value = weit
    b.inputs['Subsurface Radius'].default_value = (1, .6, .4)
    b.inputs['Specular IOR Level'].default_value = spec
    b.inputs['Sheen Weight'].default_value = .1; b.inputs['Sheen Roughness'].default_value = .6
    if beule:
        v2 = N.new('ShaderNodeTexVoronoi'); v2.feature = 'SMOOTH_F1'; v2.inputs['Scale'].default_value = 3.4 * beulgroesse
        v2.inputs['Smoothness'].default_value = .6; L.new(co, v2.inputs['Vector'])
        dh = M('ADD', M('MULTIPLY', noise(1.8 * beulgroesse, 2), .6), M('MULTIPLY', v2.outputs['Distance'], .55))
        ds = N.new('ShaderNodeDisplacement'); ds.inputs['Midlevel'].default_value = .55; ds.inputs['Scale'].default_value = beule
        L.new(dh, ds.inputs['Height']); L.new(ds.outputs[0], o.inputs['Displacement']); m.displacement_method = 'BOTH'
    _mat[key] = m
    return m


def klein(col, **k):
    """Knete für kleine Teile: weniger Beulen, keine Fingerabdrücke."""
    k = {'beule': .02, 'beulgroesse': 2.2, **k}
    return knete(col, **k)


def metallgrau(col, **k):
    return knete(col, **{'rough': .53, 'sss': .25, 'weit': .02, 'spec': .42, **k})


def leucht(mitte, rand, staerke, eigen=1.):
    """Leuchtende Knete, in der Mitte heller. Stärke über 1 lässt Rot rosa werden."""
    key = ('leucht', mitte, rand, staerke, eigen)
    if key in _mat:
        return _mat[key]
    m = bpy.data.materials.new('leucht'); m.use_nodes = True; N = m.node_tree.nodes; L = m.node_tree.links
    b = [n for n in N if n.type == 'BSDF_PRINCIPLED'][0]
    lw = N.new('ShaderNodeLayerWeight'); lw.inputs['Blend'].default_value = .45
    mx = N.new('ShaderNodeMix'); mx.data_type = 'RGBA'
    L.new(lw.outputs['Facing'], mx.inputs['Factor'])
    farb = [s for s in mx.inputs if s.type == 'RGBA']; aus = [s for s in mx.outputs if s.type == 'RGBA'][0]
    farb[0].default_value = srgb(mitte); farb[1].default_value = srgb(rand)
    L.new(aus, b.inputs['Emission Color'])
    b.inputs['Base Color'].default_value = tuple(v * eigen for v in srgb(rand)[:3]) + (1,)
    b.inputs['Emission Strength'].default_value = staerke; b.inputs['Roughness'].default_value = .38
    _mat[key] = m
    return m


# ------------------------------------------------------------------ Helfer für Oberflächen
def einzel(f, x, y, z):
    return float(f([np.array([x], np.float32), np.array([y], np.float32), np.array([z], np.float32)])[0])


def auf(f, x, z, start=-1.2):
    """Punkt und Richtung auf der Vorderseite einer Form."""
    y = start
    for _ in range(80):
        d = einzel(f, x, y, z)
        if d < .0008:
            break
        y += d * .8
    e = .02
    n = Vector((einzel(f, x + e, y, z) - einzel(f, x - e, y, z), einzel(f, x, y + e, z) - einzel(f, x, y - e, z), einzel(f, x, y, z + e) - einzel(f, x, y, z - e))).normalized()
    return Vector((x, y, z)), n


def achsen(n, dreh=0.):
    """Spalten: seitlich, heraus, hoch."""
    n = Vector(n).normalized(); u = Vector((0, 0, 1)).cross(n)
    u = -u if u.x < 0 else u
    u.normalize(); w = u.cross(n); w = -w if w.z < 0 else w
    c, s = math.cos(dreh), math.sin(dreh)
    u2 = u * c + w * s; w2 = w * c - u * s
    return Matrix((u2, n, w2)).transposed()


def pad(f, x, z, r, dreh=0., raus=0.):
    """Flach aufgedrücktes Plättchen. Gibt Form, Mitte, Richtung und Achsen zurück."""
    c, n = auf(f, x, z); R = achsen(n, math.radians(dreh)); c = c + n * raus
    return (lambda p, plus=0.: ell(p, c, [v + plus for v in r], R)), c, n, R


def linie(f, pts, raus):
    """Linie (x, z) auf die Oberfläche legen, um raus angehoben."""
    aus = []
    for x, z in pts:
        c, n = auf(f, x, z); aus.append(tuple(c + n * raus))
    return aus


# ------------------------------------------------------------------ Hände
def hand(ort, finger, innen, daumen, form, mat, gross=1., griff=(.06, .08), ding=None):
    """finger: Richtung der Finger, innen: Richtung der Handfläche, daumen: +1 oder -1.
    griff: halbe Dicke des Dings und wie weit die Fingerspitzen darauf liegen (None: ganz herum).
    ding: Form, die aus der Hand ausgespart wird, damit beides sauber aneinander liegt."""
    F = Vector(finger).normalized(); I = Vector(innen); I = (I - F * I.dot(F)).normalized()
    T = F.cross(I) * daumen
    R = Matrix((T, I, F)).transposed(); o = Vector(ort)

    def f(p):
        q = [v / gross for v in lokal(p, o, R)]
        q = wackel(q, 2., .004, 9.)
        if form == 'offen':
            d = ell(q, (0, 0, .105), (.108, .062, .115))
            for a, b, r in (((-.058, 0, .15), (-.100, .010, .235), .043), ((0, 0, .16), (-.004, -.004, .270), .046), ((.052, 0, .15), (.088, .010, .240), .043)):
                d = smin(d, rolle(q, (a, b), (r, r * .96)), .028)
            d = smin(d, rolle(q, ((.05, .01, .065), (.125, .022, .105), (.175, .02, .165)), (.045, .043, .038)), .035)
            d = smax(d, .055 - np.sqrt(q[0] ** 2 + (q[1] - .098) ** 2 + (q[2] - .1) ** 2), .05)
        elif form == 'locker':       # Fäustling, leicht gekrümmt
            d = ell(q, (0, 0, .085), (.098, .070, .105))
            d = smin(d, ell(q, (-.004, .022, .165), (.100, .066, .078)), .05)
            for x in (-.034, .032):
                d = smax(d, -rolle(q, ((x, -.075, .150), (x * 1.1, -.045, .235), (x * 1.1, .03, .262)), (.008, .012, .012)), .018)
            d = smin(d, rolle(q, ((.05, .015, .045), (.112, .030, .085), (.128, .050, .150)), (.044, .043, .038)), .022)
        elif form == 'kinn':         # Zeigefinger am Kinn, Rest eingerollt
            d = ell(q, (-.006, .01, .085), (.102, .076, .100))
            for x in (-.070, -.020):
                d = smin(d, rolle(q, ((x, -.030, .110), (x, .005, .165), (x, .06, .150)), (.040, .042, .036)), .018)
            d = smin(d, rolle(q, ((.034, -.02, .10), (.046, -.012, .19), (.040, .012, .275)), (.045, .043, .040)), .020)
            d = smin(d, rolle(q, ((-.05, -.03, .03), (-.03, -.075, .085), (.030, -.072, .120)), (.040, .040, .036)), .012)
        elif form == 'faust':
            d = ell(q, (0, .0, .085), (.108, .078, .098))
            for t in (-.078, -.026, .026, .076):
                d = smin(d, rolle(q, ((t, -.03, .135), (t, .045, .165), (t, .092, .115), (t, .078, .060)), (.034, .035, .034, .032)), .010)
            d = smin(d, rolle(q, ((.07, .015, .075), (.135, .015, .095), (.205, .008, .092), (.262, -.012, .080)), (.056, .054, .052, .047)), .028)
        elif form == 'zeige':        # Zeigefinger lang gestreckt, Rest eingerollt
            d = ell(q, (-.006, .008, .085), (.104, .078, .098))
            for x in (-.074, -.022):
                d = smin(d, rolle(q, ((x, -.030, .110), (x, .020, .166), (x, .074, .140), (x, .070, .085)), (.040, .042, .038, .034)), .014)
            d = smin(d, rolle(q, ((.034, -.012, .10), (.044, -.010, .20), (.048, .000, .358)), (.055, .055, .053)), .022)
            d = smin(d, rolle(q, ((.070, .010, .040), (.085, .062, .090), (.020, .098, .118)), (.042, .042, .037)), .012)
        elif form == 'schale':       # hohle Hand, Finger beieinander und nach vorn gebogen
            d = ell(q, (0, 0, .100), (.112, .064, .110))
            for x, oben in ((-.072, .245), (0, .272), (.072, .248)):
                d = smin(d, rolle(q, ((x * .9, -.010, .13), (x * 1.12, .000, oben - .050), (x * 1.12, .040, oben + .015)), (.046, .045, .042)), .010)
            d = smin(d, rolle(q, ((.05, .01, .065), (.122, .030, .105), (.160, .055, .165)), (.045, .043, .039)), .03)
            d = smax(d, .060 - np.sqrt(q[0] ** 2 + (q[1] - .098) ** 2 + (q[2] - .10) ** 2), .05)
        elif form == 'griff':        # Finger auf der einen Seite, Daumen auf der anderen
            ro, la = griff[0] / gross + .034, griff[1]
            zc, yo = .088, .030 + ro
            d = ell(q, (0, -.006, zc - .006), (.108, .066, .096))
            for t, k in ((-.070, -.014), (0, .008), (.070, -.004)):
                if la is None:
                    pts = [(t * (1 - .1 * j / 5), yo - ro * math.cos(w), zc + ro * math.sin(w)) for j, w in enumerate(math.radians(v) for v in (0, 35, 70, 105, 140, 172))]
                    ra = (.044, .046, .045, .044, .042, .038)
                else:
                    e = la / gross + k
                    pts = [(t, yo - ro * math.cos(w), zc + ro * math.sin(w)) for w in (math.radians(v) for v in (0, 32, 64, 90))] + [(t * .98, yo + e * .5, zc + ro + .004), (t * .95, yo + e, zc + ro - .004)]
                    ra = (.044, .046, .046, .045, .044, .040)
                d = smin(d, rolle(q, pts, ra), .012)
            if la is None:
                pts = [(.070 + .012 * j, yo - ro * math.cos(w), zc - ro * math.sin(w)) for j, w in enumerate(math.radians(v) for v in (10, 50, 95, 135))]
            else:
                pts = [(.045, yo - ro, zc - .03), (.040, yo - ro * .5, zc - ro * .9), (.035, yo + la / gross * .8, zc - ro)]
            d = smin(d, rolle(q, pts, (.046, .046, .044, .040)[:len(pts)]), .022)
        d = d * gross
        return d if ding is None else smax(d, -ding(p), .010)
    return netz('hand', f, mat, .0095)


def arm(s, e, w, r, mat, ding=None, n=14):
    """Arm als gebogene Rolle: s Schulter, e Ellbogen, w Handgelenk. Gibt die Richtung am Ende zurück."""
    pts = bogen(s, e, w, n)
    rad = [r[0] + (r[1] - r[0]) * i / (len(pts) - 1) for i in range(len(pts))]
    roh = lambda p: rolle(wackel(p, 4., .006, 6.), pts, rad)
    netz('arm', roh if ding is None else lambda p: smax(roh(p), -ding(p), .012), mat, .0105)
    return (Vector(pts[-1]) - Vector(pts[-2])).normalized()


def fuss(x, y, dreh, mat, hoch=0., kipp=0.):
    c, si = math.cos(math.radians(dreh)), math.sin(math.radians(dreh))

    def f(p):
        a, b = p[0] - x, p[1] - y
        u, v, h = a * c + b * si, -a * si + b * c, p[2] - hoch
        k, j = math.cos(kipp), math.sin(kipp)
        q = wackel((u, v * k - h * j, v * j + h * k), 1. + x * 5, .006, 6.)
        d = rolle((q[0] * .92, q[1], q[2]), ((0, .07, .105), (0, -.15, .112)), (.115, .142))
        d = smax(d, .012 - q[2], .05)
        return d
    return netz('fuss', f, mat, .011)


# ------------------------------------------------------------------ Dinge in der Hand
# Jedes Ding gibt seine Hülle (für die Hände) und seine Teile zurück: Form, Farbe, Maschenweite.
# Vorne ist -y. aufbauen() stellt es an seinen Platz.
def kasten(q, halb, r):
    """Quader mit runden Kanten. halb: halbe Breite, Tiefe und Höhe."""
    w = [np.abs(q[i]) - halb[i] + r for i in range(3)]
    return np.sqrt(sum(np.maximum(v, 0) ** 2 for v in w)) + np.minimum(np.maximum(np.maximum(w[0], w[1]), w[2]), 0) - r


def blase():
    """Sprechblase mit Ausrufezeichen."""
    def umriss(q):
        x, z = q[0], q[2]
        w = np.sqrt((np.abs(x) / .41) ** 2.6 + (np.abs(z) / .285) ** 2.6) + 1e-6
        d = (w - 1) * .285 * .92
        zipfel = rolle((x, 0 * x, z), ((-.12, 0, -.16), (-.21, 0, -.29), (-.285, 0, -.385)), (.115, .070, .028))
        return smin(d, zipfel, .05)
    form = lambda q: smax(umriss(q), np.abs(q[1]) - .088, .085)
    strich = lambda q: smax(rolle(q, ((0, -.088, .165), (0, -.088, -.030)), (.066, .042)), np.abs(q[1] + .088) - .052, .03)
    punkt = lambda q: ell(q, (0, -.085, -.150), (.060, .046, .058))
    return form, [(form, klein(CREME, sss=.3, weit=.02, beule=.022), .010),
                  (strich, klein(TINTE, beule=0, rough=.42, sss=.1, weit=.01, korn=.3), .008),
                  (punkt, klein(TINTE, beule=0, rough=.42, sss=.1, weit=.01, korn=.3), .008)]


def geschenk():
    """Päckchen mit Deckel, Band und Schleife."""
    b, t, h = .285, .225, .215
    unten = lambda q: kasten(q, (b, t, h), .05)
    deckel = lambda q: kasten((q[0], q[1], q[2] - h + .035), (b + .028, t + .028, .078), .045)
    alles = lambda q: np.minimum(unten(q), deckel(q))
    band = lambda q: smax(alles(q) - .016, np.minimum(np.abs(q[0]), np.abs(q[1])) - .056, .018)
    oben = h + .062

    def schlaufe(s):
        pts = glatt([(s * .02, -.02, oben + .02), (s * .12, -.035, oben + .135), (s * .235, -.05, oben + .135), (s * .245, -.05, oben + .045), (s * .12, -.035, oben + .012), (s * .02, -.02, oben + .02)], 22)
        return lambda q: rolle(q, pts, [.040] * 22)
    ende = lambda q: np.minimum(rolle(q, glatt([(0, -.05, oben + .02), (-.09, -.17, oben + .01), (-.12, -.262, oben - .06)], 9), [.034] * 9),
                                rolle(q, glatt([(0, -.05, oben + .02), (.07, -.18, oben + .01), (.12, -.262, oben - .04)], 9), [.034] * 9))
    knoten = lambda q: ell(q, (0, -.035, oben + .035), (.062, .058, .055))
    bl, cr = klein(BLAU, beule=.024, beulgroesse=1.6, sss=.25), klein(CREME, sss=.3, weit=.015, beule=.014)
    huelle = lambda q: np.minimum(alles(q), band(q))
    return huelle, [(unten, bl, .010), (deckel, bl, .010), (band, cr, .009), (schlaufe(-1), cr, .008), (schlaufe(1), cr, .008), (ende, cr, .008), (knoten, cr, .008)]


def schluessel():
    """Großer Schlüssel. Der Ring sitzt unten in der Mitte des Achsenkreuzes, der Bart zeigt nach oben."""
    def form(q):
        d = np.sqrt((np.sqrt((q[0] / 1.06) ** 2 + q[2] ** 2) - .140) ** 2 + (q[1] * .92) ** 2) - .060
        d = smin(d, rolle(q, ((0, 0, .17), (0, 0, .62)), (.060, .055)), .03)
        for z, l in ((.580, .165), (.450, .125)):
            d = smin(d, kasten((q[0] - l / 2 - .01, q[1], q[2] - z), (l / 2 + .03, .050, .047), .036), .018)
        return d
    bund = lambda q: ell(q, (0, 0, .245), (.096, .088, .046))
    return form, [(form, klein(BLAU, beule=.018, sss=.25), .009), (bund, klein(CREME, sss=.3, weit=.015, beule=.012), .008)]


def stecker():
    """Runder Stecker mit zwei Stiften. Die Stifte zeigen in die Richtung +x, hinten ist der Griff."""
    def koerper(q):
        d = rolle(q, ((-.40, 0, 0), (-.16, 0, 0)), (.066, .078))
        return smin(d, smax(rolle(q, ((-.12, 0, 0), (.10, 0, 0)), (.125, .175)), q[0] - .02, .045), .05)
    stifte = lambda q: np.minimum(*[rolle(q, ((.0, 0, s * .075), (.165, 0, s * .075)), (.037, .037)) for s in (-1, 1)])
    return koerper, [(koerper, klein(BLAU, beule=.016, sss=.25), .009), (stifte, klein(CREME, sss=.3, weit=.015, beule=.008), .007)]


def dose():
    """Steckdose. Die Seite mit den Löchern zeigt in die Richtung -x."""
    platte = lambda q: kasten(q, (.085, .215, .215), .065)

    def form(q):
        r = np.sqrt(q[1] ** 2 + q[2] ** 2)
        d = smax(platte(q), -np.maximum(r - .152, q[0] + .040), .018)
        for s in (-1, 1):
            d = smax(d, -rolle(q, ((-.12, 0, s * .075), (.03, 0, s * .075)), (.040, .040)), .008)
        return d
    loch = lambda q: np.minimum(*[rolle(q, ((-.005, 0, s * .075), (.03, 0, s * .075)), (.046, .046)) for s in (-1, 1)])
    return platte, [(form, klein(CREME, sss=.3, weit=.015, beule=.014), .008), (loch, klein(TINTE, beule=0, rough=.5), .008)]


def schnur(pts, dicke=.034, farbe=BLAU):
    """Gebogene Schnur durch die Punkte."""
    weg = glatt(pts, 60)
    f = lambda q: rolle(q, weg, [dicke] * 60)
    return f, [(f, klein(farbe, beule=.008, sss=.25), .008)]


def schild():
    """Schild mit hellem Rand, leicht gewölbt."""
    B, H = .345, .60
    R = (B * B + H * H) / (2 * B); c = R - B

    def umriss(q):
        x, z = q[0], q[2]
        rund = smax(np.sqrt((x + c) ** 2 + z ** 2) - R, np.sqrt((x - c) ** 2 + z ** 2) - R, .05)
        return smax(rund, z - .215 - .05 * np.cos(x * 9.), .06)
    tiefe = lambda q: q[1] - .55 * q[0] ** 2
    ganz = lambda q: smax(umriss(q), np.abs(tiefe(q)) - .062, .05)
    rand = lambda q: smax(smax(umriss(q), np.abs(tiefe(q)) - .068, .06), -(umriss(q) + .075), .03)
    feld = lambda q: smax(umriss(q) + .060, np.abs(tiefe(q) + .004) - .050 + .10 * (q[0] ** 2 + (q[2] * .7) ** 2), .03)
    return ganz, [(rand, klein(SILBER, rough=.5, sss=.25, weit=.02, beule=.014), .009), (feld, klein(WEINROT, rough=.5, sss=.2, beule=.024, beulgroesse=1.6), .010)]


DINGE = {'blase': blase, 'geschenk': geschenk, 'schluessel': schluessel, 'stecker': stecker, 'dose': dose, 'schnur': schnur, 'schild': schild}


def aufbauen(name, ort=(0, 0, 0), dreh=(0, 0, 0), gross=1., **werte):
    """Ein Ding an seinen Platz stellen. Gibt seine Hülle zurück, damit Hände sie aussparen können."""
    R = Euler([math.radians(v) for v in dreh]).to_matrix()
    huelle, teile = DINGE[name](**werte)

    def setzen(f):
        return lambda p: f([v / gross for v in lokal(p, ort, R)]) * gross
    for f, mat, v in teile:
        netz(name, setzen(f), mat, v)
    return setzen(huelle)


# ------------------------------------------------------------------ Gesichter
def mund(f, art, extra):
    """Liefert (Kopfform mit Mund, Liste von Teilen)."""
    teile = []
    if art[0] == 'linie':          # eingelegte dunkle Rolle
        _, pts, r = art
        n = 25
        # weiche Kurve durch die Stützpunkte
        kurve = glatt(pts, n)
        weg = linie(f, kurve, -.004)
        rad = [r * (.55 + .45 * min(1, min(i, n - 1 - i) / 5)) for i in range(n)]
        rille = [v + .013 for v in rad]
        g = lambda p, f=f: smax(f(p), -rolle(p, weg, rille), .022)
        for ende in (kurve[0], kurve[-1]):   # Mundwinkel eindrücken
            c, nn = auf(f, *ende)
            g = (lambda p, g=g, c=c, nn=nn: delle(g(p), p, c, nn, .045, .012, .02))
        teile.append(('mund', lambda p: rolle(p, weg, rad), extra['tinte'], .007))
        return g, teile
    if art[0] == 'offen':          # offener Mund: oben fast gerade, unten rund
        _, x0, z0, b, h, schief, zunge = art
        sh = math.tan(math.radians(schief))

        def flach(p):
            x = p[0] - x0; z = p[2] - z0 - x * sh
            oval = (np.sqrt((x / b) ** 2 + (z / h) ** 2) - 1) * min(b, h) * .9
            deckel = z - .10 * h - .55 * h * (x / b) ** 2
            return smax(oval, deckel, .035)
        g = lambda p, f=f: smax(f(p), -np.maximum(flach(p), p[1] + .15), .028)
        teile.append(('mundinnen', lambda p: f(p) + .085, extra['mund'], .016))
        if zunge:
            c, n = auf(f, x0, z0 - h * .82)
            teile.append(('zunge', lambda p: smax(ell(p, c - n * .055 + Vector((0, 0, -.005)), (b * .62, .06, h * .52)), f(p) + .022, .02), extra['zunge'], .008))
        return g, teile
    raise ValueError(art[0])


def glatt(pts, n):
    """Weiche Kurve genau durch die Punkte, für zwei oder drei Achsen."""
    P = [pts[0]] + list(pts) + [pts[-1]]; aus = []
    m = len(pts) - 1
    for i in range(n):
        t = i / (n - 1) * m; k = min(int(t), m - 1); t -= k
        a, b, c, d = P[k], P[k + 1], P[k + 2], P[k + 3]
        aus.append(tuple(.5 * (2 * b[j] + (c[j] - a[j]) * t + (2 * a[j] - 5 * b[j] + 4 * c[j] - d[j]) * t * t + (3 * b[j] - a[j] - 3 * c[j] + d[j]) * t ** 3) for j in range(len(a))))
    return aus


def braue(f, x, z, breit, hoch, dreh, r, raus=.012):
    """Gebogene Rolle: hoch = Wölbung, dreh = Neigung in Grad (positiv: rechte Seite höher)."""
    c, s = math.cos(math.radians(dreh)), math.sin(math.radians(dreh)); pts = []
    for i in range(13):
        t = -1 + i / 6; a = t * breit; b = hoch * (1 - t * t)
        pts.append((x + a * c - b * s, z + a * s + b * c))
    weg = linie(f, pts, raus)
    rad = [r * (.62 + .38 * (1 - abs(-1 + i / 6) ** 2.5)) for i in range(13)]
    return lambda p, plus=0.: rolle(p, weg, [v + plus for v in rad])


# ------------------------------------------------------------------ Figuren
HALS = {'jarvis': (.93, .53, 1.045), 'ultron': (.955, .535, 1.)}         # Höhe des Halses, Weg zur Kopfmitte, Kopfgröße
SCHULTER = {'jarvis': (.245, .0, .735), 'ultron': (.315, .0, .735)}


def jarvis(P, nur_kopf=False, nur_gesicht=False):
    am = knete(BERNSTEIN, beule=.036); or_ = knete(ORANGE, beule=.03, beulgroesse=1.6)
    ork = klein(ORANGE, beule=.012); cr = klein(CREME, sss=.3, weit=.015); ti = klein(TINTE, beule=0, rough=.36, sss=.1, weit=.01, korn=.2)
    wa = klein(WANGE, beule=.012); br = klein(BRAUN, beule=.012)
    zus = {'tinte': ti, 'mund': klein(MUND, beule=0, rough=.5), 'zunge': klein(ZUNGE, beule=.01)}
    B, K = haltung(P, *HALS['jarvis'])

    # Kopf
    def roh(p):
        q = wackel(p, .3, .012, 3.1)
        d = ell(q, (0, .01, .02), (.625, .58, .565))
        return smin(d, ell(q, (0, -.03, -.14), (.605, .55, .43)), .12)
    G = P['gesicht']; f, teile = mund(roh, G['mund'], zus)
    aus = []
    lid = G.get('lid', 0)               # 0 offen bis 1 zu, für das Blinzeln
    for i, s in enumerate((-1, 1)):
        x = s * .205 + G.get('blick', (0, 0))[0]; z = -.015 + G.get('blick', (0, 0))[1]
        if G['augen'][i] == 'zu' or lid == 1:
            tief, rund = (.045, .085) if G['augen'][i] == 'zu' else G.get('lidbogen', (.050, .050))
            weg = linie(roh, [(x + t * .098, z - tief + rund * (1 - t * t)) for t in (j / 7 for j in range(-7, 8))], .0)
            rad = [.026 * (.6 + .4 * min(1, min(j, 14 - j) / 4)) for j in range(15)]
            g = lambda p, plus=0., weg=weg, rad=rad: rolle(p, weg, [v + plus for v in rad])
            aus.append(('auge', g, ti, .007))
        else:
            hh = {'auf': .118, 'gross': .128, 'halb': .1}[G['augen'][i]]
            if lid:                     # halb zu: das Auge wird flacher und sinkt etwas
                z -= hh * lid * .5; hh *= 1 - lid * 1.1
            g, *_ = pad(roh, x, z, (.083, .040, hh), s * -3)
            aus.append(('auge', g, ti, .008))
            gl, *_ = pad(lambda p, g=g: g(p), x + .030, z + hh * .42, (.020, .010, .019) if lid else (.027, .013, .031), -15)
            aus.append(('glanz', gl, cr, .005))
            if not lid:
                g2, *_ = pad(lambda p, g=g: g(p), x - .028, z - hh * .45, (.012, .008, .013))
                aus.append(('glanz2', g2, cr, .004))
        f = (lambda p, f=f, g=g: smax(f(p), -g(p, .008), .016))
        bz, bd, bh = G['brauen'][i]
        b = braue(roh, s * .215 + G.get('blick', (0, 0))[0] * .6, .175 + bz, .088, .026 + bh, bd, .023)
        aus.append(('braue', b, br, .007)); f = (lambda p, f=f, b=b: smax(f(p), -b(p, .004), .012))
        w, *_ = pad(roh, s * .385, -.175 + G.get('wange', 0), (.092, .018, .066), s * -12)
        aus.append(('wange', w, wa, .008))
    for x, y, z, r, t in ((-.36, -.34, .30, .13, .026), (.30, .05, .47, .17, .036), (.52, -.24, -.02, .10, .018), (-.50, -.12, -.22, .14, .024)):
        n = Vector((x, y, z)).normalized(); c = n.copy()
        for _ in range(40):
            c -= n * einzel(roh, *c) * .8
        f = (lambda p, f=f, c=c, n=n, r=r, t=t: delle(f(p), p, c, n, r, t))
    netz('kopf', f, knete(BERNSTEIN, beule=.036, abdruck=drucke(roh, (.30, -.32, 38))), .0105, K)
    for n, g, m, v in teile + aus:
        netz(n, g, m, v, K)
    if nur_gesicht:
        return

    # Ring: Segmente mit Lücken, vorne hoch über die Stirn
    rk, rr = P.get('ring', (22, -11))
    RM = Euler((math.radians(-rk), math.radians(rr), 0)).to_matrix()
    mitte = Vector((0, .02, .115))

    def stueck(a0, a1, rad, dick, kerben, seed):
        n = max(10, int((a1 - a0) * 22)); weg = []; ra = []
        for i in range(n):
            a = a0 + (a1 - a0) * i / (n - 1); e = min(i, n - 1 - i) / 3.
            rx = rad * (1 + .005 * math.sin(3 * a + seed))
            weg.append(tuple(mitte + RM @ Vector((rx * math.cos(a), rx * .97 * math.sin(a), .005 * math.sin(2 * a + seed)))))
            ra.append(dick * min(1, .62 + .38 * min(1, e)) * (1 + .06 * math.sin(5 * a + seed)))
        ker = [mitte + RM @ Vector((rad * math.cos(a), rad * .97 * math.sin(a), 0)) for a in kerben]
        ri = [RM @ Vector((-math.sin(a), math.cos(a), 0)) for a in kerben]

        def f(p):
            d = rolle(p, weg, ra)
            for c, t in zip(ker, ri):
                q = [p[j] - c[j] for j in range(3)]
                laengs = q[0] * t[0] + q[1] * t[1] + q[2] * t[2]
                nah = np.sqrt(q[0] ** 2 + q[1] ** 2 + q[2] ** 2)
                d = np.where(nah < dick * 1.8, smax(d, -np.maximum(np.abs(laengs) - .004, dick * .80 - nah), .012), d)
            return d
        return f
    g = math.radians
    for i, (a, b) in enumerate(((g(-168), g(-112)), (g(-104), g(-34)), (g(-26), g(66)), (g(76), g(182)))):
        ker = [a + (b - a) * t for t in ((.3, .42, .54) if i == 1 else (.5, .62) if i == 0 else ())]
        netz('ring', stueck(a, b, .775 if nur_kopf else .835, .052, ker, i * 2.), ork, .0095, K)
    for i, (a, b) in enumerate(((g(-150), g(-72)), (g(-64), g(60)), (g(70), g(200)))):
        netz('ringinnen', stueck(a, b, .702 if nur_kopf else .752, .027, (), i * 2. + 1), cr, .008, K)
    if nur_kopf:
        return

    # Körper
    def rumpf(p):
        q = wackel(p, 1.1, .010, 4.2)
        return smin(ell(q, (0, .0, .42), (.355, .31, .30)), ell(q, (0, .01, .70), (.255, .23, .27)), .16)
    kn, n = auf(rumpf, 0, .50)
    R = achsen(n)

    def rumpf2(p):
        d = smax(rumpf(p), -ell(p, kn, (.118, .05, .118), R), .02)
        d = delle(d, p, *auf(rumpf, .24, .30), .11, .02)
        return delle(d, p, *auf(rumpf, -.17, .72), .10, .016)
    netz('rumpf', rumpf2, knete(BERNSTEIN, beule=.036, abdruck=drucke(rumpf, (-.17, .31, -35))), .0105, B)
    netz('knopfring', lambda p: reif(p, kn + n * .012, R, .103, .031), klein(KNOPFRING, beule=.012), .008, B)
    netz('knopf', lambda p: ell(p, kn + n * .004, (.082, .043, .082), R), leucht(GOLD_MITTE, GOLD_RAND, .90, .3), .008, B)
    beine(P, am, or_, .125)
    arme(P, B, am, or_, 1.12, (.098, .080), SCHULTER['jarvis'])


def drucke(f, *stellen):
    """Fingerabdrücke auf der Vorderseite: (x, z, Drehung)."""
    return tuple((tuple(round(v, 4) for v in c), tuple(round(v, 4) for v in n), d) for (c, n), d in ((auf(f, x, z), d) for x, z, d in stellen))


def haltung(P, hals, bis_mitte, kopfgross=1.):
    """Matrizen für Rumpf und Kopf."""
    hx, neig, vor = P.get('huefte', (0, 0, 0))
    B = Matrix.Translation((hx, 0, .16)) @ Euler((math.radians(vor), math.radians(neig), math.radians(P.get('drehung', 0)))).to_matrix().to_4x4() @ Matrix.Translation((0, 0, -.16))
    nick, seite, dreh = P['kopf']
    H = B @ Vector((0, 0, hals))
    K = Matrix.Translation(H) @ (Euler((0, math.radians(seite), 0)).to_matrix() @ Euler((math.radians(nick), 0, math.radians(dreh))).to_matrix()).to_4x4() @ Matrix.Translation((0, -.015, bis_mitte * kopfgross)) @ Matrix.Scale(kopfgross, 4)
    return B, K


def beine(P, bein, schuh, r):
    hx = P.get('huefte', (0, 0, 0))[0]
    for i, s in enumerate((-1, 1)):
        x, y, d, hoch, kipp = (*P.get('fuesse', ((-.2, 0, -16), (.2, 0, 16)))[i], 0, 0)[:5]
        _teil[0] = f'bein {i}'
        netz('bein', lambda p: rolle(wackel(p, s, .006, 6.), ((hx + s * .15, 0, .34), (x, y + .03, .13 + hoch)), (r * 1.1, r * (.6 if hoch else 1))), bein, .0105)
        _teil[0] = f'fuss {i}'
        fuss(x, y, d, schuh, hoch, math.radians(kipp))
    _teil[0] = ''


def arme(P, B, stoff, handstoff, gross, r, schulter, manschette=None):
    formen = []
    for k, (name, werte) in enumerate(P.get('dinge', ())):
        _teil[0] = f'ding {k}'
        formen.append(aufbauen(name, **werte))
    for i, s in enumerate((-1, 1)):
        a = P['arme'][i]
        ding = formen[a['an']] if 'an' in a else None
        S = B @ Vector((s * schulter[0], schulter[1], schulter[2]))
        _teil[0] = f'arm {i}'
        ri = arm(S, a['ell'], a['hand'], r, stoff, ding, a.get('fein', 14))
        F = Vector(a.get('finger', tuple(ri)))
        o = Vector(a['hand']) - F.normalized() * .012
        _teil[0] = f'hand {i}'
        hand(o, F, a['innen'], a.get('daumen', 1), a['form'], handstoff, a.get('gross', gross), a.get('griff', (.06, .08)), ding)
        if manschette and not a.get('ohne'):
            c = Vector(a['hand']) - ri * .035; R = achsen_frei(ri)
            _teil[0] = f'manschette {i}'
            netz('manschette', lambda p: smax(reif(p, c, R, .052, .052), np.abs(lokal(p, c, R)[1]) - .034, .03), manschette, .009)
    _teil[0] = ''


def achsen_frei(n):
    """Achsenkreuz für eine Rolle, die in Richtung n läuft."""
    n = Vector(n).normalized(); h = Vector((0, 0, 1)) if abs(n.z) < .9 else Vector((1, 0, 0))
    u = h.cross(n).normalized(); w = u.cross(n)
    return Matrix((u, n, w)).transposed()


def ultron(P, nur_kopf=False, nur_gesicht=False):
    gr = metallgrau(GRAU, beule=.036); hg = metallgrau(HELLGRAU, beule=.03, beulgroesse=1.6); du = metallgrau(DUNKEL, rough=.5, sss=.2, beule=.045)
    duk = klein(DUNKEL, rough=.5, sss=.2, weit=.02, spec=.5); ohr = klein(HELLGRAU, rough=.48, sss=.25, weit=.02, spec=.5, beule=.014)
    brk = klein(BRAUE, rough=.5, sss=.1, weit=.01, spec=.5, beule=.012); na = klein(NAHT, sss=.2, weit=.01, beule=.008)
    cr = klein(CREME, sss=.3, weit=.015); ti = klein(SCHWARZ, beule=0, rough=.42, sss=.05, weit=.01, korn=.2)
    rot = leucht(ROT_MITTE, ROT_RAND, .72, .25)
    zus = {'tinte': ti, 'mund': klein(MUND_ULTRON, beule=0, rough=.5), 'zunge': klein(ZUNGE_ULTRON, beule=.01)}
    B, K = haltung(P, *HALS['ultron'])

    def roh(p):
        x, y, z = wackel(p, .9, .010, 3.3)
        w = 1.0 + .10 * np.clip(z / .6, -1, 1) - .04 * np.clip(z / .6, 0, 1) ** 2
        d = ell((x / w, y / (1 + (w - 1) * .6), z), (0, 0, 0), (.570, .535, .575)) * .95
        return smin(d, ell((x, y, z), (0, -.08, -.31), (.37, .38, .22)), .16)      # Kinn
    G = P['gesicht']; f, teile = mund(roh, G['mund'], zus); aus = []
    bx, bz_ = G.get('blick', (0, 0))
    for i, s in enumerate((-1, 1)):
        x, z = s * .212, -.035
        sock, *_ = pad(roh, x, z, (.142, .034, .128), s * 5, -.006)
        f = (lambda p, f=f, k=sock: smax(f(p), -k(p, .012), .024))
        art = G['augen'][i]; lid = G.get('lid', 0); kante, saum = .046, .052
        if lid and art in ('auf', 'halb'):      # Blinzeln: das Lid kommt von oben
            oben = .046 if art == 'halb' else .100
            art = 'halb'; kante = oben + (-.056 - oben) * lid; saum = kante + .006
        ax, az = x + bx, z + bz_
        kug = (.098, .062, .098) if art == 'froh' else (.092, .062, .092)
        g, *_ = pad(roh, ax, az, kug, 0, -.012)
        augeform = g
        if art == 'froh':       # von unten zugekniffen
            augeform = lambda p, g=g, ax=ax, az=az: smax(g(p), -(np.sqrt((p[0] - ax) ** 2 + (p[2] - az + .140) ** 2) - .118), .012)
        elif art == 'halb':     # entspannt: Lid von oben
            augeform = lambda p, g=g, az=az, kante=kante: smax(g(p), p[2] - az - kante, .012)
        # Augen ganz zu: Unter dem Lid ist dann graue Knete. Sonst schaut ein roter Streifen heraus wie eine Zunge.
        aus.append(('hoehle', sock, duk, .0085)); aus.append(('auge', augeform, gr if lid == 1 else rot, .0065))
        hz = {'froh': .055, 'halb': kante - .024 if lid else .022}.get(art, .036)
        if lid < 1:
            gl, *_ = pad(augeform, ax + .030, az + hz, (.019, .010, .019) if art != 'froh' else (.015, .009, .013))
            aus.append(('glanz', gl, cr, .0045))
        if art == 'halb':
            lidform = lambda p, g=g, az=az, saum=saum: smax(g(p, .012), -(p[2] - az - saum), .012)
            aus.append(('lid', lidform, gr, .007))
        hoch, dreh, woelb = G['brauen'][i]
        b = braue(roh, s * .218, .148 + hoch, .118, .022 + woelb, dreh, .033, .016)
        aus.append(('braue', b, brk, .0075)); f = (lambda p, f=f, b=b: smax(f(p), -b(p, .005), .014))
        # rote Nähte vom Scheitel zur Stirn
        weg = linie(roh, glatt([(s * .155, .535), (s * .150, .46), (s * .134, .39), (s * .120, .315)], 14), -.002)
        aus.append(('naht', lambda p, weg=weg: rolle(p, weg, [.0125] * 14), na, .006))
        f = (lambda p, f=f, weg=weg: smax(f(p), -rolle(p, weg, [.018] * 14), .012))
        # Ohren
        ox = s * .555
        aus.append(('ohrscheibe', lambda p, s=s, ox=ox: smax(ell(p, (ox, .02, -.03), (.085, .158, .158)), -ell(p, (ox + s * .095, .02, -.03), (.04, .07, .07)), .02), duk, .009))
        weg2 = [(ox + s * .055, .02, -.10), (ox + s * .085, .02, .10), (ox + s * .100, .025, .29), (ox + s * (.095 if s > 0 else .125), .03, .50 if s > 0 else .47)]
        kurve = glatt(weg2, 16)
        aus.append(('ohr', lambda p, kurve=kurve: rolle(p, kurve, [.080 - .026 * (j / 15) ** 1.4 for j in range(16)]), ohr, .009))
    for x, y, z, r, t in ((.33, -.30, .36, .12, .022), (-.40, -.14, .38, .16, .030), (-.40, -.34, -.20, .12, .020), (.40, -.32, -.24, .10, .016)):
        n = Vector((x, y, z)).normalized(); c = n.copy()
        for _ in range(40):
            c -= n * einzel(roh, *c) * .8
        f = (lambda p, f=f, c=c, n=n, r=r, t=t: delle(f(p), p, c, n, r, t))
    netz('kopf', f, metallgrau(GRAU, beule=.036, abdruck=drucke(roh, (-.33, -.25, -28))), .0105, K)
    for n, g, m, v in teile + aus:
        netz(n, g, m, v, K)
    if nur_kopf or nur_gesicht:
        return
    # Körper: breite Brust, schmales Becken, Hals
    def brust(p):
        q = wackel(p, 2.1, .009, 4.)
        return smin(ell(q, (0, 0, .69), (.335, .265, .225)), ell(q, (0, .0, .52), (.255, .225, .17)), .12)
    def becken(p):
        return ell(wackel(p, 3.1, .008, 4.), (0, 0, .345), (.265, .235, .17))
    c, n = auf(brust, 0, .69); R = achsen(n)
    def brust2(p):
        d = smax(brust(p), -ell(p, c, (.094, .05, .094), R), .02)
        d = delle(d, p, *auf(brust, .20, .55), .09, .016)
        return delle(d, p, *auf(brust, -.22, .76), .09, .014)
    netz('brust', brust2, metallgrau(DUNKEL, rough=.5, sss=.2, beule=.036, abdruck=drucke(brust, (-.20, .60, -25))), .0105, B); netz('becken', becken, du, .0105, B)
    netz('hals', lambda p: rolle(p, ((0, .01, .82), (0, .01, 1.0)), (.15, .14)), duk, .01, B)
    netz('punkt', lambda p: ell(p, c, (.076, .042, .076), R), rot, .0075, B)
    beine(P, duk, hg, .115)
    arme(P, B, gr, hg, 1.14, (.092, .078), SCHULTER['ultron'], duk)


# ------------------------------------------------------------------ Posen (links = Bildseite links)
# kopf: (nicken, zur Seite neigen, drehen) in Grad. huefte: (Versatz, neigen, vor) des Rumpfs.
# fuesse: (x, y, Drehung[, Höhe, Kippwinkel]). arme: links, rechts mit Ellbogen, Handgelenk,
# Fingerrichtung, Richtung der Handfläche, Daumenseite (1 oder -1) und Handform.
# dinge: was die Figur dabei hat (siehe DINGE), mit Ort, Drehung in Grad und Größe. Eine Hand mit
# an=0 hält das erste Ding, griff beschreibt dann, wie sie zufasst (siehe hand). fein: Stützpunkte des
# Arms, mehr davon machen eine enge Biegung rund.
POSEN = {
    'jarvis-hallo': dict(figur='jarvis', kopf=(-2, 8, 4), huefte=(.03, -4, 0), fuesse=((-.20, .0, -18), (.215, -.03, 22)),
        arme=(dict(ell=(-.52, -.12, .69), hand=(-.68, -.20, .86), finger=(-.30, -.05, 1), innen=(.10, -1, 0), daumen=1, form='offen'),
              dict(ell=(.43, -.05, .61), hand=(.46, -.16, .47), innen=(-1, 0, 0), daumen=-1, form='locker')),
        gesicht=dict(augen=('auf', 'auf'), brauen=((.012, 6, .012), (.030, -6, .016)), mund=('offen', 0, -.235, .135, .105, 0, True))),
    'jarvis-zeigen': dict(figur='jarvis', ring=(20, -11), kopf=(-1, -6, 14), huefte=(-.03, 4, 0), fuesse=((-.215, -.02, -24), (.20, .0, 14)),
        arme=(dict(ell=(-.52, -.02, .58), hand=(-.40, -.19, .43), finger=(.9, -.45, -.25), innen=(.2, 1, 0), daumen=1, form='locker'),
              dict(ell=(.48, -.14, .62), hand=(.68, -.24, .72), finger=(1, -.15, .28), innen=(-.1, -.8, 1), daumen=1, form='offen', gross=1.2)),
        gesicht=dict(augen=('auf', 'auf'), blick=(.03, 0), brauen=((-.004, 4, .006), (.045, -8, .018)), mund=('offen', .01, -.235, .085, .080, 4, True))),
    'jarvis-denken': dict(figur='jarvis', ring=(17, -11), kopf=(-9, 9, -8), huefte=(.03, -2, 0),
        arme=(dict(ell=(-.46, -.34, .57), hand=(-.25, -.58, .79), finger=(.30, .06, 1), innen=(.15, 1, 0), daumen=-1, form='kinn', gross=1.12),
              dict(ell=(.52, -.02, .58), hand=(.41, -.19, .44), finger=(-.9, -.45, -.25), innen=(-.2, 1, 0), daumen=-1, form='locker')),
        gesicht=dict(augen=('auf', 'auf'), blick=(-.045, .055), brauen=((.024, 6, .02), (-.012, 10, .0)), mund=('linie', [(-.102, -.250), (-.050, -.236), (.005, -.240), (.058, -.243), (.105, -.212)], .023), lidbogen=(.040, -.012))),
    'jarvis-froh': dict(figur='jarvis', ring=(18, -9), kopf=(-6, -8, 0), huefte=(.03, -4, 0), fuesse=((-.27, -.04, -34, .07, 24), (.19, .0, 14)),
        arme=(dict(ell=(-.49, -.10, .76), hand=(-.66, -.18, .92), finger=(-.42, -.05, 1), innen=(.1, -1, 0), daumen=1, form='offen'),
              dict(ell=(.49, -.10, .78), hand=(.66, -.18, .95), finger=(.42, -.05, 1), innen=(-.1, -1, 0), daumen=-1, form='offen')),
        gesicht=dict(augen=('zu', 'zu'), brauen=((.05, 8, .02), (.05, -8, .02)), wange=.02, mund=('offen', 0, -.215, .19, .175, 0, True))),
    'ultron-hallo': dict(figur='ultron', kopf=(0, -6, -6), huefte=(-.035, 2, 0), fuesse=((-.21, -.02, -20), (.20, .0, 16)),
        arme=(dict(ell=(-.47, -.04, .62), hand=(-.50, -.14, .47), innen=(1, 0, 0), daumen=1, form='locker'),
              dict(ell=(.53, -.14, .66), hand=(.68, -.24, .81), finger=(.22, -.08, 1), innen=(-.15, -1, 0), daumen=-1, form='offen')),
        gesicht=dict(augen=('halb', 'halb'), brauen=((.004, 3, .004), (.045, -6, .018)), mund=('linie', [(-.17, -.285), (-.05, -.310), (.08, -.288), (.185, -.220)], .024))),
    'ultron-stopp': dict(figur='ultron', kopf=(1, 3, 3), huefte=(.03, -2, 0), fuesse=((-.215, .0, -18), (.225, -.02, 24)),
        arme=(dict(ell=(-.52, -.36, .64), hand=(-.55, -.62, .80), finger=(-.04, -.12, 1), innen=(0, -1, -.05), daumen=1, form='offen', gross=1.32),
              dict(ell=(.60, .02, .60), hand=(.41, -.12, .46), finger=(-.9, -.4, -.2), innen=(-.2, 1, 0), daumen=-1, form='locker')),
        gesicht=dict(augen=('auf', 'auf'), brauen=((.022, 0, .004), (.030, 0, .006)), mund=('linie', [(-.135, -.268), (-.04, -.272), (.06, -.264), (.145, -.232)], .024))),
    'ultron-denken': dict(figur='ultron', kopf=(-5, 8, 6), huefte=(.03, -1, 0),
        arme=(dict(ell=(-.45, -.22, .49), hand=(.20, -.40, .53), finger=(1, .30, .30), innen=(0, 1, 0), daumen=1, form='locker', gross=1.05),
              dict(ell=(.45, -.16, .47), hand=(-.02, -.27, .47), finger=(-1, .1, .1), innen=(0, 1, 0), daumen=-1, form='locker', gross=1.0, ohne=True)),
        gesicht=dict(augen=('auf', 'auf'), blick=(.030, .024), brauen=((-.006, -2, .0), (.056, -6, .024)), mund=('linie', [(-.10, -.262), (-.01, -.270), (.11, -.238)], .023))),
    'ultron-froh': dict(figur='ultron', kopf=(-3, 6, 4), huefte=(.03, -2, 0), fuesse=((-.21, .0, -20), (.215, -.02, 18)),
        arme=(dict(ell=(-.54, -.22, .60), hand=(-.62, -.46, .74), finger=(.45, -.9, .1), innen=(.9, .45, 0), daumen=1, form='faust', gross=1.3),
              dict(ell=(.47, -.02, .62), hand=(.50, -.13, .47), innen=(-1, 0, 0), daumen=-1, form='locker')),
        gesicht=dict(augen=('froh', 'froh'), brauen=((.045, 4, .02), (.055, -4, .022)), mund=('offen', .01, -.235, .185, .125, 3, True))),
    'jarvis-hoch': dict(figur='jarvis', ring=(16, -9), kopf=(-8, -7, 8), huefte=(-.03, 3, 0), fuesse=((-.215, -.02, -22), (.20, .0, 14)),
        arme=(dict(ell=(-.46, -.05, .60), hand=(-.50, -.16, .45), innen=(1, 0, 0), daumen=1, form='locker'),
              dict(ell=(.62, -.12, .62), hand=(.80, -.28, .93), finger=(.06, -.05, 1), innen=(-.35, -1, 0), daumen=-1, form='zeige', gross=1.32)),
        gesicht=dict(augen=('auf', 'auf'), blick=(.035, .065), brauen=((.030, 6, .014), (.050, -8, .02)), mund=('offen', .01, -.235, .105, .092, 4, True))),
    'jarvis-runter': dict(figur='jarvis', ring=(23, -11), kopf=(8, 6, 10), huefte=(-.04, 2, 0), fuesse=((-.215, -.02, -22), (.18, .0, 12)),
        arme=(dict(ell=(-.52, -.02, .58), hand=(-.40, -.19, .43), finger=(.9, -.45, -.25), innen=(.2, 1, 0), daumen=1, form='locker'),
              dict(ell=(.70, -.12, .90), hand=(.74, -.30, .64), finger=(.05, -.08, -1), innen=(-.45, -1, 0), daumen=1, form='zeige', gross=1.32)),
        gesicht=dict(augen=('auf', 'auf'), blick=(.04, -.045), brauen=((.018, 5, .012), (.030, -6, .016)), mund=('offen', .01, -.235, .105, .085, 3, True), lidbogen=(.028, .038))),
    'jarvis-befehl': dict(figur='jarvis', kopf=(-2, -7, 6), huefte=(-.05, 2, 0), fuesse=((-.215, -.0, -18), (.20, .0, 18)),
        dinge=(('blase', dict(ort=(.22, -.50, .61), dreh=(-4, 5, 4), gross=1.08)),),
        arme=(dict(ell=(-.48, -.22, .56), hand=(-.31, -.42, .56), finger=(-.1, -1, 0), innen=(1, 0, 0), daumen=1, form='griff', griff=(.085, .08), an=0),
              dict(ell=(.68, -.16, .72), hand=(.75, -.42, .63), finger=(.1, -1, 0), innen=(-1, 0, 0), daumen=-1, form='griff', griff=(.085, .08), an=0)),
        gesicht=dict(augen=('auf', 'auf'), brauen=((.020, 6, .014), (.038, -8, .02)), mund=('offen', .01, -.235, .135, .105, 2, True))),
    'jarvis-ohr': dict(figur='jarvis', ring=(21, -23), kopf=(-2, 11, -14), huefte=(-.02, -3, 0), fuesse=((-.20, .0, -18), (.215, -.02, 20)),
        arme=(dict(ell=(-.45, -.05, .60), hand=(-.48, -.16, .45), innen=(1, 0, 0), daumen=1, form='locker'),
              dict(ell=(.88, -.10, .70), fein=40, hand=(.835, -.15, 1.05), finger=(-.06, -.02, 1), innen=(-.45, -1, 0), daumen=-1, form='schale', gross=1.38)),
        gesicht=dict(augen=('gross', 'gross'), blick=(.045, .01), brauen=((.030, 6, .016), (.055, -8, .024)), mund=('linie', [(-.105, -.225), (-.05, -.250), (.01, -.256), (.065, -.244), (.115, -.205)], .023))),
    'jarvis-geschenk': dict(figur='jarvis', ring=(18, -9), kopf=(-4, 6, -4), huefte=(.0, -1, 0),
        dinge=(('geschenk', dict(ort=(.0, -.52, .45), dreh=(0, 3, 10))),),
        arme=(dict(ell=(-.54, -.20, .52), hand=(-.38, -.62, .38), finger=(-.1, -1, 0), innen=(1, -.05, 0), daumen=1, form='griff', griff=(.06, .09), an=0),
              dict(ell=(.56, -.18, .54), hand=(.42, -.56, .40), finger=(.2, -1, 0), innen=(-1, -.2, 0), daumen=-1, form='griff', griff=(.06, .07), an=0)),
        gesicht=dict(augen=('auf', 'zu'), brauen=((.035, 6, .018), (.045, -8, .02)), wange=.01, mund=('offen', 0, -.225, .165, .135, 0, True))),
    'jarvis-schluessel': dict(figur='jarvis', ring=(20, -9), kopf=(-3, -9, 6), huefte=(-.09, 3, 0), fuesse=((-.235, -.02, -22), (.16, .0, 14)),
        dinge=(('schluessel', dict(ort=(.74, -.36, .80), dreh=(0, 5, 0))),),
        arme=(dict(ell=(-.55, -.10, .60), hand=(-.68, -.20, .66), finger=(-1, -.15, .45), innen=(.1, -.9, .8), daumen=-1, form='offen'),
              dict(ell=(.52, -.06, .50), hand=(.70, -.26, .56), finger=(0, -1, 0), innen=(.09, 0, 1), daumen=1, form='griff', griff=(.055, .07), an=0)),
        gesicht=dict(augen=('auf', 'auf'), blick=(.03, .02), brauen=((.020, 6, .014), (.042, -8, .02)), mund=('offen', .01, -.235, .135, .105, 3, True))),
    'jarvis-stecker': dict(figur='jarvis', ring=(23, -11), kopf=(5, 5, -3), huefte=(.0, -1, 0),
        dinge=(('stecker', dict(ort=(-.13, -.60, .735), dreh=(0, -5, 28))), ('dose', dict(ort=(.33, -.50, .74), dreh=(0, 5, 32), gross=1.08)),
               ('schnur', dict(pts=((-.44, -.76, .705), (-.57, -.80, .67), (-.70, -.70, .47), (-.70, -.50, .22), (-.77, -.28, .075), (-.93, -.14, .045)))),
               ('schnur', dict(pts=((.42, -.44, .725), (.60, -.42, .69), (.75, -.38, .47), (.745, -.31, .22), (.81, -.22, .075), (.96, -.14, .045))))),
        arme=(dict(ell=(-.62, -.22, .50), hand=(-.45, -.60, .612), finger=(-.02, .0, 1), innen=(.468, -.879, 0), daumen=1, form='griff', griff=(.075, None), an=0),
              dict(ell=(.58, -.14, .66), hand=(.63, -.385, .72), finger=(.42, -1, 0), innen=(-1, -.42, 0), daumen=-1, form='griff', griff=(.09, .075), an=1)),
        gesicht=dict(augen=('auf', 'auf'), blick=(.0, -.035), brauen=((.0, -4, .010), (.0, 4, .010)), mund=('linie', [(-.105, -.225), (-.05, -.248), (.01, -.252), (.065, -.242), (.110, -.210)], .023))),
    'ultron-schild': dict(figur='ultron', kopf=(1, -4, 3), huefte=(.04, 2, 0), fuesse=((-.215, .06, -18), (.225, -.02, 24)),
        dinge=(('schild', dict(ort=(-.16, -.46, .66), dreh=(-3, -4, -6), gross=.96)),),
        arme=(dict(ell=(-.56, -.18, .64), hand=(-.48, -.36, .66), finger=(-.2, -1, 0), innen=(1, 0, 0), daumen=1, form='griff', griff=(.065, .06), an=0),
              dict(ell=(.60, .02, .60), hand=(.41, -.12, .46), finger=(-.9, -.4, -.2), innen=(-.2, 1, 0), daumen=-1, form='locker')),
        gesicht=dict(augen=('halb', 'halb'), brauen=((.004, 3, .004), (.040, -6, .016)), mund=('linie', [(-.16, -.282), (-.05, -.306), (.08, -.284), (.175, -.222)], .024))),
}


ALLE = [*POSEN, 'jarvis-kopf', 'ultron-kopf']


# ------------------------------------------------------------------ Bewegung
# Wie echter Knettrick: wenige Bilder, je 125 ms, kleine Schritte, dazwischen lange Ruhe.
# Jede Figur wird einmal in ihrer Pose gebaut, danach werden nur die fertigen Teile bewegt. So bleiben
# Beulen und Fingerabdrücke am Körper, und das Bild "ruhe" ist das Standbild.
# bilder: Abweichungen von der Pose, alles andere bleibt.
#   kopf (nicken, neigen, drehen) und huefte (Versatz, neigen, vor) wie in POSEN, dazugezählt
#   atem 0 bis 1, lid 0 bis 1 (1 = Augen zu), hoch (Rumpf anheben), dehnen (strecken, negativ: stauchen)
#   arm0/arm1 dict(hand, ell: Versatz, dreh: Drehung der Hand in Grad, gross: Hand größer, wenn sie nach vorn kommt), ding0.. dict(ort, dreh), fuss0/fuss1 (Versatz)
#   Kopf und Rumpf nur jedes zweite Bild ändern, wenn sich die Hand schnell bewegt: ruhiger und viel kleiner.
#   Hände mit an= gehen mit ihrem Ding mit, alles andere hängt am Rumpf. dreh um y: positiv kippt nach rechts.
# ablauf: Bildname und Dauer in Millisekunden. Das erste ist immer "ruhe".
TAKT = 125
RUHIG = {'ein1': dict(atem=.5, kopf=(-.2, 0, 0)), 'ein2': dict(atem=1, kopf=(-.5, 0, 0)), 'zu1': dict(lid=.5), 'zu2': dict(lid=1)}


def ablauf(*bilder, blinzeln=True):
    """Ruhen, bewegen, ruhen, einmal atmen, einmal blinzeln und von vorn. Die lange Ruhe steht nur am Anfang:
    So fällt die Naht der Schleife auf das Öffnen der Augen und nicht mitten in ein stilles Bild."""
    mitte = [b if isinstance(b, tuple) else (b, TAKT) for b in bilder]
    ende = [('ruhe', 350), ('zu1', 70), ('zu2', TAKT)] if blinzeln else []
    return [('ruhe', 850 if blinzeln else 1100), *mitte, ('ruhe', 750 if blinzeln else 1000), ('ein1', 170), ('ein2', 480), ('ein1', 170), *ende]


def ablauf_ultron(*bilder, blinzeln=True):
    """Ultron atmet erst und bewegt sich dann. Stehen beide nebeneinander, kommt so erst Jarvis dran und danach er."""
    mitte = [b if isinstance(b, tuple) else (b, TAKT) for b in bilder]
    ende = [('ruhe', 790), ('zu1', 70), ('zu2', TAKT)] if blinzeln else []
    return [('ruhe', 600 if blinzeln else 800), ('ein1', 180), ('ein2', 520), ('ein1', 180), ('ruhe', 500), *mitte, *ende]


BEWEGUNG = {
    'jarvis-hallo': dict(bilder={
        'w1': dict(arm0=dict(hand=(-.014, 0, .003), dreh=(0, -3, 0))),
        'w2': dict(arm0=dict(hand=(-.038, 0, -.004), ell=(-.006, 0, 0), dreh=(0, -16, 0)), kopf=(-.2, .9, 0), huefte=(.002, -.3, 0)),
        'w3': dict(arm0=dict(hand=(-.016, 0, .007), dreh=(0, -11, 0)), kopf=(-.2, .9, 0), huefte=(.002, -.3, 0)),
        'w4': dict(arm0=dict(hand=(.001, 0, .009), ell=(.003, 0, 0), dreh=(0, 2, 0)), kopf=(-.1, 2, 0), huefte=(.006, -.7, 0)),
        'w5': dict(arm0=dict(hand=(-.018, 0, .006), dreh=(0, -4, 0)), kopf=(-.1, 2, 0), huefte=(.006, -.7, 0)),
        'w6': dict(arm0=dict(hand=(-.034, 0, -.002), ell=(-.006, 0, 0), dreh=(0, -15, 0)), kopf=(-.5, 1.6, 0), huefte=(.005, -.6, 0)),
        'w7': dict(arm0=dict(hand=(-.014, 0, .006), dreh=(0, -9, 0)), kopf=(-.5, 1.6, 0), huefte=(.005, -.6, 0)),
        'w8': dict(arm0=dict(hand=(.001, 0, .006), dreh=(0, 1.5, 0)), kopf=(0, .7, 0), huefte=(.001, -.2, 0)),
        'w9': dict(arm0=dict(hand=(-.003, 0, .002), dreh=(0, -1.5, 0)))},
        ablauf=ablauf('w1', 'w2', 'w3', 'w4', 'w5', 'w6', 'w7', 'w8', 'w9')),
    'ultron-schild': dict(bilder={
        's1': dict(ding0=dict(ort=(-.002, 0, -.014), dreh=(0, -1, 0)), kopf=(1, 0, 0), dehnen=-.006),
        's2': dict(ding0=dict(ort=(.008, -.008, .016), dreh=(0, 2, 2)), kopf=(.4, .4, -.6)),
        's3': dict(ding0=dict(ort=(.018, -.016, .042), dreh=(0, 5, 5)), kopf=(-.8, 1, -1.6), huefte=(.003, -.4, 0), dehnen=.005),
        's4': dict(ding0=dict(ort=(.017, -.016, .036), dreh=(0, 4.2, 4.5)), kopf=(-.6, 1.1, -1.8), huefte=(.003, -.4, 0), dehnen=.003),
        's5': dict(ding0=dict(ort=(.010, -.008, .018), dreh=(0, 2, 2)), kopf=(0, .8, -1.2), huefte=(.002, -.2, 0)),
        's6': dict(ding0=dict(ort=(.001, 0, -.009), dreh=(0, -.8, -.5)), kopf=(.8, .3, -.4), dehnen=-.004)},
        ablauf=ablauf_ultron('s1', 's2', 's3', ('s4', 500), 's5', 's6')),
    'jarvis-zeigen': dict(bilder={
        'z1': dict(arm1=dict(hand=(-.018, 0, -.006), dreh=(0, 2, 0)), kopf=(0, -.3, -.5), huefte=(-.002, 0, 0)),
        'z2': dict(arm1=dict(hand=(.013, -.004, .008), ell=(.005, 0, .003), dreh=(0, -2.5, 0)), kopf=(0, .4, 1), huefte=(.002, .3, 0)),
        'z3': dict(arm1=dict(hand=(.028, -.006, .014), ell=(.010, 0, .005), dreh=(0, -5, 0)), kopf=(-.3, .8, 1.8), huefte=(.003, .4, 0)),
        'z4': dict(arm1=dict(hand=(-.008, 0, 0), ell=(-.001, 0, 0)), kopf=(0, .6, 1.4), huefte=(.002, .2, 0)),
        'z5': dict(arm1=dict(hand=(.025, -.006, .012), ell=(.009, 0, .004), dreh=(0, -4.5, 0)), kopf=(-.3, .8, 1.7), huefte=(.003, .4, 0)),
        'z6': dict(arm1=dict(hand=(.004, 0, .004), dreh=(0, -2, 0)), kopf=(0, .4, .8), huefte=(.001, .1, 0))},
        ablauf=ablauf('z1', 'z2', ('z3', 250), 'z4', ('z5', 250), 'z6')),
    'jarvis-hoch': dict(bilder={
        'h1': dict(arm1=dict(hand=(0, 0, -.012)), kopf=(.4, 0, 0), dehnen=-.005),
        'h2': dict(arm1=dict(hand=(.002, 0, .020), ell=(0, 0, .006)), kopf=(-.5, 0, .4), dehnen=.004),
        'h3': dict(arm1=dict(hand=(.004, 0, .034), ell=(0, 0, .010), dreh=(0, -1.5, 0)), kopf=(-1.2, .3, .6), dehnen=.007),
        'h4': dict(arm1=dict(hand=(.001, 0, .006), ell=(0, 0, .002)), kopf=(-.8, .3, .5), dehnen=.002),
        'h5': dict(arm1=dict(hand=(.004, 0, .031), ell=(0, 0, .009), dreh=(0, -1.5, 0)), kopf=(-1.1, .4, .6), dehnen=.006),
        'h6': dict(arm1=dict(hand=(.001, 0, .010), ell=(0, 0, .003)), kopf=(-.4, .2, .3), dehnen=.002)},
        ablauf=ablauf('h1', 'h2', ('h3', 250), 'h4', ('h5', 250), 'h6')),
    'jarvis-runter': dict(bilder={
        'r1': dict(arm1=dict(hand=(0, 0, .012)), kopf=(-.4, 0, 0), dehnen=.004),
        'r2': dict(arm1=dict(hand=(.002, -.002, -.025), ell=(0, 0, -.008)), kopf=(.6, .3, .3), dehnen=-.003),
        'r3': dict(arm1=dict(hand=(.004, -.004, -.045), ell=(0, 0, -.014), dreh=(0, 1.5, 0)), kopf=(1.4, .6, .6), dehnen=-.006),
        'r4': dict(arm1=dict(hand=(.001, 0, -.006), ell=(0, 0, -.002)), kopf=(1, .5, .5), dehnen=-.002),
        'r5': dict(arm1=dict(hand=(.004, -.004, -.041), ell=(0, 0, -.013), dreh=(0, 1.5, 0)), kopf=(1.3, .6, .6), dehnen=-.005),
        'r6': dict(arm1=dict(hand=(.001, 0, -.013), ell=(0, 0, -.004)), kopf=(.5, .3, .3), dehnen=-.002)},
        ablauf=ablauf('r1', 'r2', ('r3', 250), 'r4', ('r5', 250), 'r6')),
    'jarvis-denken': dict(bilder={
        'd1': dict(kopf=(-.3, 1.2, 0), arm0=dict(hand=(.002, 0, 0))),
        'd2': dict(kopf=(-.8, 2.8, -.8), arm0=dict(hand=(.005, 0, -.002)), huefte=(.002, -.3, 0)),
        'd3': dict(kopf=(-1, 3.8, -1.2), arm0=dict(hand=(.007, 0, -.003)), huefte=(.003, -.4, 0)),
        'd4': dict(kopf=(-.8, 3.5, -1), arm0=dict(hand=(.006, 0, -.002)), huefte=(.003, -.4, 0)),
        'd5': dict(kopf=(-.3, 1.9, -.4), arm0=dict(hand=(.003, 0, -.001)), huefte=(.001, -.2, 0)),
        'd6': dict(kopf=(0, .6, 0))},
        ablauf=ablauf('d1', 'd2', 'd3', ('d4', 750), 'd5', 'd6')),
    'ultron-denken': dict(bilder={
        'd1': dict(kopf=(-.2, 1.1, 0)),
        'd2': dict(kopf=(-.6, 2.6, .8), huefte=(.002, -.3, 0)),
        'd3': dict(kopf=(-.9, 3.6, 1.2), huefte=(.003, -.4, 0)),
        'd4': dict(kopf=(-.7, 3.3, 1), huefte=(.003, -.4, 0)),
        'd5': dict(kopf=(-.3, 1.7, .4), huefte=(.001, -.2, 0)),
        'd6': dict(kopf=(0, .5, 0))},
        ablauf=ablauf_ultron('d1', 'd2', 'd3', ('d4', 750), 'd5', 'd6')),
    'jarvis-froh': dict(bilder={
        'f1': dict(dehnen=-.016, kopf=(.8, 0, 0), arm0=dict(hand=(-.003, 0, -.008)), arm1=dict(hand=(.003, 0, -.008))),
        'f2': dict(hoch=.006, dehnen=.008, kopf=(-.3, .3, 0), arm0=dict(hand=(0, 0, .005)), arm1=dict(hand=(0, 0, .005)), fuss0=(0, 0, .005)),
        'f3': dict(hoch=.026, dehnen=.008, kopf=(-1.2, .8, 0), arm0=dict(hand=(.004, 0, .018), dreh=(0, 3, 0)), arm1=dict(hand=(-.004, 0, .018), dreh=(0, -3, 0)), fuss0=(0, 0, .020)),
        'f4': dict(hoch=.006, dehnen=0, kopf=(0, .6, 0), fuss0=(0, 0, .006)),
        'f5': dict(dehnen=-.016, kopf=(.8, .2, 0), arm0=dict(hand=(-.003, 0, -.008)), arm1=dict(hand=(.003, 0, -.008))),
        'f6': dict(hoch=.008, dehnen=.005, kopf=(-.4, .3, 0), arm0=dict(hand=(.001, 0, .006), dreh=(0, 1.5, 0)), arm1=dict(hand=(-.001, 0, .006), dreh=(0, -1.5, 0)), fuss0=(0, 0, .006)),
        'f7': dict(dehnen=-.006, kopf=(.3, 0, 0))},
        ablauf=ablauf('f1', 'f2', 'f3', 'f4', 'f5', 'f6', 'f7', blinzeln=False)),
    'ultron-froh': dict(bilder={
        'f1': dict(dehnen=-.014, kopf=(.6, 0, 0), arm0=dict(hand=(0, 0, -.006))),
        'f2': dict(hoch=.005, dehnen=.007, kopf=(-.3, .3, 0), arm0=dict(hand=(-.003, -.008, .007), ell=(-.002, 0, 0))),
        'f3': dict(hoch=.020, dehnen=.006, kopf=(-1, .8, 0), arm0=dict(hand=(-.006, -.020, .020), ell=(-.004, 0, 0), dreh=(0, -2, 0))),
        'f4': dict(hoch=.004, kopf=(0, .6, 0), arm0=dict(hand=(-.004, -.014, .008))),
        'f5': dict(dehnen=-.012, kopf=(.6, .2, 0), arm0=dict(hand=(0, -.004, -.006))),
        'f6': dict(hoch=.009, dehnen=.005, kopf=(-.4, .4, 0), arm0=dict(hand=(-.003, -.010, .010), dreh=(0, -1, 0))),
        'f7': dict(dehnen=-.005, kopf=(.2, 0, 0))},
        ablauf=ablauf_ultron('f1', 'f2', 'f3', 'f4', 'f5', 'f6', 'f7', blinzeln=False)),
    'ultron-hallo': dict(bilder={
        'w1': dict(arm1=dict(hand=(.012, 0, .003), dreh=(0, 3, 0))),
        'w2': dict(arm1=dict(hand=(.032, 0, -.003), ell=(.005, 0, 0), dreh=(0, 14, 0)), kopf=(-.2, -.8, 0), huefte=(-.002, .3, 0)),
        'w3': dict(arm1=dict(hand=(.013, 0, .006), dreh=(0, 9, 0)), kopf=(-.2, -.8, 0), huefte=(-.002, .3, 0)),
        'w4': dict(arm1=dict(hand=(-.003, 0, .008), ell=(-.003, 0, 0), dreh=(0, -4, 0)), kopf=(-.1, -1.6, 0), huefte=(-.004, .5, 0)),
        'w5': dict(arm1=dict(hand=(.014, 0, .005), dreh=(0, 3, 0)), kopf=(-.1, -1.6, 0), huefte=(-.004, .5, 0)),
        'w6': dict(arm1=dict(hand=(.029, 0, -.002), ell=(.005, 0, 0), dreh=(0, 13, 0)), kopf=(-.4, -1.2, 0), huefte=(-.003, .4, 0)),
        'w7': dict(arm1=dict(hand=(.011, 0, .005), dreh=(0, 7, 0)), kopf=(-.4, -1.2, 0), huefte=(-.003, .4, 0)),
        'w8': dict(arm1=dict(hand=(-.002, 0, .005), dreh=(0, -3, 0)), kopf=(0, -.5, 0), huefte=(-.001, .1, 0)),
        'w9': dict(arm1=dict(hand=(.002, 0, .002), dreh=(0, 1, 0)))},
        ablauf=ablauf_ultron('w1', 'w2', 'w3', 'w4', 'w5', 'w6', 'w7', 'w8', 'w9')),
    'ultron-stopp': dict(bilder={
        's1': dict(arm0=dict(hand=(.004, .030, -.008), ell=(0, .010, 0), dreh=(2, 0, 0), gross=.982), kopf=(-.5, 0, 0), huefte=(0, 0, -.5)),
        's2': dict(arm0=dict(hand=(-.006, -.070, .014), ell=(-.003, -.025, .004), dreh=(-2, -1, 0), gross=1.045), kopf=(.5, 0, 0), huefte=(0, 0, .6)),
        's3': dict(arm0=dict(hand=(-.013, -.150, .030), ell=(-.006, -.055, .010), dreh=(-4, -2.5, 0), gross=1.10), kopf=(1.1, -.5, 0), huefte=(0, 0, 1.3)),
        's4': dict(arm0=dict(hand=(-.012, -.135, .026), ell=(-.006, -.050, .009), dreh=(-3.5, -2, 0), gross=1.088), kopf=(1, -.5, 0), huefte=(0, 0, 1.2)),
        's5': dict(arm0=dict(hand=(-.005, -.060, .011), ell=(-.003, -.022, .003), dreh=(-2, -1, 0), gross=1.038), kopf=(.4, -.2, 0), huefte=(0, 0, .5)),
        's6': dict(arm0=dict(hand=(.002, .012, -.004), dreh=(1, 0, 0), gross=.992), kopf=(-.2, 0, 0))},
        ablauf=ablauf_ultron('s1', 's2', 's3', ('s4', 550), 's5', 's6')),
    'jarvis-befehl': dict(bilder={
        'b1': dict(ding0=dict(ort=(0, 0, -.010), dreh=(0, -.6, 0)), kopf=(.5, 0, 0), dehnen=-.003),
        'b2': dict(ding0=dict(ort=(0, 0, .012), dreh=(0, 1, 0)), kopf=(0, .3, 0)),
        'b3': dict(ding0=dict(ort=(.002, 0, .028), dreh=(0, 2.2, 0)), kopf=(-.6, .7, 0), dehnen=.004),
        'b4': dict(ding0=dict(ort=(.001, 0, .010), dreh=(0, .8, 0)), kopf=(-.2, .5, 0)),
        'b5': dict(ding0=dict(ort=(0, 0, -.006), dreh=(0, -.4, 0)), kopf=(.3, .3, 0), dehnen=-.002),
        'b6': dict(ding0=dict(ort=(.001, 0, .012), dreh=(0, 1.2, 0)), kopf=(-.2, .4, 0)),
        'b7': dict(ding0=dict(ort=(0, 0, .004), dreh=(0, .4, 0)), kopf=(0, .2, 0))},
        ablauf=ablauf('b1', 'b2', ('b3', 190), 'b4', 'b5', ('b6', 190), 'b7')),
    'jarvis-ohr': dict(bilder={
        'o1': dict(huefte=(-.001, -.4, 0), kopf=(0, -.5, 0), arm1=dict(hand=(-.002, 0, 0))),
        'o2': dict(huefte=(.004, .9, 0), kopf=(0, 1, -.6), arm1=dict(hand=(.004, 0, -.002))),
        'o3': dict(huefte=(.007, 1.7, 0), kopf=(.3, 2.2, -1.2), arm1=dict(hand=(.008, 0, -.004), dreh=(0, 1.5, 0))),
        'o4': dict(huefte=(.008, 2, 0), kopf=(.4, 2.6, -1.4), arm1=dict(hand=(.009, 0, -.005), dreh=(0, 2, 0))),
        'o5': dict(huefte=(.004, 1, 0), kopf=(.2, 1.4, -.7), arm1=dict(hand=(.005, 0, -.002), dreh=(0, 1, 0))),
        'o6': dict(huefte=(.001, .2, 0), kopf=(0, .4, -.2))},
        ablauf=ablauf('o1', 'o2', 'o3', ('o4', 900), 'o5', 'o6')),
    'jarvis-geschenk': dict(bilder={
        'g1': dict(ding0=dict(ort=(0, 0, -.012)), kopf=(.6, 0, 0), dehnen=-.006),
        'g2': dict(ding0=dict(ort=(0, -.004, .014), dreh=(0, .8, 1)), kopf=(0, .3, 0)),
        'g3': dict(ding0=dict(ort=(0, -.008, .034), dreh=(0, 1.6, 2)), kopf=(-.9, .8, .4), dehnen=.006),
        'g4': dict(ding0=dict(ort=(0, -.008, .030), dreh=(0, 1.4, 1.8)), kopf=(-.8, .9, .5), dehnen=.004),
        'g5': dict(ding0=dict(ort=(0, -.004, .013), dreh=(0, .6, .8)), kopf=(-.2, .5, .2)),
        'g6': dict(ding0=dict(ort=(0, 0, -.007)), kopf=(.4, .1, 0), dehnen=-.003)},
        ablauf=ablauf('g1', 'g2', 'g3', ('g4', 550), 'g5', 'g6')),
    'jarvis-schluessel': dict(bilder={
        'k1': dict(ding0=dict(dreh=(0, 1.2, -5)), kopf=(0, -.3, 0)),
        'k2': dict(ding0=dict(ort=(0, 0, .004), dreh=(0, -3, 9)), kopf=(0, .4, .5)),
        'k3': dict(ding0=dict(ort=(.002, 0, .008), dreh=(0, -7, 22)), kopf=(-.4, .9, 1.2), huefte=(.002, .3, 0)),
        'k4': dict(ding0=dict(ort=(.002, 0, .007), dreh=(0, -6.2, 20)), kopf=(-.4, 1, 1.3), huefte=(.002, .3, 0)),
        'k5': dict(ding0=dict(ort=(0, 0, .003), dreh=(0, -2.6, 8)), kopf=(0, .6, .7)),
        'k6': dict(ding0=dict(dreh=(0, .8, -3)), kopf=(0, .2, .2))},
        ablauf=ablauf('k1', 'k2', 'k3', ('k4', 450), 'k5', 'k6')),
    'jarvis-stecker': dict(folgt={2: 0, 3: 1}, bilder={
        'v1': dict(ding0=dict(ort=(-.010, -.005, 0)), ding1=dict(ort=(.008, .005, 0)), kopf=(-.3, 0, 0)),
        'v2': dict(ding0=dict(ort=(.024, .013, .002)), ding1=dict(ort=(-.022, -.014, .002)), kopf=(.4, 0, 0)),
        'v3': dict(ding0=dict(ort=(.056, .030, .005)), ding1=dict(ort=(-.050, -.031, .004)), kopf=(1.2, -.6, 0), huefte=(0, 0, .4)),
        'v4': dict(ding0=dict(ort=(.050, .027, .004)), ding1=dict(ort=(-.044, -.028, .003)), kopf=(1.2, -.8, 0), huefte=(0, 0, .4)),
        'v5': dict(ding0=dict(ort=(.026, .014, .002)), ding1=dict(ort=(-.023, -.014, .002)), kopf=(.6, -.4, 0)),
        'v6': dict(ding0=dict(ort=(-.005, -.003, 0)), ding1=dict(ort=(.004, .003, 0)), kopf=(0, -.1, 0))},
        ablauf=ablauf('v1', 'v2', 'v3', ('v4', 500), 'v5', 'v6')),
}


def dazu(a, b):
    return tuple(x + y for x, y in zip(a, b))


def grad(d):
    return Euler([math.radians(v) for v in d]).to_matrix().to_4x4()


def rahmen(pts, start=None):
    """Mitlaufende Achsenkreuze entlang einer Kurve, ohne Verdrehung."""
    P = [Vector(p) for p in pts]; n = len(P)
    T = [(P[min(i + 1, n - 1)] - P[max(i - 1, 0)]).normalized() for i in range(n)]
    if start is None:
        q = (T[0].orthogonal().normalized(), T[0])
    else:
        q = (start[1].rotation_difference(T[0]) @ start[0], T[0])
    u, R = q[0], []
    for i in range(n):
        if i:
            u = T[i - 1].rotation_difference(T[i]) @ u
        u = (u - T[i] * u.dot(T[i])).normalized()
        R.append(np.array(Matrix((u, T[i], T[i].cross(u))).transposed()))
    return np.array([tuple(p) for p in P]), np.array(R), q


def biegen(v, alt, neu, weich=.05):
    """Punkte v von der Kurve alt auf die Kurve neu mitnehmen. Gleiche Kurven ändern nichts."""
    A, RA, q = rahmen(alt); B, RB, _ = rahmen(neu, q)
    D = np.einsum('mij,mkj->mik', RB, RA)
    ab = v[:, None] - A[None]; d = (ab ** 2).sum(2)
    w = np.exp((d.min(1, keepdims=True) - d) / (2 * weich * weich)); w /= w.sum(1, keepdims=True)
    return (w[..., None] * (np.einsum('mij,nmj->nmi', D, ab) + B)).sum(1)


def ruhestoff(mat):
    """Dieselbe Knete, aber das Muster hängt an den Ruhepunkten statt am Ort im Raum."""
    m = mat.copy(); nt = m.node_tree
    ruhe = nt.nodes.new('ShaderNodeAttribute'); ruhe.attribute_name = 'ruhe'
    for l in [l for l in nt.links if l.from_node.type == 'TEX_COORD']:
        nt.links.new(ruhe.outputs['Vector'], l.to_socket)
    return m


class Puppe:
    """Eine fertig gebaute Figur, deren Teile sich bewegen lassen."""

    def __init__(self, name):
        self.P = P = POSEN[name]; self.art = P['figur']; self.folgt = BEWEGUNG[name].get('folgt', {})
        self.bauen = jarvis if self.art == 'jarvis' else ultron
        self.lider = {}             # je Lidwert die Teile des Gesichts
        leeren(); self.bauen(P)
        self.B, self.K, _ = self.rumpf({})
        self.teile = {}
        weich = []
        for o in list(bpy.data.objects):
            if o.type != 'MESH':
                continue
            gruppe = o['teil'] or ('kopf' if nahe(o.matrix_world, self.K) else 'rumpf')
            self.teile.setdefault(gruppe, []).append(o)
            if gruppe.split()[0] in ('arm', 'bein') or gruppe in {f'ding {k}' for k in self.folgt}:
                weich.append(o)
        self.lider[0] = [o for o in self.teile['kopf'] if o.name.split('.')[0] not in ('ring', 'ringinnen')]
        dg = bpy.context.evaluated_depsgraph_get(); self.ruhe = {}
        for o in weich:             # geglättete Ruhepunkte merken, daran hängt das Muster
            n = len(o.data.vertices); fest = np.empty(n * 3, np.float32); roh = fest.copy()
            o.evaluated_get(dg).data.vertices.foreach_get('co', fest); o.data.vertices.foreach_get('co', roh)
            o.data.attributes.new('ruhe', 'FLOAT_VECTOR', 'POINT').data.foreach_set('vector', fest)
            self.ruhe[o] = roh.reshape(-1, 3).astype(np.float64)
        neu = {}
        for o in weich:
            m = o.data.materials[0]
            if m not in neu:
                neu[m] = ruhestoff(m)
            o.data.materials[0] = neu[m]

    def rumpf(self, z):
        """Matrizen für Rumpf und Kopf in diesem Bild und die Mitnahme gegenüber der Ruhe."""
        Q = dict(self.P); Q['kopf'] = dazu(Q['kopf'], z.get('kopf', (0, 0, 0))); Q['huefte'] = dazu(Q.get('huefte', (0, 0, 0)), z.get('huefte', (0, 0, 0)))
        B, K = haltung(Q, *HALS[self.art]); a, e = z.get('atem', 0), z.get('dehnen', 0)
        S = Matrix.Translation((0, 0, .16 + z.get('hoch', 0))) @ Matrix.Diagonal((1 + .016 * a - .5 * e, 1 + .022 * a - .5 * e, 1 + .016 * a + e, 1)) @ Matrix.Translation((0, 0, -.16))
        h = Vector((0, 0, HALS[self.art][0])); B2 = S @ B
        return B2, Matrix.Translation(B2 @ h - B @ h) @ K, B

    def lid(self, wert):
        """Das Gesicht mit anderen Lidern bauen (einmal) und einblenden."""
        if wert not in self.lider:
            vorher = set(bpy.data.objects); P = dict(self.P)
            P['gesicht'] = dict(P['gesicht'], lid=wert, brauen=tuple((b[0] - .008 * wert, *b[1:]) for b in P['gesicht']['brauen']))
            self.bauen(P, nur_gesicht=True)
            self.lider[wert] = [o for o in bpy.data.objects if o not in vorher]
            self.teile['kopf'] += self.lider[wert]
        for w, teile in self.lider.items():
            for o in teile:
                o.hide_render = w != wert

    def stellen(self, z):
        P = self.P; self.lid(z.get('lid', 0))
        B, K, _ = self.rumpf(z); mit = B @ self.B.inverted(); dreh = mit.to_quaternion()

        def setzen(gruppe, M):
            for o in self.teile.get(gruppe, ()):
                o.matrix_world = M
        for gruppe, M in (('kopf', K), ('rumpf', B)):
            setzen(gruppe, M)

        def biege(gruppe, alt, neu):
            for o in self.teile.get(gruppe, ()):
                o.data.vertices.foreach_set('co', biegen(self.ruhe[o], alt, neu).astype(np.float32).ravel()); o.data.update()
        # Dinge
        D = []
        for k, (name, werte) in enumerate(P.get('dinge', ())):
            dz = z.get(f'ding{k}', {})
            if k in self.folgt:         # Schnur: vorn geht sie mit, hinten bleibt sie liegen
                M = D[self.folgt[k]]; alt = werte['pts']; zug = (1, 1, .6, .25, 0, 0)
                neu = [tuple(Vector(p).lerp(M @ Vector(p), g)) for p, g in zip(alt, zug)]
                D.append(M); biege(f'ding {k}', glatt(alt, 60), glatt(neu, 60))
                continue
            ort = Vector(werte.get('ort', (0, 0, 0)))
            D.append(Matrix.Translation(mit @ ort + Vector(dz.get('ort', (0, 0, 0)))) @ grad(dz.get('dreh', (0, 0, 0))) @ dreh.to_matrix().to_4x4() @ Matrix.Translation(-ort))
            setzen(f'ding {k}', D[-1])
        # Beine und Füße
        for i, s in enumerate((-1, 1)):
            x, y, _, hoch, _ = (*P.get('fuesse', ((-.2, 0, -16), (.2, 0, 16)))[i], 0, 0)[:5]
            fz = Vector(z.get(f'fuss{i}', (0, 0, 0)))
            oben = Vector((P.get('huefte', (0, 0, 0))[0] + s * .15, 0, .34)); unten = Vector((x, y + .03, .13 + hoch))
            setzen(f'fuss {i}', Matrix.Translation(fz))
            biege(f'bein {i}', [tuple(oben.lerp(unten, j / 7)) for j in range(8)], [tuple((mit @ oben).lerp(unten + fz, j / 7)) for j in range(8)])
        # Arme und Hände
        for i, s in enumerate((-1, 1)):
            a = P['arme'][i]; az = z.get(f'arm{i}', {}); n = a.get('fein', 14)
            schulter, ell, hand_ = Vector((s * SCHULTER[self.art][0], *SCHULTER[self.art][1:])), Vector(a['ell']), Vector(a['hand'])
            M = D[a['an']] if 'an' in a else mit
            w = M @ hand_ + Vector(az.get('hand', (0, 0, 0)))
            e = mit @ ell + (M @ hand_ - mit @ hand_) * .5 + Vector(az.get('ell', (0, 0, 0)))
            alt, neu = bogen(self.B @ schulter, ell, hand_, n), bogen(B @ schulter, e, w, n)
            biege(f'arm {i}', alt, neu)
            ra, rn = ((Vector(p[-1]) - Vector(p[-2])).normalized() for p in (alt, neu))
            R = grad(az.get('dreh', (0, 0, 0))).to_quaternion() @ (M.to_quaternion() if 'finger' in a else ra.rotation_difference(rn))
            F = Vector(a.get('finger', tuple(ra))).normalized()
            o = hand_ - F * .012; G = Matrix.Diagonal((az.get('gross', 1),) * 3 + (1,))
            setzen(f'hand {i}', Matrix.Translation(w - (R @ F) * .012) @ R.to_matrix().to_4x4() @ G @ Matrix.Translation(-o))
            c = hand_ - ra * .035
            setzen(f'manschette {i}', Matrix.Translation(w - rn * .035) @ ra.rotation_difference(rn).to_matrix().to_4x4() @ G @ Matrix.Translation(-c))


def nahe(a, b):
    return max(abs(a[i][j] - b[i][j]) for i in range(4) for j in range(4)) < 1e-5


def bewegt_rendern(ziel, namen, groesse, proben):
    """Je Figur ein Ordner mit einem PNG je Bild. Vorhandene Bilder werden nicht noch einmal gerechnet:
    Wer eine Bewegung ändert, löscht vorher ihre Bilder."""
    sc, co = szene(groesse, proben); sc.render.use_persistent_data = True
    kamera(co, 1.06, HOEHE_BILD)
    for name in namen:
        ordner = os.path.join(ziel, name); os.makedirs(ordner, exist_ok=True)
        bilder = {'ruhe': {}, **RUHIG, **BEWEGUNG[name]['bilder']}
        offen = [b for b in dict.fromkeys(b for b, _ in BEWEGUNG[name]['ablauf']) if not os.path.exists(os.path.join(ordner, b + '.png'))]
        if not offen:
            continue
        t = time.time(); puppe = Puppe(name); print('GEBAUT', name, round(time.time() - t, 1), flush=True)
        for b in offen:
            t = time.time(); puppe.stellen(bilder[b])
            fertig = os.path.join(ordner, b + '.png'); halb = os.path.join(ordner, b + '-halb.png')
            sc.render.filepath = halb; bpy.ops.render.render(write_still=True); os.replace(halb, fertig)
            print('BILD', name, b, round(time.time() - t, 1), flush=True)


def szene(groesse, proben):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene; sc.render.engine = 'CYCLES'
    p = bpy.context.preferences.addons['cycles'].preferences
    for art in ('OPTIX', 'CUDA', 'HIP', 'ONEAPI', 'METAL'):
        try:
            p.compute_device_type = art; p.get_devices()
        except TypeError:
            continue
        g = [d for d in p.devices if d.type == art]
        if g:
            for d in p.devices:
                d.use = d.type == art
            sc.cycles.device = 'GPU'; break
    sc.cycles.samples = proben; sc.cycles.use_denoising = True
    sc.render.film_transparent = True; sc.render.resolution_x = sc.render.resolution_y = groesse
    sc.render.image_settings.file_format = 'PNG'; sc.render.image_settings.color_mode = 'RGBA'
    w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True
    bg = [n for n in w.node_tree.nodes if n.type == 'BACKGROUND'][0]
    bg.inputs[0].default_value = (1, .97, .93, 1); bg.inputs[1].default_value = .34

    def area(loc, size, watt, col, ziel=(0, 0, 1.05)):
        l = bpy.data.lights.new('l', 'AREA'); l.shape = 'RECTANGLE'; l.size, l.size_y = size; l.energy = watt; l.color = col
        o = bpy.data.objects.new('l', l); sc.collection.objects.link(o); o.location = loc
        o.rotation_euler = (Vector(ziel) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    area((-2.7, -4.2, 4.3), (2.6, 2.6), 430, (1., .94, .86)); area((3.6, -4.5, 1.4), (4., 4.), 95, (.93, .95, 1.))
    area((2.5, 3.4, 3.4), (3., 1.3), 230, (.85, .92, 1.)); area((-2.7, 3.2, 2.8), (2.5, .9), 200, (1., .86, .70))
    cam = bpy.data.cameras.new('c'); co = bpy.data.objects.new('c', cam); sc.collection.objects.link(co); sc.camera = co
    sc.view_settings.view_transform = 'Khronos PBR Neutral'
    return sc, co


def kamera(co, ziel, hoehe, x=0.):
    co.location = (x, -9., ziel + .85)
    co.rotation_euler = (Vector((x, 0, ziel)) - co.location).to_track_quat('-Z', 'Y').to_euler()
    co.data.lens = 36 * math.hypot(9., .85) / hoehe


def leeren():
    for o in list(bpy.data.objects):
        if o.type == 'MESH':
            me = o.data; bpy.data.objects.remove(o); bpy.data.meshes.remove(me)


def rendern(ziel, namen, groesse, proben):
    sc, co = szene(groesse, proben)
    for name in namen:
        t = time.time(); leeren()
        kopf = name.endswith('-kopf')
        P = dict(POSEN[name.replace('-kopf', '-hallo')])
        if kopf:
            P.update(huefte=(0, 0, 0), kopf=(-1, 5, 4))
        (jarvis if P['figur'] == 'jarvis' else ultron)(P, kopf)
        kamera(co, *(((1.473, 1.53, .063) if P['figur'] == 'ultron' else (1.467, 1.80, .052)) if kopf else (1.06, HOEHE_BILD)))
        t2 = time.time()
        sc.render.filepath = os.path.join(ziel, name + '.png'); bpy.ops.render.render(write_still=True)
        print('FERTIG', name, 'bauen', round(t2 - t, 1), 'rechnen', round(time.time() - t2, 1), flush=True)


def umwandeln(quelle, ziel, kante, grenze):
    """PNG verkleinern und als WebP unter der Größengrenze speichern."""
    from PIL import Image
    with Image.open(quelle) as bild:
        klein_ = bild.convert('RGBA').resize((kante, kante), Image.Resampling.LANCZOS)
    for guete in range(94, 40, -4):
        klein_.save(ziel, 'WEBP', quality=guete, alpha_quality=95, method=6)
        if ziel.stat().st_size < grenze:
            break
    return guete, ziel.stat().st_size


def zusammensetzen(ordner, ziel, folge, kante, grenze):
    """Die Einzelbilder als bewegtes WebP speichern, das von selbst immer weiterläuft."""
    from PIL import Image, ImageChops
    # Beim Verkleinern entstehen am Rand Werte wie 2 oder 253. Sie sind unsichtbar, kosten aber ein Drittel der Größe.
    deckung = [round(round(min(1, max(0, (v - 6) / 243)) * 63) / 63 * 255) for v in range(256)]

    def ruhiger(neu, alt, grenze):
        """Kästchen von 8 x 8 Punkten, in denen sich nichts sichtbar ändert, genau vom anderen Bild übernehmen."""
        a, *rest = ImageChops.difference(neu, alt).split()
        for k in rest:
            a = ImageChops.lighter(a, k)
        anders = a.point(lambda v: 255 if v > grenze else 0).reduce(8).point(lambda v: 255 if v else 0)
        return Image.composite(neu, alt, anders.resize(neu.size, Image.Resampling.NEAREST))

    def rand_fest(neu, alt):
        """Ändert sich nur etwas mitten in der Figur (Blinzeln), legt libwebp das neue Stück über das alte Bild. Halb
        durchsichtige Randpunkte im selben Rechteck werden dabei doppelt so deckend, der Umriss zuckt. Ein einziger
        Randpunkt mit kaum anderer Deckung verhindert das: Dann wird das Rechteck ersetzt."""
        kasten = ImageChops.difference(neu, alt).getbbox(alpha_only=False)
        if not kasten or ImageChops.difference(neu.getchannel('A'), alt.getchannel('A')).getbbox():
            return neu
        rand = neu.getchannel('A').crop(kasten).point(lambda v: 255 if 0 < v < 255 else 0).tobytes().find(b'\xff')
        if rand >= 0:
            ort = kasten[0] + rand % (kasten[2] - kasten[0]), kasten[1] + rand // (kasten[2] - kasten[0])
            neu = neu.copy(); r, g, b, a = neu.getpixel(ort); neu.putpixel(ort, (r, g, b, a - 4 if a > 128 else a + 4))
        return neu
    klein_, bilder = {}, []
    for b, _ in folge:
        if b not in klein_:
            with Image.open(ordner / (b + '.png')) as bild:
                k = bild.convert('RGBA').resize((kante, kante), Image.Resampling.LANCZOS)
            k.putalpha(k.getchannel('A').point(deckung))
            klein_[b] = ruhiger(k, klein_['ruhe'], 3) if klein_ else k
        bilder.append(rand_fest(ruhiger(klein_[b], bilder[-1], 4), bilder[-1]) if bilder and b != 'ruhe' else klein_[b])
    for guete in range(94, 50, -4):         # erst im Speicher, damit nie ein halbes Bild im Ordner liegt
        fertig = io.BytesIO()
        bilder[0].save(fertig, 'WEBP', save_all=True, append_images=bilder[1:], duration=[d for _, d in folge], loop=0,
                       quality=guete, alpha_quality=100, method=4, minimize_size=True)
        if fertig.tell() < grenze:
            break
    ziel.write_bytes(fertig.getvalue())
    return guete, ziel.stat().st_size


def start():
    a = argparse.ArgumentParser(description='Zeichnet die Knetfiguren für die Webseite.')
    a.add_argument('ziel', help='Ordner für die fertigen Bilder')
    a.add_argument('--blender', default=shutil.which('blender'), help='Pfad zum Blender-Programm')
    a.add_argument('--nur', default='', help='nur diese Bilder, mit Komma getrennt')
    a.add_argument('--groesse', type=int, help='Kantenlänge beim Rechnen (1280, bewegt 800)')
    a.add_argument('--proben', type=int, help='Strahlen je Bildpunkt (160, bewegt 96)')
    a.add_argument('--bewegt', action='store_true', help='bewegte Bilder statt Standbilder')
    a.add_argument('--einzelbilder', default='', help='Ordner für die Einzelbilder der Bewegung, damit ein abgebrochener Lauf weitergeht')
    a = a.parse_args(sys.argv[sys.argv.index('--') + 1:] if bpy else None)
    a.groesse = a.groesse or (800 if a.bewegt else 1280); a.proben = a.proben or (96 if a.bewegt else 160)
    alle = list(BEWEGUNG) if a.bewegt else ALLE
    namen = a.nur.split(',') if a.nur else alle
    falsch = [n for n in namen if n not in alle]
    if falsch:
        raise SystemExit('Unbekannt: ' + ', '.join(falsch) + '. Möglich: ' + ', '.join(alle))
    if bpy:
        (bewegt_rendern if a.bewegt else rendern)(a.ziel, namen, a.groesse, a.proben)
        return
    if not a.blender:
        raise SystemExit('Blender nicht gefunden. Bitte --blender PFAD angeben.')
    ziel = Path(a.ziel)
    ziel.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as zwischen:
        if a.einzelbilder:
            zwischen = os.path.abspath(a.einzelbilder)
        subprocess.run([a.blender, '-b', '--factory-startup', '--python-exit-code', '1', '--python', os.path.abspath(__file__), '--',
                        zwischen, '--nur', ','.join(namen), '--groesse', str(a.groesse), '--proben', str(a.proben), *(['--bewegt'] if a.bewegt else [])], check=True)
        if a.bewegt:
            for name in namen:
                guete, menge = zusammensetzen(Path(zwischen, name), ziel / (name + '.webp'), BEWEGUNG[name]['ablauf'], 400, 260_000)
                print(f'{name}.webp: {menge / 1000:.1f} kB, Güte {guete}, {len(BEWEGUNG[name]["ablauf"])} Bilder')
            return
        for name in namen:
            kopf = name.endswith('-kopf')
            guete, menge = umwandeln(Path(zwischen, name + '.png'), ziel / (name + '.webp'), 256 if kopf else 640, 25_000 if kopf else 70_000)
            print(f'{name}.webp: {menge / 1000:.1f} kB, Güte {guete}')


if __name__ == '__main__':
    start()
