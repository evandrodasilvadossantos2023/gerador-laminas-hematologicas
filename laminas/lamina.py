# Gerador de Lâminas Hematológicas Sintéticas
# Desenvolvido por Evandro Santos para fins acadêmicos (curso de Hematologia).
"""Composição do campo microscópico a partir de um perfil de doencas.json."""

import json
import os

import numpy as np
from PIL import Image, ImageFilter

from . import celulas as c

CAMINHO_PERFIS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "doencas.json")
AUMENTOS = {"100x": 11.0, "40x": 4.6}  # pixels por µm
LIMITES = (400, 4000, 300, 3000)  # largura mín/máx, altura mín/máx
LIMITES_DENSIDADE = (0.5, 1.4)  # multiplica a densidade do perfil
# expoente da densidade óptica em cada canal (R, G, B): acima de 1 a célula absorve mais aquela cor
COLORACOES = {
    "padrão": (1, 1, 1),
    "clara": (0.65, 0.65, 0.65),
    "intensa": (1.35, 1.35, 1.35),
    "rosada": (0.75, 1.1, 1.15),
    "azulada": (1.5, 1.1, 0.8),
}
ARTEFATOS = {"nenhum": 0, "normal": 1, "muitos": 5}  # multiplica os grumos de corante e as células rompidas


def carregar_perfis(caminho=CAMINHO_PERFIS):
    """{código: perfil completo}. Cada doença herda de "normal" o que não redefine."""
    with open(caminho, encoding="utf-8") as f:
        doencas = json.load(f)["diseases"]
    base = next(d for d in doencas if d["code"] == "normal")["lamina"]
    perfis = {}
    for d in doencas:
        p = {**base, **d.get("lamina", {})}
        validos = {"hemacias": c.HEMACIAS, "leucocitos": c.LEUCOCITOS, "inclusoes": c.INCLUSOES}
        for chave, nomes in validos.items():
            erradas = [n for n in p[chave] if n not in nomes]
            if erradas:
                raise ValueError(f"{d['code']}: {chave} desconhecido(s): {', '.join(erradas)}")
        for chave in set(p) - set(base):
            raise ValueError(f"{d['code']}: parâmetro desconhecido: {chave}")
        perfis[d["code"]] = {**d, "lamina": p}
    return perfis


def _sorteia(rng, proporcoes, n):
    """Reparte n células conforme as proporções (maiores restos, desempate aleatório)."""
    if not proporcoes or n <= 0:
        return []
    nomes = list(proporcoes)
    p = np.array([proporcoes[k] for k in nomes], float)
    exato = p / p.sum() * n
    q = exato.astype(int)
    resto = exato - q
    if n - q.sum():
        for i in rng.choice(len(nomes), n - q.sum(), replace=False, p=resto / resto.sum()):
            q[i] += 1
    lista = [nome for nome, k in zip(nomes, q) for _ in range(k)]
    rng.shuffle(lista)
    return lista


def _livre(rng, W, H, raio, ocupados, tentativas=200):
    for _ in range(tentativas):
        x, y = rng.uniform(raio, max(raio, W - raio)), rng.uniform(raio, max(raio, H - raio))
        if all(np.hypot(x - ox, y - oy) > raio + orad for ox, oy, orad in ocupados):
            ocupados.append((x, y, raio))
            return x, y
    return None  # campo cheio: melhor omitir do que empilhar


def _posicoes_hemacias(rng, W, H, p, bloqueios):
    """Monocamada irregular: grade perturbada, com áreas cheias e vazias, e parte das células sobreposta."""
    passo = p["diametro"] * 1.095 / np.sqrt(p["densidade"])
    pts = []
    for j, y in enumerate(np.arange(-2, H + 3, passo * 0.87)):
        for x in np.arange(-2 + (j % 2) * passo / 2, W + 3, passo):
            pts.append((x, y))
    pts = np.array(pts)
    for _ in range(4):  # ondas largas adensam e abrem regiões do campo
        ang, onda = rng.uniform(0, 6.283), rng.uniform(25, 70)
        direcao = np.array([np.cos(ang), np.sin(ang)])
        pts += np.sin(pts @ direcao * 6.283 / onda + rng.uniform(0, 6.283))[:, None] * direcao * onda * 0.028
    pts += rng.normal(0, passo * 0.33, (len(pts), 2))
    # a maioria se afasta até encostar; algumas aceitam ficar por cima da vizinha
    folga = np.where(rng.random(len(pts)) < 0.08, 0.74, 0.97)
    minimo = p["diametro"] * np.minimum(folga[:, None], folga[None])
    for _ in range(25):
        for x, y, r in bloqueios:  # leucócitos empurram as hemácias em volta
            v = pts - (x, y)
            dist = np.hypot(*v.T) + 1e-6
            pts += v / dist[:, None] * np.clip(r + p["diametro"] * 0.46 - dist, 0, None)[:, None] * 0.5
        dif = pts[:, None] - pts[None]
        dist = np.sqrt((dif**2).sum(-1)) + np.eye(len(pts)) * 1e3
        empurra = np.clip(minimo - dist, 0, None) / dist
        pts += (dif * empurra[..., None]).sum(1) * 0.3
    for x, y, r in bloqueios:
        d = np.hypot(pts[:, 0] - x, pts[:, 1] - y)
        pts = pts[d > r + p["diametro"] * 0.36]
    return pts


def _agrupa(rng, W, H, p, pts):
    """Substitui parte das hemácias por rouleaux (pilhas) ou aglutinados."""
    d = p["diametro"]
    grupos = []
    alvo = int(len(pts) * 0.65)
    while sum(map(len, grupos)) < alvo:
        x, y = rng.uniform(0, W), rng.uniform(0, H)
        if p["arranjo"] == "rouleaux":
            ang, n = rng.uniform(0, 6.3), int(rng.integers(4, 11))
            g = []
            for _ in range(n):
                g.append((x, y))
                x, y = x + np.cos(ang) * d * 0.36, y + np.sin(ang) * d * 0.36
                ang += rng.normal(0, 0.12)
        else:
            n = int(rng.integers(8, 24))
            g = [(x, y) for x, y in rng.normal((x, y), d * np.sqrt(n) * 0.19, (n, 2))]
        grupos.append(g)
    agrupadas = np.array([q for g in grupos for q in g])
    soltas = pts[rng.permutation(len(pts))[: len(pts) - alvo]]
    return np.concatenate([soltas, agrupadas])


def _aplica(tela, rec, multiplica):
    """Compõe o recorte na tela; devolve a caixa visível [x0,y0,x1,y1] ou None."""
    H, W = tela.shape[:2]
    x0, y0 = max(rec.x0, 0), max(rec.y0, 0)
    x1, y1 = min(rec.x0 + rec.n, W), min(rec.y0 + rec.n, H)
    if x1 <= x0 or y1 <= y0:
        return None
    fatia = (slice(y0 - rec.y0, y1 - rec.y0), slice(x0 - rec.x0, x1 - rec.x0))
    rgb, a = rec.rgb[fatia], rec.a[fatia][..., None]
    alvo = tela[y0:y1, x0:x1]
    # multiplicar escurece sobreposições de hemácias, como na luz transmitida
    cobre = alvo * (1 - a) + rgb
    if multiplica:
        cobre = cobre * 0.5 + alvo * (1 - a + rgb / c.FUNDO) * 0.5
    alvo[:] = cobre
    limiar = rec.a.max() / 2  # relativo: vale também para células translúcidas
    visivel = rec.a[fatia] > limiar
    if visivel.sum() <= 0.3 * (rec.a > limiar).sum():
        return None
    ys, xs = np.nonzero(visivel)
    return [int(x0 + xs.min()), int(y0 + ys.min()), int(x0 + xs.max() + 1), int(y0 + ys.max() + 1)]


def _desfoca(a, raio):
    im = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(raio))
    return np.asarray(im, np.float32)


def _microscopio(tela, esc, rng, artefatos=1):
    """O que separa um desenho de uma fotomicrografia: óptica, filme de plasma, corante e sensor."""
    H, W = tela.shape[:2]
    # quanto de célula há em cada pixel (pela distância até a cor do fundo)
    celula = np.clip(np.abs(tela - c.FUNDO).sum(-1) / 90, 0, 1)
    halo = np.clip(_desfoca(celula * 255, 0.45 * esc) / 255 - celula, 0, 1) * (1 - celula)
    tela = tela + halo[..., None] * 17  # franja clara de refração na borda
    tela += (c.ruido(H, W, 2.2 * esc, rng) * 2.2 + c.ruido(H, W, 0.3 * esc, rng) * 2.0)[..., None]
    # precipitado de corante
    for _ in range(int(rng.integers(1, 5)) * artefatos):
        cx, cy = rng.uniform(0, W), rng.uniform(0, H)
        for x, y in rng.normal((cx, cy), 0.8 * esc, (int(rng.integers(2, 14)), 2)):
            r = rng.uniform(0.06, 0.2) * esc
            x0, x1 = max(0, int(x - r)), min(W, int(x + r) + 1)
            y0, y1 = max(0, int(y - r)), min(H, int(y + r) + 1)
            if x1 > x0 and y1 > y0:
                yy, xx = np.ogrid[y0:y1, x0:x1]
                ponto = ((xx - x) ** 2 + (yy - y) ** 2 <= r * r)[..., None] * 0.75
                tela[y0:y1, x0:x1] += ((95, 55, 115) - tela[y0:y1, x0:x1]) * ponto
    # foco: resolução da luz no centro, um pouco pior nas bordas do campo
    nitida, borrada = _desfoca(tela, 0.09 * esc), _desfoca(tela, 0.22 * esc)
    yy, xx = np.ogrid[-1 : 1 : H * 1j, -1 : 1 : W * 1j]
    r2 = ((xx**2 + yy**2) / 2).astype(np.float32)
    peso = np.clip(r2 * 1.1 - 0.15 + c.ruido(H, W, 40 * esc, rng) * 0.2, 0, 1)[..., None]
    out = nitida + (borrada - nitida) * peso
    out += (out - _desfoca(out, 0.5 * esc)) * 0.25  # contraste local
    # aberração cromática lateral: vermelho e azul em escalas ligeiramente diferentes
    canais = [Image.fromarray(np.clip(out[..., k], 0, 255).astype(np.uint8)) for k in range(3)]
    for k, f in ((0, 0.998), (1, 0.999)):
        dx, dy = W * (1 - f) / 2, H * (1 - f) / 2
        canais[k] = canais[k].resize((W, H), Image.BICUBIC, box=(dx, dy, W - dx, H - dy))
    out = np.stack([np.asarray(im, np.float32) for im in canais], -1)
    # lâmpada: vinheta de força variável, um pouco fora do centro; temperatura de cor e exposição variáveis
    lx, ly = rng.uniform(-0.25, 0.25, 2)
    queda = rng.uniform(0.09, 0.15) * ((xx - lx) ** 2 + (yy - ly) ** 2)[..., None] / 2
    out *= (1.03 - queda * (0.92, 1, 1.18)).astype(np.float32)  # bordas mais escuras e um pouco amareladas
    out *= (rng.uniform(0.98, 1.015, 3) * rng.uniform(0.97, 1.01)).astype(np.float32)
    # sensor: ruído de grão levemente correlacionado
    grao = rng.normal(128, 9, (H, W))
    grao = _desfoca(grao, 0.6) - 128
    out += (grao * 0.5 + rng.normal(0, 0.7, (H, W)))[..., None].astype(np.float32)
    out += rng.normal(0, 0.6, (H, W, 3)).astype(np.float32)
    for k in range(3):  # ruído de cor: grão fino do sensor e manchas largas e fracas do fundo
        out[..., k] += c.ruido(H, W, 2.5, rng) * 2.2 + c.ruido(H, W, 25 * esc, rng) * 1.6
    return np.clip(out, 0, 255).astype(np.uint8)


def gerar(
    codigo,
    perfis,
    largura=1600,
    altura=1000,
    seed=0,
    aumento="100x",
    densidade=1.0,
    coloracao="padrão",
    artefatos="normal",
):
    """Devolve (imagem PIL, anotações). Mesmos argumentos geram a mesma lâmina."""
    lmin, lmax, amin, amax = LIMITES
    if not (lmin <= largura <= lmax and amin <= altura <= amax):
        raise ValueError(f"Dimensões permitidas: largura {lmin}-{lmax}, altura {amin}-{amax}")
    dmin, dmax = LIMITES_DENSIDADE
    if not dmin <= densidade <= dmax:
        raise ValueError(f"Densidade permitida: {dmin} a {dmax}")
    p = perfis[codigo]["lamina"]
    p = {**p, "densidade": p["densidade"] * densidade}
    rng = np.random.default_rng(seed)
    esc = AUMENTOS[aumento]
    W, H = largura / esc, altura / esc
    # contagens do perfil são por campo de 100x em 1600x1000; escalam com a área
    area = (W * H) / (1600 * 1000 / AUMENTOS["100x"] ** 2)

    def conta(faixa):
        x = rng.integers(faixa[0], faixa[1] + 1) * area
        return int(x) + int(rng.random() < x % 1)

    tela = np.empty((altura, largura, 3), np.float32)
    tela[:] = c.FUNDO
    tela += c.ruido(altura, largura, 90, rng)[..., None] * 3
    celulas_ = []

    def anota(classe, caixa, inclusao=None):
        if caixa:
            item = {"classe": classe, "caixa": caixa}
            if inclusao:
                item["inclusao"] = inclusao
            celulas_.append(item)

    ocupados, leucos = [], []
    for tipo in _sorteia(rng, p["leucocitos"], conta(p["n_leucocitos"])):
        d = rng.uniform(*c.LEUCOCITOS[tipo])
        pos = _livre(rng, W, H, d / 2 + 0.4, ocupados)
        if pos:
            leucos.append((tipo, d, pos))
    parasitas = [pos for pos in (_livre(rng, W, H, 8, ocupados) for _ in range(conta(p["tripanossomas"]))) if pos]
    bloqueios = list(ocupados[: len(leucos)]) + [(x, y, 5) for x, y in parasitas]

    # hemácias
    pts = _posicoes_hemacias(rng, W, H, p, bloqueios)
    if p["arranjo"]:
        pts = _agrupa(rng, W, H, p, pts)
    tipos = _sorteia(rng, p["hemacias"], len(pts))
    infectadas = {}
    livres = rng.permutation(len(pts))
    for nome, fracao in p["inclusoes"].items():
        dentro = [
            i
            for i in livres
            if tipos[i] in ("normal", "policromatica")
            and i not in infectadas
            and 0 < pts[i][0] < W
            and 0 < pts[i][1] < H
        ]
        for i in dentro[: max(1, round(fracao * len(pts)))]:
            infectadas[i] = nome
    diam = np.maximum(4.0, rng.normal(p["diametro"], p["diametro"] * p["cv"], len(pts)))
    arraste = rng.uniform(0, 3.14)
    for i, ((x, y), tipo) in enumerate(zip(pts, tipos)):
        d, vizinhos = diam[i], ()
        if not p["arranjo"]:
            dist = np.hypot(pts[:, 0] - x, pts[:, 1] - y)
            # só o contato achata; sobreposição de verdade fica inteira
            vizinhos = pts[(dist > (d + diam) * 0.44) & (dist < (d + diam) / 2)]
        rec = c.hemacia(tipo, x, y, d, esc, rng, p["palidez"], vizinhos, arraste)
        if i in infectadas:
            c.inclui(rec, infectadas[i], d, rng)
        c.desfoca(rec, abs(rng.normal(0, 0.07)) + 0.03)
        anota(f"hemacia_{tipo}", _aplica(tela, rec, True), infectadas.get(i))

    # plaquetas (nos espaços, mas podem encostar nas hemácias)
    pos, no_grumo = None, 0
    for _ in range(conta(p["plaquetas"])):
        anterior = pos
        # entre vários lugares, o mais longe das hemácias; poucas (3%) pousam em cima de uma
        pos, longe = None, -1
        for _ in range(1 if rng.random() < 0.03 else 25):
            tentativa = _livre(rng, W, H, 2.0, ocupados)
            if not tentativa:
                break
            ocupados.pop()
            dist = min(np.hypot(*(pts - tentativa).T).min(), p["diametro"] * 0.75)
            if dist > longe:
                pos, longe = tentativa, dist
        d = p["plaqueta_um"] * np.clip(np.exp(rng.normal(-0.03, 0.26)), 0.55, 1.7)
        if rng.random() < 0.02:
            d *= 1.7  # plaqueta gigante ocasional
        if not no_grumo and rng.random() < 0.12:
            no_grumo = int(rng.integers(1, 4))  # quantas ainda se juntam a esta: grumos de 2 a 4
        elif anterior and no_grumo:
            no_grumo -= 1
            ang = rng.uniform(0, 6.283)
            pos = anterior[0] + d * 0.85 * np.cos(ang), anterior[1] + d * 0.85 * np.sin(ang)
        if pos:
            ocupados.append((*pos, 2.0))
            # multiplica: sobre a hemácia, a cor dela atravessa a plaqueta
            anota("plaqueta", _aplica(tela, c.plaqueta(*pos, d, esc, rng), True))
    for _ in range(conta(p["agregados"])):
        pos = _livre(rng, W, H, 6.0, ocupados)
        for _ in range(int(rng.integers(7, 18)) if pos else 0):
            x, y = rng.normal(pos, 2.0)
            anota("plaqueta_agregada", _aplica(tela, c.plaqueta(x, y, rng.uniform(1.8, 3.2), esc, rng), True))

    # células rompidas pelo esfregaço: raras (cerca de um campo em sete, em cada tipo)
    for tipo in ("sombra_nuclear", "hemacia_rompida"):
        for _ in range(int(rng.poisson(0.15 * area * ARTEFATOS[artefatos]))):
            pos = _livre(rng, W, H, 3.5, ocupados)
            if pos and tipo == "sombra_nuclear":
                rec = c.sombra_nuclear(*pos, esc, rng, arraste)
            elif pos:
                rec = c.desfoca(c.hemacia("normal", *pos, p["diametro"] * 1.15, esc, rng, 0.7), 0.15)
                rec.rgb *= 0.3  # perdeu a hemoglobina: só a sombra da membrana
                rec.a *= 0.3
            if pos:
                anota(f"artefato_{tipo}", _aplica(tela, rec, True))

    for tipo, d, pos in leucos:
        anota(f"leucocito_{tipo}", _aplica(tela, c.leucocito(tipo, *pos, d, esc, rng), False))
    for pos in parasitas:
        anota("parasita_trypanosoma", _aplica(tela, c.tripanossoma(*pos, esc, rng), False))

    if coloracao != "padrão":
        tela = c.FUNDO * (np.clip(tela, 1, None) / c.FUNDO) ** np.array(COLORACOES[coloracao], np.float32)
    img = Image.fromarray(_microscopio(tela, esc, rng, ARTEFATOS[artefatos]))

    contagem, inclusoes = {}, {}
    for item in celulas_:
        contagem[item["classe"]] = contagem.get(item["classe"], 0) + 1
        if "inclusao" in item:
            inclusoes[item["inclusao"]] = inclusoes.get(item["inclusao"], 0) + 1
    anotacoes = {
        "doenca": codigo,
        "seed": seed,
        "aumento": aumento,
        "pixels_por_um": esc,
        "largura": largura,
        "altura": altura,
        "densidade": densidade,
        "coloracao": coloracao,
        "artefatos": artefatos,
        "sintetica": True,
        "desenvolvedor": "Evandro Santos",
        "finalidade": "acadêmica",
        "contagem": contagem,
        "inclusoes": inclusoes,
        "celulas": celulas_,
    }
    return img, anotacoes


def nome_arquivo(codigo, seed, com_condicao=True):
    return f"{codigo if com_condicao else 'lamina'}_{seed}"


def salvar(pasta, codigo, perfis, anotar=True, com_condicao=True, **kw):
    """Gera e grava <condição ou "lamina">_<seed>.jpg (+ .json de anotações). Devolve (caminho, anotações)."""
    img, notas = gerar(codigo, perfis, **kw)
    os.makedirs(pasta, exist_ok=True)
    base = os.path.join(pasta, nome_arquivo(codigo, notas["seed"], com_condicao))
    img.save(base + ".jpg", quality=94)
    if anotar:
        with open(base + ".json", "w", encoding="utf-8") as f:
            json.dump(notas, f, ensure_ascii=False, separators=(",", ":"))
    return base + ".jpg", notas
