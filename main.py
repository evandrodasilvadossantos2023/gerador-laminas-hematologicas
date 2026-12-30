# Gerador de Lâminas Hematológicas Sintéticas
# Desenvolvido por Evandro Santos para fins acadêmicos (curso de Hematologia).
"""Gerador de lâminas hematológicas sintéticas.

python main.py                                   abre a interface
python main.py --doenca malaria --qtd 10         gera pela linha de comando
python main.py --doenca todas --saida dataset    uma de cada doença
python main.py --listar
"""

import argparse
import random
import sys

from laminas import CREDITO, lamina


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if not argv or argv == ["--selftest"]:  # o autoteste abre a janela e fecha
        from laminas import gui

        gui.abrir(teste=bool(argv))
        return
    ap = argparse.ArgumentParser(description="Lâminas hematológicas sintéticas", epilog=CREDITO)
    ap.add_argument("--doenca", default="normal", help="código da doença ou 'todas'")
    ap.add_argument("--qtd", type=int, default=1)
    ap.add_argument("--seed", type=int, help="seed inicial (vazio = aleatória)")
    ap.add_argument("--saida", default="saida")
    ap.add_argument("--aumento", choices=list(lamina.AUMENTOS), default="100x")
    ap.add_argument("--largura", type=int, default=1600)
    ap.add_argument("--altura", type=int, default=1000)
    ap.add_argument("--densidade", type=float, default=1.0, help="multiplica a densidade de hemácias (0.5 a 1.4)")
    ap.add_argument("--coloracao", choices=list(lamina.COLORACOES), default="padrão")
    ap.add_argument("--artefatos", choices=list(lamina.ARTEFATOS), default="normal")
    ap.add_argument("--sem-anotacoes", action="store_true")
    ap.add_argument("--listar", action="store_true", help="lista as doenças e sai")
    a = ap.parse_args(argv)

    perfis = lamina.carregar_perfis()
    if a.listar:
        for cod, p in perfis.items():
            print(f"{cod:24} {p['label']}")
        return
    if a.doenca != "todas" and a.doenca not in perfis:
        ap.error(f"doença desconhecida: {a.doenca} (veja --listar)")
    if a.qtd < 1 or (a.seed is not None and a.seed < 0):
        ap.error("--qtd deve ser >= 1 e --seed >= 0")
    seed = random.randrange(10**8) if a.seed is None else a.seed
    for cod in perfis if a.doenca == "todas" else [a.doenca]:
        for i in range(a.qtd):
            try:
                print(
                    lamina.salvar(
                        a.saida,
                        cod,
                        perfis,
                        anotar=not a.sem_anotacoes,
                        seed=seed + i,
                        largura=a.largura,
                        altura=a.altura,
                        aumento=a.aumento,
                        densidade=a.densidade,
                        coloracao=a.coloracao,
                        artefatos=a.artefatos,
                    )[0]
                )
            except ValueError as erro:
                ap.error(str(erro))


if __name__ == "__main__":
    main()
