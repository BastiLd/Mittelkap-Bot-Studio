"""Zeichnet die Knetfiguren Jarvis und Ultron für die Webseite.

Alles entsteht aus Formeln in dieser Datei, es gibt keine Vorlagen und keine Texturen.
Gebraucht werden Blender ab 5.0 und ein normales Python mit Pillow (siehe requirements.txt).

    python figuren_rendern.py ZIELORDNER --blender PFAD/ZU/blender
    python figuren_rendern.py ZIELORDNER --blender ... --nur jarvis-hallo,ultron-froh
    python figuren_rendern.py ZIELORDNER --blender ... --groesse 480 --proben 32    (schneller Entwurf)

Im Zielordner liegen danach acht Figuren (640 x 640) und zwei Köpfe (256 x 256) als WebP
mit durchsichtigem Hintergrund. Die Posen stehen weiter unten in POSEN.
Längen sind in Blender-Einheiten, eine Figur ist gut zwei Einheiten hoch.
"Links" und "rechts" meinen immer die Seite im Bild.
"""
import argparse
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
    return o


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
def hand(ort, finger, innen, daumen, form, mat, gross=1.):
    """finger: Richtung der Finger, innen: Richtung der Handfläche, daumen: +1 oder -1."""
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
        return d * gross
    return netz('hand', f, mat, .0095)


def arm(s, e, w, r, mat):
    """Arm als gebogene Rolle: s Schulter, e Ellbogen, w Handgelenk. Gibt die Richtung am Ende zurück."""
    pts = bogen(s, e, w)
    rad = [r[0] + (r[1] - r[0]) * i / (len(pts) - 1) for i in range(len(pts))]
    netz('arm', lambda p: rolle(wackel(p, 4., .006, 6.), pts, rad), mat, .0105)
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
def jarvis(P, nur_kopf=False):
    am = knete(BERNSTEIN, beule=.036); or_ = knete(ORANGE, beule=.03, beulgroesse=1.6)
    ork = klein(ORANGE, beule=.012); cr = klein(CREME, sss=.3, weit=.015); ti = klein(TINTE, beule=0, rough=.36, sss=.1, weit=.01, korn=.2)
    wa = klein(WANGE, beule=.012); br = klein(BRAUN, beule=.012)
    zus = {'tinte': ti, 'mund': klein(MUND, beule=0, rough=.5), 'zunge': klein(ZUNGE, beule=.01)}
    B, K = haltung(P, .93, .53, 1.045)

    # Kopf
    def roh(p):
        q = wackel(p, .3, .012, 3.1)
        d = ell(q, (0, .01, .02), (.625, .58, .565))
        return smin(d, ell(q, (0, -.03, -.14), (.605, .55, .43)), .12)
    G = P['gesicht']; f, teile = mund(roh, G['mund'], zus)
    aus = []
    for i, s in enumerate((-1, 1)):
        x = s * .205 + G.get('blick', (0, 0))[0]; z = -.015 + G.get('blick', (0, 0))[1]
        if G['augen'][i] == 'zu':
            weg = linie(roh, [(x + t * .098, z - .045 + .085 * (1 - t * t)) for t in (j / 7 for j in range(-7, 8))], .0)
            rad = [.026 * (.6 + .4 * min(1, min(j, 14 - j) / 4)) for j in range(15)]
            g = lambda p, plus=0., weg=weg, rad=rad: rolle(p, weg, [v + plus for v in rad])
            aus.append(('auge', g, ti, .007))
        else:
            hh = {'auf': .118, 'gross': .128, 'halb': .1}[G['augen'][i]]
            g, *_ = pad(roh, x, z, (.083, .040, hh), s * -3)
            aus.append(('auge', g, ti, .008))
            gl, *_ = pad(lambda p, g=g: g(p), x + .030, z + hh * .42, (.027, .013, .031), -15)
            aus.append(('glanz', gl, cr, .005))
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
    arme(P, B, am, or_, 1.12, (.098, .080), (.245, .0, .735))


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
        netz('bein', lambda p: rolle(wackel(p, s, .006, 6.), ((hx + s * .15, 0, .34), (x, y + .03, .13 + hoch)), (r * 1.1, r * (.6 if hoch else 1))), bein, .0105)
        fuss(x, y, d, schuh, hoch, math.radians(kipp))


def arme(P, B, stoff, handstoff, gross, r, schulter, manschette=None):
    for i, s in enumerate((-1, 1)):
        a = P['arme'][i]
        S = B @ Vector((s * schulter[0], schulter[1], schulter[2]))
        ri = arm(S, a['ell'], a['hand'], r, stoff)
        F = Vector(a.get('finger', tuple(ri)))
        o = Vector(a['hand']) - F.normalized() * .012
        hand(o, F, a['innen'], a.get('daumen', 1), a['form'], handstoff, a.get('gross', gross))
        if manschette and not a.get('ohne'):
            c = Vector(a['hand']) - ri * .035; R = achsen_frei(ri)
            netz('manschette', lambda p: smax(reif(p, c, R, .052, .052), np.abs(lokal(p, c, R)[1]) - .034, .03), manschette, .009)


def achsen_frei(n):
    """Achsenkreuz für eine Rolle, die in Richtung n läuft."""
    n = Vector(n).normalized(); h = Vector((0, 0, 1)) if abs(n.z) < .9 else Vector((1, 0, 0))
    u = h.cross(n).normalized(); w = u.cross(n)
    return Matrix((u, n, w)).transposed()


def ultron(P, nur_kopf=False):
    gr = metallgrau(GRAU, beule=.036); hg = metallgrau(HELLGRAU, beule=.03, beulgroesse=1.6); du = metallgrau(DUNKEL, rough=.5, sss=.2, beule=.045)
    duk = klein(DUNKEL, rough=.5, sss=.2, weit=.02, spec=.5); ohr = klein(HELLGRAU, rough=.48, sss=.25, weit=.02, spec=.5, beule=.014)
    brk = klein(BRAUE, rough=.5, sss=.1, weit=.01, spec=.5, beule=.012); na = klein(NAHT, sss=.2, weit=.01, beule=.008)
    cr = klein(CREME, sss=.3, weit=.015); ti = klein(SCHWARZ, beule=0, rough=.42, sss=.05, weit=.01, korn=.2)
    rot = leucht(ROT_MITTE, ROT_RAND, .72, .25)
    zus = {'tinte': ti, 'mund': klein(MUND_ULTRON, beule=0, rough=.5), 'zunge': klein(ZUNGE_ULTRON, beule=.01)}
    B, K = haltung(P, .955, .535)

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
        art = G['augen'][i]
        ax, az = x + bx, z + bz_
        kug = (.098, .062, .098) if art == 'froh' else (.092, .062, .092)
        g, *_ = pad(roh, ax, az, kug, 0, -.012)
        augeform = g
        if art == 'froh':       # von unten zugekniffen
            augeform = lambda p, g=g, ax=ax, az=az: smax(g(p), -(np.sqrt((p[0] - ax) ** 2 + (p[2] - az + .140) ** 2) - .118), .012)
        elif art == 'halb':     # entspannt: Lid von oben
            augeform = lambda p, g=g, az=az: smax(g(p), p[2] - az - .046, .012)
        aus.append(('hoehle', sock, duk, .0085)); aus.append(('auge', augeform, rot, .0065))
        hz = {'froh': .055, 'halb': .022}.get(art, .036)
        gl, *_ = pad(augeform, ax + .030, az + hz, (.019, .010, .019) if art != 'froh' else (.015, .009, .013))
        aus.append(('glanz', gl, cr, .0045))
        if art == 'halb':
            lid = lambda p, g=g, az=az: smax(g(p, .012), -(p[2] - az - .052), .012)
            aus.append(('lid', lid, gr, .007))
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
    if nur_kopf:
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
    arme(P, B, gr, hg, 1.14, (.092, .078), (.315, .0, .735), duk)


# ------------------------------------------------------------------ Posen (links = Bildseite links)
# kopf: (nicken, zur Seite neigen, drehen) in Grad. huefte: (Versatz, neigen, vor) des Rumpfs.
# fuesse: (x, y, Drehung[, Höhe, Kippwinkel]). arme: links, rechts mit Ellbogen, Handgelenk,
# Fingerrichtung, Richtung der Handfläche, Daumenseite (1 oder -1) und Handform.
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
        gesicht=dict(augen=('auf', 'auf'), blick=(-.045, .055), brauen=((.024, 6, .02), (-.012, 10, .0)), mund=('linie', [(-.102, -.250), (-.050, -.236), (.005, -.240), (.058, -.243), (.105, -.212)], .023))),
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
}


ALLE = [*POSEN, 'jarvis-kopf', 'ultron-kopf']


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


def start():
    a = argparse.ArgumentParser(description='Zeichnet die Knetfiguren für die Webseite.')
    a.add_argument('ziel', help='Ordner für die fertigen Bilder')
    a.add_argument('--blender', default=shutil.which('blender'), help='Pfad zum Blender-Programm')
    a.add_argument('--nur', default='', help='nur diese Bilder, mit Komma getrennt')
    a.add_argument('--groesse', type=int, default=1280, help='Kantenlänge beim Rechnen')
    a.add_argument('--proben', type=int, default=160, help='Strahlen je Bildpunkt')
    a = a.parse_args(sys.argv[sys.argv.index('--') + 1:] if bpy else None)
    namen = a.nur.split(',') if a.nur else ALLE
    falsch = [n for n in namen if n not in ALLE]
    if falsch:
        raise SystemExit('Unbekannt: ' + ', '.join(falsch) + '. Möglich: ' + ', '.join(ALLE))
    if bpy:
        rendern(a.ziel, namen, a.groesse, a.proben)
        return
    if not a.blender:
        raise SystemExit('Blender nicht gefunden. Bitte --blender PFAD angeben.')
    ziel = Path(a.ziel)
    ziel.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as zwischen:
        subprocess.run([a.blender, '-b', '--factory-startup', '--python-exit-code', '1', '--python', os.path.abspath(__file__), '--',
                        zwischen, '--nur', ','.join(namen), '--groesse', str(a.groesse), '--proben', str(a.proben)], check=True)
        for name in namen:
            kopf = name.endswith('-kopf')
            guete, menge = umwandeln(Path(zwischen, name + '.png'), ziel / (name + '.webp'), 256 if kopf else 640, 25_000 if kopf else 70_000)
            print(f'{name}.webp: {menge / 1000:.1f} kB, Güte {guete}')


if __name__ == '__main__':
    start()
