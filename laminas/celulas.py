# Gerador de Lâminas Hematológicas Sintéticas
# Desenvolvido por Evandro Santos para fins acadêmicos (curso de Hematologia).
"""Desenho procedural das células. Todas as medidas em micrômetros (µm).

Cada função devolve um `Recorte` (RGBA local) que `lamina.py` compõe no campo.
"""

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

SS = 3  # superamostragem das bordas (antisserrilhado)

# Cores aproximadas de esfregaço corado por May-Grünwald-Giemsa
FUNDO = np.array([239, 234, 232], np.float32)
HEMACIA, HEMACIA_BORDA, PALIDO = (200, 135, 138), (177, 105, 119), (229, 210, 209)


def suave(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def mistura(c1, c2, w):
    c1, c2 = np.asarray(c1, np.float32), np.asarray(c2, np.float32)
    return c1 + (c2 - c1) * np.asarray(w, np.float32)[..., None]


def ruido(h, w, passo, rng):
    """Ruído suave em [-1, 1] com grãos de ~`passo` pixels."""
    gh, gw = int(h / passo) + 3, int(w / passo) + 3
    g = Image.fromarray(rng.uniform(-1, 1, (gh, gw)).astype(np.float32), mode="F")
    return np.asarray(g.resize((w, h), Image.BICUBIC, box=(1, 1, gw - 1, gh - 1)), np.float32)


def contorno(cx, cy, a, b, ang, rng, irregular=0.02, raio=None, n=160):
    """Polígono (µm) de uma elipse com bordas irregulares; `raio(t)` modula a forma."""
    t = np.linspace(0, 2 * np.pi, n, endpoint=False)
    r = np.ones(n)
    for k in range(2, 7):
        r += rng.normal(0, irregular / np.sqrt(k)) * np.cos(k * t + rng.uniform(0, 6.3))
    if raio is not None:
        r *= raio(t)
    x, y = a * r * np.cos(t), b * r * np.sin(t)
    c, s = np.cos(ang), np.sin(ang)
    return np.stack([cx + x * c - y * s, cy + x * s + y * c], 1)


def fita(cx, cy, raio, inicio, abertura, largura, ponta=0.5, n=50):
    """Polígono de uma faixa curva (drepanócito, núcleo em bastão, núcleo reniforme)."""
    a = inicio + np.linspace(0, abertura, n)
    w = largura / 2 * np.clip(np.sin(np.linspace(0.03, np.pi - 0.03, n)), 0, 1) ** ponta
    o = np.stack([np.cos(a), np.sin(a)], 1)
    meio = np.array([np.cos(inicio + abertura / 2), np.sin(inicio + abertura / 2)])
    centro = np.array([cx, cy]) - meio * raio  # a faixa fica centrada em (cx, cy)
    return np.concatenate([centro + o * (raio + w)[:, None], (centro + o * (raio - w)[:, None])[::-1]])


class Recorte:
    """Pedaço RGBA (alfa pré-multiplicado) ao redor de uma célula."""

    def __init__(self, cx, cy, meia, esc):
        self.cx, self.cy, self.esc = cx, cy, esc
        self.x0, self.y0 = int((cx - meia) * esc) - 2, int((cy - meia) * esc) - 2
        self.n = int(2 * meia * esc) + 5
        eixo = np.arange(self.n, dtype=np.float32) + 0.5
        self.X = (eixo + self.x0)[None, :] / esc - cx  # µm relativos ao centro
        self.Y = (eixo + self.y0)[:, None] / esc - cy
        self.rgb = np.zeros((self.n, self.n, 3), np.float32)
        self.a = np.zeros((self.n, self.n), np.float32)

    def _px(self, pts):
        return [tuple(p) for p in (np.asarray(pts) * self.esc - (self.x0, self.y0)) * SS]

    def mascara(self, poligonos=(), linhas=(), pontos=()):
        """poligonos: listas de (x,y); linhas: (p1, p2, espessura); pontos: (x, y, raio)."""
        im = Image.new("L", (self.n * SS, self.n * SS), 0)
        d = ImageDraw.Draw(im)
        for p in poligonos:
            d.polygon(self._px(p), fill=255)
        for p1, p2, esp in linhas:
            d.line(self._px([p1, p2]), fill=255, width=max(1, round(esp * self.esc * SS)))
        for x, y, r in pontos:
            (ax, ay), (bx, by) = self._px([(x - r, y - r), (x + r, y + r)])
            d.ellipse((ax, ay, bx, by), fill=255)
        return np.asarray(im.resize((self.n, self.n), Image.BOX), np.float32) / 255

    def pinta(self, mascara, cor, alfa=1.0):
        a = (mascara * alfa).astype(np.float32)
        self.rgb = self.rgb * (1 - a[..., None]) + np.asarray(cor, np.float32) * a[..., None]
        self.a = self.a * (1 - a) + a

    def textura(self, passo_um, rng):
        return ruido(self.n, self.n, max(1.0, passo_um * self.esc), rng)


def arredonda(m, raio_px, rugas=0):
    """Arredonda cantos de uma máscara (desfoca e recorta de novo); `rugas` é um ruído que ondula a borda."""
    im = Image.fromarray((m * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(raio_px))
    return suave(0.4, 0.6, np.asarray(im, np.float32) / 255 + rugas)


def desfoca(rec, raio_um):
    """Foco próprio de cada célula: amolece bordas e detalhes do recorte."""
    f = ImageFilter.GaussianBlur(raio_um * rec.esc)
    camadas = np.dstack([rec.rgb, rec.a * 255])
    im = Image.fromarray(np.clip(camadas + 0.5, 0, 255).astype(np.uint8), "RGBA").filter(f)
    camadas = np.asarray(im, np.float32)
    rec.rgb, rec.a = camadas[..., :3].copy(), camadas[..., 3] / 255
    return rec


# ---------------------------------------------------------------- hemácias
def _espalha(rng, cx, cy, r, n, raio_min, raio_max):
    """n pontos uniformes num disco."""
    d, t = r * np.sqrt(rng.random(n)), rng.uniform(0, 6.283, n)
    return list(zip(cx + d * np.cos(t), cy + d * np.sin(t), rng.uniform(raio_min, raio_max, n)))


HEMACIAS = (
    "normal",
    "esferocito",
    "eliptocito",
    "ovalocito",
    "drepanocito",
    "codocito",
    "estomatocito",
    "dacriocito",
    "esquizocito",
    "equinocito",
    "acantocito",
    "mordida",
    "bolha",
    "policromatica",
    "densa",
)


def achata(pts, cx, cy, vizinhos):
    """Células encostadas se achatam: corta o contorno no meio do caminho até cada vizinha."""
    for nx, ny in vizinhos:
        u = np.array([nx - cx, ny - cy])
        dist = np.hypot(*u)
        u /= dist
        excesso = np.clip((pts - (cx, cy)) @ u - (dist / 2 - 0.03), 0, None)
        pts = pts - excesso[:, None] * u * 0.6
    return pts


def hemacia(tipo, cx, cy, d, esc, rng, palidez=0.36, vizinhos=(), arraste=None):
    """d = diâmetro em µm; palidez = fração do raio ocupada pelo halo central; arraste = direção do esfregaço."""
    r = d / 2
    ang = rng.uniform(0, 6.283)
    if arraste is not None and tipo in ("normal", "policromatica"):
        ang = arraste + rng.normal(0, 0.6)
    estica = abs(rng.normal(0, 0.06))  # tração do esfregaço: poucas ficam bem ovais
    a, b = r * (1.01 + estica), r * (0.99 - estica)
    corpo, borda, raio, irregular = (
        HEMACIA,
        HEMACIA_BORDA,
        None,
        0.034 if rng.random() > 0.1 else 0.06,
    )  # algumas bem deformadas
    forca = 0.95  # intensidade do halo central

    if tipo == "esferocito":
        a = b = r * 0.83
        corpo, borda, forca, irregular = (188, 102, 114), (170, 84, 104), 0, 0.006
    elif tipo == "eliptocito":
        a, b = r * 1.45, r * 0.62
    elif tipo == "ovalocito":
        a, b = r * 1.22, r * 0.84
    elif tipo == "densa":
        a, b, corpo, borda, forca, irregular = r * 0.9, r * 0.85, (172, 88, 108), (155, 72, 98), 0, 0.05
    elif tipo == "policromatica":
        a, b, corpo, borda, forca = a * 1.08, b * 1.08, (187, 133, 149), (168, 113, 137), 0.4
    elif tipo == "dacriocito":
        a = b = r * 0.82
        raio = lambda t: 1 + 1.25 * np.exp(-((np.angle(np.exp(1j * t)) / 0.3) ** 2))
    elif tipo == "equinocito":
        a = b = r * 0.93
        n = int(rng.integers(12, 17))
        raio = lambda t: 1 + 0.14 * np.maximum(0, np.cos(n * t)) ** 2
        forca = 0.6
    elif tipo == "acantocito":
        a = b = r * 0.82
        esp = [
            (rng.uniform(-3.14, 3.14), rng.uniform(0.2, 0.45), rng.uniform(0.07, 0.12))
            for _ in range(rng.integers(5, 10))
        ]
        raio = lambda t: 1 + sum(h * np.exp(-((np.angle(np.exp(1j * (t - p))) / w) ** 2)) for p, h, w in esp)
        forca, corpo = 0.25, (190, 105, 118)

    rec = Recorte(cx, cy, r * 2.3, esc)
    c, s = np.cos(ang), np.sin(ang)
    u, v = rec.X * c + rec.Y * s, -rec.X * s + rec.Y * c

    if tipo == "drepanocito":
        if rng.random() < 0.22:  # em barco: mais larga, quase reta, com as duas pontas
            L, curva, largura, ponta = d * rng.uniform(1.25, 1.5), rng.uniform(0.25, 0.7), rng.uniform(0.4, 0.5), 0.9
        else:  # foice clássica: ponta alta afina mais as extremidades
            L, curva, largura, ponta = (
                d * rng.uniform(1.45, 1.9),
                rng.uniform(0.7, 2.6),
                rng.uniform(0.25, 0.38),
                rng.uniform(1.0, 1.5),
            )
        m = rec.mascara([fita(cx, cy, L / curva, ang, curva, d * largura, ponta)])
        cor = mistura((174, 92, 112), (200, 126, 132), rec.textura(1.5, rng) * 0.6 + 0.5)
        rec.pinta(m, cor + (rec.textura(0.28, rng) * 9)[..., None], 0.95)
        return rec
    if tipo == "esquizocito":
        forma = rng.integers(3)
        if forma == 2:  # fragmento em meia-lua
            p = fita(cx, cy, r * 0.8, ang, rng.uniform(2.0, 2.8), r * 0.85, 0.35)
        else:
            if forma == 0:  # capacete, com duas pontas
                p = contorno(0, 0, r, r, 0, rng, 0.02)
                corte = np.where(np.abs(p[:, 1]) > 0.55 * r, 0.45 * r, 0.05 * r + 0.12 * np.abs(p[:, 1]))
                p[:, 0] = np.minimum(p[:, 0], corte)
            else:  # triangular, com lados ligeiramente curvos
                p = contorno(0, 0, r * 0.8, r * 0.72, 0, rng, 0.05, lambda t: 1 + 0.24 * np.cos(3 * t))
            p = p @ np.array([[c, s], [-s, c]]) + (cx, cy)
        m = arredonda(rec.mascara([p]), 0.3 * esc)
        miolo = suave(
            0.5,
            1.0,
            np.asarray(
                Image.fromarray((m * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.7 * esc)), np.float32
            )
            / 255,
        )  # borda mais corada que o centro
        cor = mistura((176, 96, 114), (202, 134, 138), miolo)
        rec.pinta(m, cor + (rec.textura(1.3, rng) * 6 + rec.textura(0.28, rng) * 9)[..., None], 0.96)
        return rec

    pts = contorno(cx, cy, a, b, ang, rng, irregular, raio)
    if tipo not in ("equinocito", "acantocito", "dacriocito"):
        pts = achata(pts, cx, cy, vizinhos)
    m = rec.mascara([pts])
    if tipo not in ("equinocito", "acantocito"):
        m = arredonda(m, 0.22 * esc, rec.textura(1.1, rng) * 0.16)  # membrana ondulada, mas sem quinas
    if tipo in ("mordida", "bolha"):
        bx, by = cx + 0.95 * r * np.cos(ang), cy + 0.95 * r * np.sin(ang)
        furo = rec.mascara(
            pontos=[(bx, by, r * 0.45)]
            if tipo == "mordida"
            else [(cx + 0.55 * r * np.cos(ang), cy + 0.55 * r * np.sin(ang), r * 0.33)]
        )
        if tipo == "mordida":
            m = m * (1 - furo)

    rho = np.sqrt((u / a) ** 2 + (v / b) ** 2)
    cor = mistura(corpo, borda, suave(0.6, 0.98, rho))
    cor += (rec.textura(1.3, rng) * 7 + rec.textura(0.28, rng) * 9)[..., None]
    lado = rng.uniform(0, 6.283)  # espessura desigual: um lado cora mais que o outro
    cor += ((rec.X * np.cos(lado) + rec.Y * np.sin(lado)) / r * rng.uniform(0, 7))[..., None]
    cor += rng.normal(0, 1, 3).astype(np.float32) * 2 + rng.normal(0, 4.5)  # cada hemácia tem seu tom
    ox, oy = rng.normal(0, 0.1, 2)
    palidez *= rng.uniform(0.7, 1.25)
    rho_p = np.sqrt((u / a - ox) ** 2 + (v / b * rng.uniform(0.85, 1.15) - oy) ** 2) + rec.textura(2.2, rng) * 0.11
    if tipo == "codocito":
        rho_a, alvo = rho_p + rec.textura(1.2, rng) * 0.05, rng.uniform(0.04, 0.16)  # alvo difuso e irregular
        anel = suave(alvo, alvo + 0.28, rho_a) * (1 - suave(0.5, 0.76, rho_a))
        cor = mistura(cor, PALIDO, anel * 0.92)
    elif tipo == "estomatocito":
        fenda = 1 - suave(0.6, 1.4, np.sqrt((u / (0.55 * r)) ** 2 + (v / (0.13 * r)) ** 2))
        cor = mistura(cor, PALIDO, fenda * 0.95)
    elif forca:
        borda_halo = rng.uniform(0.2, 0.42)  # halo ora nítido, ora difuso
        halo = 1 - suave(max(0.0, palidez - 0.26), palidez + borda_halo, rho_p)
        cor = mistura(cor, PALIDO, halo * min(1.0, forca * (0.6 + palidez)))
    rec.pinta(m, cor, 0.97)
    if tipo == "bolha":
        rec.pinta(furo * m, (236, 228, 226), 0.95)
    return rec


INCLUSOES = (
    "howell_jolly",
    "pontilhado",
    "plasmodium_anel",
    "plasmodium_trofozoito",
    "plasmodium_gametocito",
    "babesia",
)


def inclui(rec, tipo, d, rng):
    """Acrescenta uma inclusão ou parasita dentro da hemácia já desenhada."""
    cx, cy, r = rec.cx, rec.cy, d / 2
    px, py = cx + rng.uniform(-0.4, 0.4) * r, cy + rng.uniform(-0.4, 0.4) * r
    if tipo == "howell_jolly":
        rec.pinta(rec.mascara(pontos=[(px, py, rng.uniform(0.4, 0.55))]), (72, 34, 98))
    elif tipo == "pontilhado":
        rec.pinta(rec.mascara(pontos=_espalha(rng, cx, cy, r * 0.8, 40, 0.09, 0.17)), (90, 80, 150), 0.85)
    elif tipo == "plasmodium_anel":
        ra, ang, t = rng.uniform(0.9, 1.5), rng.uniform(0, 3.14), rng.uniform(0, 6.283)
        rb = ra * rng.uniform(0.7, 1.0)
        fora = rec.mascara([contorno(px, py, ra, rb, ang, rng, 0.07)])
        # miolo deslocado para longe da cromatina: citoplasma mais grosso de um lado e às vezes aberto do outro
        dx, dy = (ra * rng.uniform(0.06, 0.2) * f(t) for f in (np.cos, np.sin))
        dentro = rec.mascara([contorno(px - dx, py - dy, ra * 0.76, rb * 0.74, ang, rng, 0.07)])
        rec.pinta(np.clip(fora - dentro, 0, 1), (112, 100, 162), 0.8)
        for dt in (0, 0.9)[: 1 + (rng.random() < 0.15)]:  # às vezes há dois pontos de cromatina
            rec.pinta(
                rec.mascara(
                    [
                        contorno(
                            px + ra * 0.92 * np.cos(t + dt),
                            py + rb * 0.92 * np.sin(t + dt),
                            rng.uniform(0.28, 0.42),
                            0.26,
                            t,
                            rng,
                            0.08,
                        )
                    ]
                ),
                (122, 34, 104),
                0.95,
            )
    elif tipo == "plasmodium_trofozoito":
        m = rec.mascara([contorno(px, py, r * 0.55, r * 0.42, rng.uniform(0, 3), rng, 0.2)])
        rec.pinta(
            arredonda(m, 0.2 * rec.esc),
            mistura((150, 132, 178), (122, 104, 164), rec.textura(0.7, rng) * 0.5 + 0.5),
            0.75,
        )
        rec.pinta(rec.mascara(pontos=[(px + 0.5, py, 0.55)]), (120, 32, 108))
        rec.pinta(rec.mascara(pontos=_espalha(rng, px, py, r * 0.3, 8, 0.12, 0.22)), (130, 100, 60))
    elif tipo == "plasmodium_gametocito":
        m = rec.mascara([fita(cx, cy, d * 0.8, rng.uniform(0, 6.3), 1.6, d * 0.42, 0.45)])
        rec.pinta(m, mistura((152, 130, 176), (124, 104, 164), rec.textura(0.9, rng) * 0.5 + 0.5), 0.92)
        rec.pinta(rec.mascara(pontos=_espalha(rng, cx, cy, 0.9, 14, 0.15, 0.3)), (95, 40, 90))
    elif tipo == "babesia":
        base = rng.uniform(0, 6.3)
        k = int(rng.choice([1, 2, 4], p=[0.4, 0.42, 0.18]))  # isolado, par piriforme ou tétrade (cruz de Malta)
        for i in range(k):
            t = base + i * (6.283 / k if k == 4 else rng.uniform(0.7, 1.3)) + rng.normal(0, 0.3 if k == 4 else 0.2)
            a, longe = rng.uniform(0.58, 0.92), rng.uniform(0.62, 0.95)
            # gota: ponta fina para o centro do grupo, extremidade larga com a cromatina para fora
            m = rec.mascara(
                [
                    contorno(
                        px + longe * np.cos(t),
                        py + longe * np.sin(t),
                        a,
                        a * rng.uniform(0.36, 0.52),
                        t,
                        rng,
                        0.05,
                        lambda v: 0.8 + 0.2 * np.cos(v),
                    )
                ]
            )
            m = arredonda(m, 0.08 * rec.esc)
            rec.pinta(
                m, mistura((140, 108, 164), (106, 76, 146), rec.textura(0.4, rng) * 0.5 + 0.5), rng.uniform(0.55, 0.92)
            )
            fora = longe + a * 0.45
            rec.pinta(
                rec.mascara(
                    [
                        contorno(
                            px + fora * np.cos(t),
                            py + fora * np.sin(t),
                            rng.uniform(0.2, 0.29),
                            rng.uniform(0.15, 0.22),
                            t + 1.57,
                            rng,
                            0.1,
                        )
                    ]
                )
                * m,
                (108, 38, 108),
                0.88,
            )
    else:
        raise ValueError(f"inclusão desconhecida: {tipo}")
    return rec


# ---------------------------------------------------------------- plaquetas e tripanossoma
def sombra_nuclear(cx, cy, esc, rng, arraste):
    """Célula rompida no esfregaço: resto de núcleo pálido, borrado e puxado na direção do arraste."""
    rec = Recorte(cx, cy, 9, esc)
    polis = [
        contorno(cx + x, cy + y, rng.uniform(2.2, 4.2), rng.uniform(1.4, 2.8), arraste + rng.normal(0, 0.3), rng, 0.2)
        for x, y in rng.normal(0, 1.3, (4, 2))
    ]
    m = arredonda(rec.mascara(polis), 0.9 * esc, rec.textura(1.6, rng) * 0.45)
    cor = mistura((196, 160, 200), (150, 108, 172), rec.textura(1.3, rng) * 0.5 + 0.5)
    rec.pinta(m * (0.75 + 0.25 * np.clip(rec.textura(0.8, rng), -1, 1)), cor, 0.7)
    return desfoca(rec, 0.35)


def plaqueta(cx, cy, d, esc, rng):
    rec = Recorte(cx, cy, d * 0.85, esc)
    ang = rng.uniform(0, 6.283)
    k = rng.uniform(0.5, 0.98)  # de alongada a redonda
    m = rec.mascara([contorno(cx, cy, d / 2, d / 2 * k, ang, rng, rng.uniform(0.05, 0.17))])
    finos = [
        ((cx, cy), (cx + d * 0.62 * np.cos(t), cy + d * 0.62 * np.sin(t)), 0.2)
        for t in rng.uniform(0, 6.283, rng.choice([0, 0, 0, 1, 2, 3]))
    ]  # pseudópodes
    m = arredonda(np.maximum(m, rec.mascara(linhas=finos) * 0.7), 0.13 * esc)
    # hialômero pálido na borda e granulômero arroxeado, sem limite nítido, no centro
    ox, oy = rng.normal(0, 0.06 * d, 2)
    centro = 1 - suave(
        0.25, 1.0, np.hypot(rec.X - ox, rec.Y - oy) / (d / 2 * (0.5 + 0.5 * k)) + rec.textura(0.7, rng) * 0.25
    )
    cor = mistura((201, 180, 206), (152, 108, 166), centro * rng.uniform(0.6, 1.0))
    rec.pinta(m, cor + rec.textura(0.25, rng)[..., None] * 9, 0.88)
    graos = _espalha(rng, cx + ox, cy + oy, d * 0.34, int(rng.uniform(5, 9) * d), 0.06, 0.15)
    rec.pinta(rec.mascara(pontos=graos) * m, (112, 62, 138), 0.7)
    return desfoca(rec, rng.uniform(0.05, 0.12))


def tripanossoma(cx, cy, esc, rng):
    rec = Recorte(cx, cy, 14, esc)
    L, curva = rng.uniform(17, 21), rng.uniform(2.6, 4.0)
    R, ini = L / curva, rng.uniform(0, 6.3)
    a = ini + np.linspace(0, curva, 60)
    meio = ini + curva / 2
    o = np.array([cx - R * np.cos(meio), cy - R * np.sin(meio)])
    eixo = o + R * np.stack([np.cos(a), np.sin(a)], 1)
    onda = o + (R + 1.5 + 0.55 * np.sin(np.linspace(0, 22, 60)))[:, None] * np.stack([np.cos(a), np.sin(a)], 1)
    rec.pinta(rec.mascara([np.concatenate([eixo[4:52], onda[4:52][::-1]])]), (170, 150, 200), 0.55)
    rec.pinta(rec.mascara(linhas=[(onda[i], onda[i + 1], 0.22) for i in range(4, 51)]), (105, 62, 140))
    corpo = mistura((150, 130, 184), (108, 86, 156), rec.textura(0.9, rng) * 0.6 + 0.5)
    meio = ini + curva * 0.43  # centro do corpo, que é mais curto que o flagelo
    rec.pinta(
        arredonda(
            rec.mascara([fita(o[0] + R * np.cos(meio), o[1] + R * np.sin(meio), R, ini, curva * 0.86, 2.0, 0.55)]),
            0.2 * esc,
        ),
        corpo,
        0.92,
    )
    flag = o + R * np.stack([np.cos(a[46:]), np.sin(a[46:])], 1)
    rec.pinta(rec.mascara(linhas=[(flag[i], flag[i + 1], 0.22) for i in range(len(flag) - 1)]), (105, 62, 140))
    rec.pinta(rec.mascara(pontos=[(*eixo[7], 0.48)]), (60, 14, 78))  # cinetoplasto
    rec.pinta(rec.mascara([contorno(*eixo[27], 1.35, 0.85, a[27] + 1.57, rng, 0.07)]), (92, 44, 120), 0.9)
    return desfoca(rec, 0.09)


# ---------------------------------------------------------------- leucócitos
# tipo: (diâmetro mínimo, máximo) em µm
LEUCOCITOS = {
    "neutrofilo": (12, 14),
    "bastonete": (12, 14),
    "hipersegmentado": (13.5, 16),
    "toxico": (12, 14.5),
    "pseudo_pelger": (11.5, 13.5),
    "eosinofilo": (13, 15),
    "basofilo": (11, 13),
    "linfocito": (8, 10),
    "linfocito_reativo": (13, 16.5),
    "monocito": (15, 18),
    "blasto": (11.5, 19),
}


def _nucleo(rec, masc, rng, claro, escuro, grumo, contraste=1.0):
    """Pinta cromatina: grumos escuros sobre base clara; `grumo` = tamanho em µm."""
    n = rec.textura(grumo, rng) + 0.55 * rec.textura(grumo * 0.45, rng) + 0.35 * rec.textura(grumo * 0.22, rng)
    cor = mistura(claro, escuro, suave(-0.85, 0.95, n * contraste))
    cor += rec.textura(0.2, rng)[..., None] * 11
    rec.pinta(masc, cor, 0.97)
    interior = Image.fromarray((masc * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.35 * rec.esc))
    membrana = np.clip(masc - np.asarray(interior, np.float32) / 255, 0, 1)
    rec.pinta(np.clip(membrana * 2.2, 0, 1) * masc, escuro, 0.6)


def _lobos(rec, rng, R, n, tam, filamento=0.3):
    """Lóbulos ao longo de um arco, unidos por filamentos finos."""
    ini = rng.uniform(0, 6.3)
    abertura = min(5.2, 1.4 * (n - 1) + rng.uniform(0, 0.3)) if n > 2 else rng.uniform(1.9, 2.5)
    solto = 1 if n < 5 else 0.5  # com muitos lóbulos, menos sorteio para que não se fundam
    polis, centros = [], []
    for i in range(n):
        t = ini + abertura * i / max(1, n - 1) + rng.uniform(-0.18, 0.18) * solto
        d = R * (rng.uniform(0.38, 0.54) if n < 5 else rng.uniform(0.4, 0.5) + 0.14 * (i % 2))
        x, y = rec.cx + d * np.cos(t), rec.cy + d * np.sin(t)
        centros.append((x, y))
        polis.append(
            contorno(
                x,
                y,
                R * tam * rng.uniform(0.85, 1.2),
                R * tam * rng.uniform(0.68, 0.95),
                t + 1.57 + rng.normal(0, 0.4),
                rng,
                0.08,
            )
        )
    lobos = arredonda(rec.mascara(polis), (0.4 if n < 5 else 0.2) * rec.esc)
    return np.maximum(lobos, rec.mascara(linhas=[(centros[i], centros[i + 1], filamento) for i in range(n - 1)]))


def leucocito(tipo, cx, cy, d, esc, rng):
    R = d / 2
    rec = Recorte(cx, cy, R * 1.45, esc)
    irregular = {"linfocito_reativo": 0.11, "monocito": 0.09, "blasto": 0.1, "basofilo": 0.06}.get(tipo, 0.05)
    celula = rec.mascara([contorno(cx, cy, R, R * rng.uniform(0.9, 1.0), rng.uniform(0, 3), rng, irregular)])
    # blasto: raio maior desfaz as facetas e deixa só ondulações largas
    raio, ruga = (1.0, 0.05) if tipo == "blasto" else (0.3, 0.2)
    celula = arredonda(celula, raio * esc, rec.textura(1.5, rng) * ruga)
    rho = np.sqrt(rec.X**2 + rec.Y**2) / R
    citoplasma = {
        "linfocito": ((188, 196, 220), (156, 170, 208)),
        "linfocito_reativo": ((200, 205, 226), (146, 160, 204)),
        "monocito": ((190, 186, 204), (168, 166, 192)),
        "blasto": ((168, 172, 210), (134, 142, 192)),
        "eosinofilo": ((226, 190, 188), (218, 184, 188)),
        "basofilo": ((176, 146, 190), (182, 154, 194)),
        "toxico": ((211, 191, 212), (200, 180, 206)),
        "pseudo_pelger": ((220, 214, 224), (210, 204, 218)),
    }.get(tipo, ((221, 196, 212), (212, 186, 206)))
    cor = mistura(*citoplasma, suave(0.6, 1.0, rho + rec.textura(2.5, rng) * 0.18))
    if tipo == "blasto":
        cor += (FUNDO - cor) * rng.uniform(-0.4, 0.5)  # basofilia de intensa a pálida
    cor += (rec.textura(1.6, rng) * 9 + rec.textura(0.25, rng) * 8)[..., None]
    rec.pinta(celula, cor, 0.96)

    def graos(n, raio_min, raio_max, cor, alfa, alcance=0.93):
        rec.pinta(rec.mascara(pontos=_espalha(rng, cx, cy, R * alcance, n, raio_min, raio_max)) * celula, cor, alfa)

    escuro = ((126, 78, 150), (58, 26, 98))
    if tipo in ("neutrofilo", "toxico", "hipersegmentado", "bastonete", "pseudo_pelger"):
        if tipo != "pseudo_pelger":
            graos(int(7 * R * R), 0.09, 0.17, (178, 128, 176), 0.7)
        if tipo == "toxico":
            graos(int(3 * R * R), 0.17, 0.3, (98, 58, 128), 0.9)
            t = rng.uniform(0, 6.3)  # corpúsculo de Döhle na periferia
            m = rec.mascara(
                [contorno(cx + 0.75 * R * np.cos(t), cy + 0.75 * R * np.sin(t), 1.0, 0.65, t + 1.57, rng, 0.15)]
            )
            rec.pinta(m * celula, (150, 164, 212), 0.85)
            for x, y, r in _espalha(rng, cx, cy, R * 0.7, int(rng.integers(2, 6)), 0.35, 0.7):
                rec.pinta(rec.mascara(pontos=[(x, y, r)]), (232, 224, 230), 0.9)
        if tipo == "bastonete":
            nuc = arredonda(
                rec.mascara(
                    [
                        fita(
                            cx,
                            cy,
                            R * rng.uniform(0.42, 0.52),
                            rng.uniform(0, 6.3),
                            rng.uniform(2.9, 4.2),
                            R * rng.uniform(0.36, 0.46),
                            0.25,
                        )
                    ]
                ),
                0.5 * esc,
            )
        elif tipo == "hipersegmentado":
            nuc = _lobos(rec, rng, R, int(rng.choice([5, 6, 7], p=[0.45, 0.4, 0.15])), 0.21, 0.34)
        elif tipo == "pseudo_pelger":
            nuc = _lobos(rec, rng, R, 2, 0.35, 0.3)
        else:
            n = int(rng.choice([2, 3, 4, 5], p=[0.14, 0.5, 0.34, 0.02]))  # 5 lóbulos é raro fora da megaloblástica
            nuc = _lobos(rec, rng, R, n, {2: 0.38, 3: 0.33, 4: 0.28, 5: 0.24}[n], 0.45)
        _nucleo(rec, nuc * celula, rng, *escuro, 1.1, 1.3)
    elif tipo == "eosinofilo":
        # grânulos miúdos em camadas, cada uma com seu tom: encostam e se cobrem, sem formar mosaico
        for cor_g in ((196, 104, 98), (214, 128, 108), (205, 114, 98), (226, 150, 124)):
            graos(int(3.2 * R * R), 0.2, 0.34, cor_g, 0.62, 0.95)
        _nucleo(
            rec,
            _lobos(rec, rng, R, 2 if rng.random() < 0.85 else 3, 0.34) * celula,
            rng,
            (140, 92, 158),
            (74, 38, 110),
            1.2,
        )
        graos(int(0.5 * R * R), 0.2, 0.32, (210, 126, 112), 0.4)  # alguns ficam por cima do núcleo
    elif tipo == "basofilo":
        _nucleo(rec, _lobos(rec, rng, R, 3, 0.36, 1.2) * celula, rng, (128, 86, 152), (88, 52, 126), 1.3)
        # grânulos grosseiros empilhados: a massa escura esconde o núcleo e chega a abaular a borda
        rec.pinta(celula, (84, 48, 116), 0.6)
        for cor_g, n in (((86, 48, 120), 4), ((62, 30, 96), 5), ((44, 20, 74), 3.5)):
            rec.pinta(rec.mascara(pontos=_espalha(rng, cx, cy, R * 0.93, int(n * R * R), 0.24, 0.5)), cor_g, 0.8)
    elif tipo == "linfocito":
        k, t = rng.uniform(0.78, 0.86), rng.uniform(0, 6.3)
        x, y = cx + (1 - k) * R * 0.8 * np.cos(t), cy + (1 - k) * R * 0.8 * np.sin(t)
        _nucleo(
            rec,
            rec.mascara([contorno(x, y, R * k, R * k * 0.95, t, rng, 0.025)]) * celula,
            rng,
            (112, 68, 144),
            (54, 24, 96),
            1.6,
            1.4,
        )
        if rng.random() < 0.3:
            graos(int(rng.integers(2, 7)), 0.14, 0.25, (110, 44, 122), 0.9)
    elif tipo == "linfocito_reativo":
        t = rng.uniform(0, 6.3)
        m = rec.mascara([contorno(cx + 0.2 * R * np.cos(t), cy + 0.2 * R * np.sin(t), R * 0.64, R * 0.5, t, rng, 0.07)])
        _nucleo(rec, m * celula, rng, (138, 96, 164), (80, 46, 122), 1.2)
    elif tipo == "monocito":
        manchas = suave(-0.5, 0.9, rec.textura(1.1, rng) + 0.6 * rec.textura(0.5, rng))  # aspecto de vidro moído
        rec.pinta(celula * manchas, (158, 152, 186), 0.5)
        graos(int(5 * R * R), 0.06, 0.13, (150, 108, 148), 0.55)
        for x, y, r in _espalha(rng, cx, cy, R * 0.75, int(rng.integers(3, 9)), 0.3, 0.75):
            rec.pinta(rec.mascara(pontos=[(x, y, r)]) * celula, (224, 221, 228), 0.6)
        nuc = rec.mascara([fita(cx, cy, R * 0.42, rng.uniform(0, 6.3), rng.uniform(2.3, 3.6), R * 0.82, 0.32)])
        # deforma com ruído para dar dobras ao núcleo
        nuc = suave(
            0.42,
            0.58,
            np.asarray(
                Image.fromarray((nuc * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.7 * esc)), np.float32
            )
            / 255
            + rec.textura(2.6, rng) * 0.2,
        )
        _nucleo(rec, nuc * celula, rng, (166, 130, 184), (110, 74, 148), 0.8, 1.1)
    elif tipo == "blasto":
        t = rng.uniform(0, 6.3)
        k = rng.uniform(0.66, 0.88)  # relação núcleo-citoplasma
        fuga = (0.97 - k) * rng.uniform(0.2, 0.9)
        x, y = cx + fuga * R * np.cos(t), cy + fuga * R * np.sin(t)
        nuc = rec.mascara([contorno(x, y, R * k, R * k * rng.uniform(0.82, 0.98), rng.uniform(0, 3), rng, 0.07)])
        if rng.random() < 0.35:  # núcleo chanfrado ou dobrado
            v, prof = t + 3.14 + rng.normal(0, 0.5), k * rng.uniform(0.85, 1.1)
            nuc *= 1 - rec.mascara(
                [
                    contorno(
                        x + prof * R * np.cos(v),
                        y + prof * R * np.sin(v),
                        R * rng.uniform(0.2, 0.42),
                        R * rng.uniform(0.12, 0.2),
                        v,
                        rng,
                        0.1,
                    )
                ]
            )
        nuc = arredonda(nuc, 0.6 * esc) * celula
        _nucleo(rec, nuc, rng, (162, 118, 182), (120, 75, 152), 0.42, 0.9)
        for nx, ny, r in _espalha(rng, x, y, R * 0.45, int(rng.integers(1, 4)), R * 0.11, R * 0.17):
            dist = np.hypot(rec.X + cx - nx, rec.Y + cy - ny) / r + rec.textura(1.2, rng) * 0.25
            rec.pinta(np.exp(-(((dist - 1.05) / 0.25) ** 2)), (112, 70, 148), 0.45)  # cromatina condensada em volta
            rec.pinta((1 - suave(0.5, 1.1, dist)) * nuc, (184, 164, 210), 0.8)
        if rng.random() < 0.2:  # vacúolos pequenos
            for vx, vy, r in _espalha(rng, cx, cy, R * 0.88, int(rng.integers(3, 9)), 0.22, 0.5):
                rec.pinta(rec.mascara([contorno(vx, vy, r, r * 0.85, 0, rng, 0.06)]) * celula, (226, 222, 232), 0.7)
        if rng.random() < 0.1:  # bastonete de Auer, no lado com mais citoplasma
            v, giro = t + 3.14 + rng.normal(0, 0.25), rng.uniform(1.1, 2.0)
            ax, ay = cx + 0.8 * R * np.cos(v), cy + 0.8 * R * np.sin(v)
            meio = rng.uniform(1.1, 1.8)
            dx, dy = meio * np.cos(v + giro), meio * np.sin(v + giro)
            rec.pinta(
                rec.mascara(linhas=[((ax - dx, ay - dy), (ax + dx, ay + dy), 0.24)]) * celula, (146, 52, 112), 0.8
            )
    else:
        raise ValueError(f"leucócito desconhecido: {tipo}")
    return desfoca(rec, rng.uniform(0.06, 0.13))
