# Gerador de Lâminas Hematológicas Sintéticas
# Desenvolvido por Evandro Santos para fins acadêmicos (curso de Hematologia).
"""Verificações automáticas: python -m unittest"""

import json
import os
import tempfile
import unittest

import numpy as np

import main
from laminas import lamina

PERFIS = lamina.carregar_perfis()
PEQUENA = dict(largura=800, altura=500)


class Testes(unittest.TestCase):
    def test_todas_as_doencas_geram(self):
        for cod in PERFIS:
            with self.subTest(cod):
                img, notas = lamina.gerar(cod, PERFIS, seed=3, **PEQUENA)
                self.assertEqual(img.size, (800, 500))
                for cel in notas["celulas"]:
                    x0, y0, x1, y1 = cel["caixa"]
                    self.assertTrue(0 <= x0 < x1 <= 800 and 0 <= y0 < y1 <= 500)

    def test_mesma_seed_mesma_lamina(self):
        a, na = lamina.gerar("malaria", PERFIS, seed=11, **PEQUENA)
        b, nb = lamina.gerar("malaria", PERFIS, seed=11, **PEQUENA)
        self.assertTrue(np.array_equal(np.asarray(a), np.asarray(b)))
        self.assertEqual(na, nb)

    def test_achado_caracteristico_presente(self):
        """Cada doença precisa mostrar o que a define."""
        esperado = {
            "anemia_falciforme": "hemacia_drepanocito",
            "esferocitose": "hemacia_esferocito",
            "eliptocitose": "hemacia_eliptocito",
            "microangiopatia": "hemacia_esquizocito",
            "uremia": "hemacia_equinocito",
            "leucemia_aguda": "leucocito_blasto",
            "eosinofilia": "leucocito_eosinofilo",
            "basofilia": "leucocito_basofilo",
            "mielodisplasia": "leucocito_pseudo_pelger",
            "chagas": "parasita_trypanosoma",
            "trombocitose": "plaqueta_agregada",
            "anemia_megaloblastica": "leucocito_hipersegmentado",
        }
        for cod, classe in esperado.items():
            with self.subTest(cod):
                self.assertIn(classe, lamina.gerar(cod, PERFIS, seed=1)[1]["contagem"])
        for cod in ("malaria", "babesiose", "pos_esplenectomia"):
            with self.subTest(cod):
                celulas = lamina.gerar(cod, PERFIS, seed=1)[1]["celulas"]
                self.assertTrue(any("inclusao" in c for c in celulas))

    def test_quantidades_seguem_o_perfil(self):
        def media(cod, prefixo):
            return np.mean(
                [
                    sum(v for k, v in lamina.gerar(cod, PERFIS, seed=s)[1]["contagem"].items() if k.startswith(prefixo))
                    for s in range(3)
                ]
            )

        self.assertLess(media("trombocitopenia", "plaqueta"), media("normal", "plaqueta"))
        self.assertGreater(media("trombocitose", "plaqueta"), 2 * media("normal", "plaqueta"))
        self.assertGreater(media("neutrofilia", "leucocito"), media("normal", "leucocito"))

    def test_perfil_invalido_e_recusado(self):
        dados = {
            "diseases": [
                {
                    "code": "normal",
                    "lamina": json.load(open(lamina.CAMINHO_PERFIS, encoding="utf-8"))["diseases"][0]["lamina"],
                },
                {"code": "x", "lamina": {"hemacias": {"quadrada": 1}}},
            ]
        }
        with tempfile.TemporaryDirectory() as pasta:
            caminho = os.path.join(pasta, "p.json")
            with open(caminho, "w", encoding="utf-8") as f:
                json.dump(dados, f)
            with self.assertRaises(ValueError):
                lamina.carregar_perfis(caminho)

    def test_parte_das_hemacias_se_sobrepoe(self):
        p, fracoes = PERFIS["normal"]["lamina"], []
        for s in range(8):
            pts = lamina._posicoes_hemacias(np.random.default_rng(s), 145, 91, p, [])
            dist = np.hypot(*(pts[:, None] - pts[None]).transpose(2, 0, 1)) + np.eye(len(pts)) * 99
            fracoes.append((dist.min(1) < 0.88 * p["diametro"]).mean())
        self.assertTrue(0.12 < np.mean(fracoes) < 0.3, np.mean(fracoes))

    def test_celulas_rompidas_seguem_a_opcao(self):
        def total(opcao):
            return sum(
                v
                for s in range(6)
                for k, v in lamina.gerar("normal", PERFIS, seed=s, artefatos=opcao)[1]["contagem"].items()
                if k.startswith("artefato_")
            )

        self.assertEqual(total("nenhum"), 0)
        self.assertGreater(total("muitos"), 2)

    def test_nenhum_recorte_clareia_o_fundo(self):
        for seed in range(3):
            img = np.asarray(lamina.gerar("normal", PERFIS, seed=seed, artefatos="muitos")[0])
            self.assertLess((img.min(-1) >= 253).mean(), 0.01)

    def test_opcoes_avancadas(self):
        def gera(**kw):
            img, notas = lamina.gerar("normal", PERFIS, seed=2, **PEQUENA, **kw)
            return np.asarray(img, float), sum(v for k, v in notas["contagem"].items() if k.startswith("hemacia"))

        padrao, n = gera()
        self.assertLess(gera(densidade=0.5)[1], n)
        self.assertGreater(gera(densidade=1.4)[1], n)
        self.assertGreater(gera(coloracao="clara")[0].mean(), padrao.mean())
        self.assertLess(gera(coloracao="intensa")[0].mean(), padrao.mean())
        self.assertFalse(np.array_equal(gera(artefatos="nenhum")[0], padrao))
        with self.assertRaises(ValueError):
            gera(densidade=9)

    def test_dimensoes_fora_do_limite(self):
        with self.assertRaises(ValueError):
            lamina.gerar("normal", PERFIS, largura=100, altura=100)

    def test_linha_de_comando_grava_imagem_e_anotacao(self):
        with tempfile.TemporaryDirectory() as pasta:
            main.main(["--doenca", "normal", "--seed", "5", "--saida", pasta, "--largura", "800", "--altura", "500"])
            self.assertEqual(sorted(os.listdir(pasta)), ["normal_5.jpg", "normal_5.json"])


if __name__ == "__main__":
    unittest.main()
