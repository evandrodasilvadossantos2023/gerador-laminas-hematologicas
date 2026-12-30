# Gerador de Lâminas Hematológicas Sintéticas
# Desenvolvido por Evandro Santos para fins acadêmicos (curso de Hematologia).
"""Gera o executável do sistema em que está rodando: Windows, Linux ou macOS. O resultado vai para executaveis/.

pip install -r requirements.txt pyinstaller
python construir.py
"""

import os
import platform
import shutil
import subprocess
import sys

import PyInstaller.__main__

AQUI = os.path.dirname(os.path.abspath(__file__))
SAIDA = os.path.join(AQUI, "executaveis")
NOME = {"win32": "GeradorLaminas-Windows", "darwin": "GeradorLaminas"}.get(sys.platform, "GeradorLaminas-Linux")
MAC = sys.platform == "darwin"

if __name__ == "__main__":
    origem = os.path.join(AQUI, "laminas")
    dados = [
        f"--add-data={os.path.join(origem, item)}{os.pathsep}{destino}"
        for item, destino in (("doencas.json", "laminas"), ("estilo.qss", "laminas"), ("icones", "laminas/icones"))
    ]
    PyInstaller.__main__.run(
        [
            os.path.join(AQUI, "main.py"),
            "--noconfirm",
            "--clean",
            "--windowed",
            "--name",
            NOME,
            "--onedir" if MAC else "--onefile",
            *dados,
            "--icon",
            os.path.join(origem, "icones", "programa.png"),
            "--hidden-import=PySide6.QtSvg",  # os ícones são SVG
            "--exclude-module=tkinter",
            "--distpath",
            SAIDA,
            "--workpath",
            os.path.join(AQUI, "build"),
            "--specpath",
            os.path.join(AQUI, "build"),
        ]
    )
    if MAC:  # o .app é uma pasta: vai compactado, e o ditto preserva permissões e atalhos
        subprocess.run(
            ["ditto", "-c", "-k", "--keepParent", f"{NOME}.app", f"GeradorLaminas-macOS-{platform.machine()}.zip"],
            cwd=SAIDA,
            check=True,
        )
        shutil.rmtree(os.path.join(SAIDA, NOME))
        shutil.rmtree(os.path.join(SAIDA, f"{NOME}.app"))
