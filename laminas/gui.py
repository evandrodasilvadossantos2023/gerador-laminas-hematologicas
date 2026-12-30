# Gerador de Lâminas Hematológicas Sintéticas
# Desenvolvido por Evandro Santos para fins acadêmicos (curso de Hematologia).
"""Interface gráfica (PySide6). A geração roda em segundo plano."""

import json
import os
import random
import shutil
import sys
from collections import Counter
from datetime import datetime

from PySide6.QtCore import (
    QDir,
    QFileSystemWatcher,
    QPoint,
    QSettings,
    QSignalBlocker,
    QSize,
    QStandardPaths,
    Qt,
    QThread,
    QTimer,
    QUrl,
    Signal,
)
from PySide6.QtGui import (
    QActionGroup,
    QDesktopServices,
    QIcon,
    QImageReader,
    QKeySequence,
    QPainter,
    QPixmap,
    QShortcut,
)
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QListView,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSlider,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from . import CREDITO, __version__, lamina
from .visor import Escala, Visor, desenha_escala

AQUI = os.path.dirname(os.path.abspath(__file__))
TITULO = "Gerador de Lâminas Hematológicas Sintéticas"
AUMENTOS = {
    "100x": ("100x (Imersão em óleo)", "Aumento total de 1000x com ocular de 10x"),
    "40x": ("40x (A seco)", "Aumento total de 400x com ocular de 10x"),
}
ZOOMS = ("Ajustar", "25%", "50%", "75%", "100%", "150%", "200%", "400%")
MAX_HISTORICO = 500
IMAGENS = (".jpg", ".jpeg", ".png")
GRUPOS = {
    "hemacia_": "Hemácias",
    "leucocito_": "Leucócitos",
    "plaqueta": "Plaquetas",
    "parasita_": "Parasitas",
    "artefato_": "Artefatos",
}
NOMES = {
    "hemacia_normal": "Normais",
    "hemacia_esferocito": "Esferócitos",
    "hemacia_eliptocito": "Eliptócitos",
    "hemacia_ovalocito": "Ovalócitos",
    "hemacia_drepanocito": "Drepanócitos (foice)",
    "hemacia_codocito": "Codócitos (em alvo)",
    "hemacia_estomatocito": "Estomatócitos",
    "hemacia_dacriocito": "Dacriócitos (em lágrima)",
    "hemacia_esquizocito": "Esquizócitos",
    "hemacia_equinocito": "Equinócitos (crenadas)",
    "hemacia_acantocito": "Acantócitos",
    "hemacia_mordida": "Células mordidas",
    "hemacia_bolha": "Células em bolha",
    "hemacia_policromatica": "Policromáticas",
    "hemacia_densa": "Densas",
    "leucocito_neutrofilo": "Neutrófilos segmentados",
    "leucocito_bastonete": "Bastonetes",
    "leucocito_hipersegmentado": "Neutrófilos hipersegmentados",
    "leucocito_toxico": "Neutrófilos tóxicos",
    "leucocito_pseudo_pelger": "Neutrófilos pseudo-Pelger",
    "leucocito_eosinofilo": "Eosinófilos",
    "leucocito_basofilo": "Basófilos",
    "leucocito_linfocito": "Linfócitos",
    "leucocito_linfocito_reativo": "Linfócitos reativos",
    "leucocito_monocito": "Monócitos",
    "leucocito_blasto": "Blastos",
    "plaqueta": "Isoladas",
    "plaqueta_agregada": "Em agregados",
    "parasita_trypanosoma": "Trypanosoma",
    "howell_jolly": "Corpúsculos de Howell-Jolly",
    "pontilhado": "Pontilhado basófilo",
    "plasmodium_anel": "Plasmodium (anel)",
    "plasmodium_trofozoito": "Plasmodium (trofozoíto)",
    "plasmodium_gametocito": "Plasmodium (gametócito)",
    "babesia": "Babesia",
    "artefato_sombra_nuclear": "Sombras nucleares (células rompidas)",
    "artefato_hemacia_rompida": "Hemácias rompidas",
}


def mesmo_arquivo(a, b):
    return os.path.normcase(os.path.normpath(a)) == os.path.normcase(os.path.normpath(b))


def icone(nome):
    return QIcon(f"icones:{nome}.svg")


def rotulo(texto="", nome=None, quebra=False):
    r = QLabel(texto)
    if nome:
        r.setObjectName(nome)
    r.setWordWrap(quebra)
    return r


def botao(texto, imagem, acao, dica=None, nome=None):
    b = QPushButton(icone(imagem), texto and f" {texto}") if imagem else QPushButton(texto)
    b.clicked.connect(lambda: acao())
    b.setCursor(Qt.CursorShape.PointingHandCursor)
    if dica:
        b.setToolTip(dica)
        b.setAccessibleName(dica)
    if nome:
        b.setObjectName(nome)
    return b


def linha(*itens, espaco=8):
    """Layout horizontal; None vira espaço flexível."""
    h = QHBoxLayout()
    h.setSpacing(espaco)
    for i in itens:
        if i is None:
            h.addStretch(1)
        else:
            h.addWidget(i)
    return h


def linhas_estatistica(registros):
    """[(grupo, célula, contagem, % do grupo)] somando os registros. Inclusões: % das hemácias."""
    soma, inclusoes = Counter(), Counter()
    for r in registros:
        soma.update(r["contagem"])
        inclusoes.update(r["inclusoes"])
    saida, hemacias = [], 0
    for prefixo, grupo in GRUPOS.items():
        itens = [(k, v) for k, v in soma.most_common() if k.startswith(prefixo)]
        total = sum(v for _, v in itens)
        hemacias = hemacias or total
        saida += [(grupo, NOMES.get(k, k), v, 100 * v / total) for k, v in itens]
    saida += [("Inclusões", NOMES.get(k, k), v, 100 * v / max(1, hemacias)) for k, v in inclusoes.most_common()]
    return saida


class Trabalho(QThread):
    pronta = Signal(object)  # registro da lâmina
    erro = Signal(str)

    def __init__(self, perfis, codigo, qtd, pasta, opcoes, com_condicao):
        super().__init__()
        self.perfis, self.codigo, self.qtd, self.pasta, self.opcoes = perfis, codigo, qtd, pasta, opcoes
        self.com_condicao = com_condicao

    def run(self):
        try:
            seed = random.randrange(10**8)
            for i in range(self.qtd):
                if self.isInterruptionRequested():
                    break
                cod = self.codigo or random.choice(list(self.perfis))
                caminho, notas = lamina.salvar(
                    self.pasta,
                    cod,
                    self.perfis,
                    anotar=False,
                    com_condicao=self.com_condicao,
                    seed=seed + i,
                    **self.opcoes,
                )
                self.pronta.emit(
                    {
                        "caminho": caminho,
                        "codigo": cod,
                        "opcoes": self.opcoes,
                        "seed": seed + i,
                        "px_um": notas["pixels_por_um"],
                        "contagem": notas["contagem"],
                        "inclusoes": notas["inclusoes"],
                        "data": datetime.now().strftime("%d/%m/%Y %H:%M"),
                    }
                )
        except Exception as erro:  # mostrado ao usuário pela janela
            self.erro.emit(str(erro))


class Janela(QMainWindow):
    def __init__(self, perfis, dados):
        """`dados`: pasta onde ficam as preferências e o histórico."""
        super().__init__()
        self.perfis, self.trabalho, self.atual, self.falhou = perfis, None, None, False
        os.makedirs(dados, exist_ok=True)
        self.arquivo_historico = os.path.join(dados, "historico.jsonl")
        self.preferencias = QSettings(os.path.join(dados, "preferencias.ini"), QSettings.Format.IniFormat)
        self.registros = self._le_historico()
        self.setWindowTitle(f"{TITULO} — Evandro Santos")
        self.setWindowIcon(icone("programa"))
        self.setMinimumSize(900, 540)
        self.resize(1274, 800)

        fundo = QWidget(objectName="fundo")
        corpo = QHBoxLayout(fundo)
        corpo.setContentsMargins(0, 0, 0, 0)
        corpo.setSpacing(0)
        corpo.addWidget(self._lateral())
        self.abas = QTabWidget()
        self.abas.setIconSize(QSize(17, 17))
        self.abas.addTab(self._aba_visualizacao(), icone("olho"), "Visualização Atual")
        self.abas.addTab(self._aba_historico(), icone("historico"), "Histórico de Lâminas")
        self.abas.addTab(self._aba_estatisticas(), icone("grafico"), "Estatísticas")
        self.abas.currentChanged.connect(lambda _: self.atualiza_estatisticas())
        direita = QVBoxLayout()
        direita.setContentsMargins(14, 14, 14, 14)
        direita.addWidget(self.abas)
        corpo.addLayout(direita, 1)
        self.setCentralWidget(fundo)

        self.ultima = rotulo("Nenhuma lâmina salva nesta sessão.")
        self.ultima.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.statusBar().setSizeGripEnabled(False)
        self.statusBar().addWidget(self.ultima, 1)
        self.statusBar().addPermanentWidget(rotulo(f"{CREDITO.rstrip('.')} | v{__version__}"))
        self._menus()
        self.descreve()
        self.descreve_aumento()

        for r in self.registros:
            self._poe_na_tabela(r)
        # a lista de arquivos acompanha a pasta: por aviso do sistema, ao trocar a pasta e ao voltar para o programa
        self.vigia = QFileSystemWatcher(self)
        self.espera_pasta = QTimer(self, singleShot=True, interval=300)
        self.espera_pasta.timeout.connect(self.sincroniza)
        self.vigia.directoryChanged.connect(lambda _: self.espera_pasta.start())
        self.pasta.textChanged.connect(lambda _: self.espera_pasta.start())
        QApplication.instance().applicationStateChanged.connect(lambda _: self.espera_pasta.start())
        self.sincroniza()
        self._habilita()
        if self.registros:
            self.exibe(self.registros[-1])

    # ---------- montagem ----------

    def _lateral(self):
        self.doenca = QComboBox()
        for cod, perfil in self.perfis.items():
            self.doenca.addItem(perfil["label"], cod)
        self.doenca.addItem("Aleatória", None)
        self.doenca.setCurrentIndex(self.doenca.findData("normal"))
        self.descricao = rotulo(nome="etiqueta", quebra=True)
        self.doenca.currentIndexChanged.connect(self.descreve)

        self.aumento = QComboBox()
        for cod in lamina.AUMENTOS:
            self.aumento.addItem(AUMENTOS[cod][0], cod)
        self.dica_aumento = rotulo(nome="dica", quebra=True)
        self.aumento.currentIndexChanged.connect(self.descreve_aumento)

        lmin, lmax, amin, amax = lamina.LIMITES
        self.largura, self.altura = self._numero(lmin, lmax, 1600), self._numero(amin, amax, 1000)
        for caixa in (self.largura, self.altura):
            caixa.setButtonSymbols(QSpinBox.ButtonSymbols.NoButtons)
        self.elo = QPushButton(icone("elo_solto"), "", objectName="liso", checkable=True)
        self.elo.setToolTip("Manter a proporção entre largura e altura")
        self.elo.setAccessibleName("Manter a proporção entre largura e altura")
        self.elo.toggled.connect(self._trava)
        self.largura.valueChanged.connect(lambda v: self._proporcao(self.altura, v / self.razao))
        self.altura.valueChanged.connect(lambda v: self._proporcao(self.largura, v * self.razao))
        self.razao = 1.6
        medidas = QGridLayout()
        medidas.setVerticalSpacing(4)
        medidas.addWidget(rotulo("Largura (px)", "dica"), 0, 0)
        medidas.addWidget(rotulo("Altura (px)", "dica"), 0, 2)
        medidas.addWidget(self.largura, 1, 0)
        medidas.addWidget(self.elo, 1, 1)
        medidas.addWidget(self.altura, 1, 2)
        medidas.setColumnStretch(0, 1)
        medidas.setColumnStretch(2, 1)
        prontas = linha(
            *(
                botao(f"{l}×{a}", None, lambda l=l, a=a: self.define_medidas(l, a), nome="pequeno")
                for l, a in ((1600, 1000), (1920, 1080))
            ),
            None,
        )

        self.quantidade = self._numero(1, 10000, 1)
        self.quantidade.setFixedWidth(130)

        area = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DesktopLocation)
        padrao = os.path.join(area, "Laminas_Hematologicas")
        self.pasta = QLineEdit(QDir.toNativeSeparators(self.preferencias.value("pasta", padrao, str)))
        self.pasta.setCursorPosition(0)
        self.com_condicao = QCheckBox("Nome da condição no arquivo")
        self.com_condicao.setToolTip("Vale para as lâminas geradas e para as exportações.")
        self.exemplo_nome = rotulo(nome="dica")
        self.com_condicao.toggled.connect(self.descreve_nome)
        self.doenca.currentIndexChanged.connect(self.descreve_nome)
        self.com_condicao.setChecked(self.preferencias.value("nome_da_condicao", True, bool))
        self.descreve_nome()

        self.densidade = QSlider(Qt.Orientation.Horizontal)
        self.densidade.setRange(*(round(v * 100) for v in lamina.LIMITES_DENSIDADE))
        self.densidade.setPageStep(10)
        self.rotulo_densidade = rotulo(nome="dica")
        self.densidade.valueChanged.connect(lambda v: self.rotulo_densidade.setText(f"Densidade de hemácias: {v}%"))
        self.densidade.setValue(100)
        self.coloracao, self.artefatos = QComboBox(), QComboBox()
        for caixa, nomes in ((self.coloracao, lamina.COLORACOES), (self.artefatos, lamina.ARTEFATOS)):
            for nome in nomes:
                caixa.addItem(nome.capitalize(), nome)
        self.artefatos.setCurrentIndex(self.artefatos.findData("normal"))
        self.avancado = QWidget()
        opcoes = QVBoxLayout(self.avancado)
        opcoes.setContentsMargins(0, 0, 0, 0)
        for w in (
            self.rotulo_densidade,
            self.densidade,
            rotulo("Coloração", "dica"),
            self.coloracao,
            rotulo("Artefatos (corante e células rompidas)", "dica"),
            self.artefatos,
        ):
            opcoes.addWidget(w)
        self.avancado.hide()
        self.abre_avancado = botao(
            "Avançado (Densidade, Coloração, Artefatos)", "baixo", self.alterna_avancado, nome="avancado"
        )

        formulario = QWidget(objectName="formulario")
        f = QVBoxLayout(formulario)
        f.setContentsMargins(16, 12, 16, 12)
        f.setSpacing(7)
        for w in (self.doenca, self.aumento, self.coloracao, self.artefatos, self.abre_avancado):
            w.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)  # não alarga o painel
        for w in (self.largura, self.altura):
            w.setMinimumWidth(60)
        for item in (
            rotulo("Doença / Condição", "secao"),
            self.doenca,
            self.descricao,
            6,
            rotulo("Aumento", "secao"),
            self.aumento,
            self.dica_aumento,
            6,
            rotulo("Dimensões", "secao"),
            medidas,
            prontas,
            6,
            rotulo("Quantidade", "secao"),
            self.quantidade,
            6,
            rotulo("Destino", "secao"),
            rotulo("Pasta de saída", "dica"),
            self.pasta,
            linha(botao("Escolher pasta…", "pasta", self.escolhe), None),
            self.com_condicao,
            self.exemplo_nome,
            4,
            self.abre_avancado,
            self.avancado,
        ):
            if isinstance(item, int):
                f.addSpacing(item)
            elif isinstance(item, QWidget):
                f.addWidget(item)
            else:
                f.addLayout(item)
        f.addStretch(1)
        self.rolagem = QScrollArea(widgetResizable=True)
        self.rolagem.setWidget(formulario)
        self.rolagem.setFrameShape(QFrame.Shape.NoFrame)
        self.rolagem.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        self.gerar = botao("GERAR LÂMINA", "brilho", self.alterna, nome="gerar")
        self.gerar.setIconSize(QSize(20, 20))
        self.barra = QProgressBar(textVisible=False)
        self.situacao, self.detalhe = rotulo(), rotulo(nome="dica", quebra=True)
        self.estado("Pronto", "Pronto para gerar nova lâmina.")
        rodape = QVBoxLayout()
        rodape.setContentsMargins(16, 12, 16, 12)
        rodape.setSpacing(8)
        for w in (self.gerar, self.situacao, self.barra, self.detalhe):
            rodape.addWidget(w)

        simbolo = QLabel()
        simbolo.setPixmap(icone("microscopio").pixmap(20, 20))
        topo = linha(simbolo, rotulo("CONFIGURAÇÕES DA LÂMINA", "titulo"), None)
        topo.setContentsMargins(16, 14, 16, 14)
        lateral = QFrame(objectName="lateral")
        lateral.setFixedWidth(324)
        v = QVBoxLayout(lateral)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(0)
        v.addLayout(topo)
        v.addWidget(QFrame(objectName="divisoria"))
        v.addWidget(self.rolagem, 1)
        v.addWidget(QFrame(objectName="divisoria"))
        v.addLayout(rodape)
        return lateral

    def _aba_visualizacao(self):
        self.titulo, self.selo = rotulo("Última Lâmina Gerada", "titulo"), rotulo(nome="etiqueta")
        self.subtitulo = rotulo("Escolha a condição e clique em Gerar Lâmina.", "dica")
        self.subtitulo.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.b_salvar = botao("Salvar Lâmina", "salvar", self.salva_copia, "Salvar uma cópia em JPG (Ctrl+S)")
        self.b_png = botao("Exportar PNG", "baixar", self.exporta_png, "Exportar em PNG (Ctrl+E)")
        self.b_variante = botao(
            "Nova Variante", "mais", self.nova_variante, "Gerar outra lâmina com as mesmas opções desta (Ctrl+N)"
        )
        textos = QVBoxLayout()
        textos.setSpacing(4)
        textos.addLayout(linha(self.titulo, self.selo, None))
        textos.addWidget(self.subtitulo)
        topo = linha()
        topo.addLayout(textos, 1)
        for b in (self.b_salvar, self.b_png, self.b_variante):
            topo.addWidget(b)

        self.visor, self.escala, self.zoom = Visor(), Escala(), QComboBox()
        self.zoom.setEditable(True)  # aceita um valor digitado
        self.zoom.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        self.zoom.addItems(ZOOMS)
        self.zoom.setFixedWidth(100)
        self.zoom.setAccessibleName("Zoom")
        self.zoom.activated.connect(lambda _: self.aplica_zoom())
        self.zoom.lineEdit().returnPressed.connect(self.aplica_zoom)
        self.visor.mudou.connect(self.mostra_zoom)
        lupa = QLabel()
        lupa.setPixmap(icone("lupa").pixmap(17, 17))
        self.b_ajusta = botao(
            "", "mover", self.visor.ajusta, "Centralizar e ajustar à janela (arraste a imagem para mover)"
        )
        self.b_vista = botao("", "baixar", self.salva_vista, "Salvar o trecho visível com a barra de escala")
        self.b_cheia = botao("Visualizar em tela cheia", "tela_cheia", self.tela_cheia, "Tela cheia (F11)")
        ferramentas = QFrame(objectName="ferramentas")
        barra = linha(lupa, rotulo("Zoom:"), self.zoom, self.b_ajusta, None, self.escala, self.b_vista, self.b_cheia)
        barra.setContentsMargins(10, 7, 10, 7)
        ferramentas.setLayout(barra)
        moldura = QFrame(objectName="moldura")
        m = QVBoxLayout(moldura)
        m.setContentsMargins(1, 1, 1, 1)
        m.setSpacing(0)
        m.addWidget(self.visor, 1)
        m.addWidget(ferramentas)

        self.miniaturas = QListWidget()
        self.miniaturas.setAccessibleName("Arquivos na pasta de saída")
        self.miniaturas.setViewMode(QListView.ViewMode.IconMode)
        self.miniaturas.setFlow(QListView.Flow.TopToBottom)
        self.miniaturas.setWrapping(False)
        self.miniaturas.setMovement(QListView.Movement.Static)
        self.miniaturas.setIconSize(QSize(140, 92))
        self.miniaturas.setWordWrap(True)
        self.miniaturas.setTextElideMode(Qt.TextElideMode.ElideMiddle)
        self.miniaturas.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.miniaturas.setFixedWidth(182)
        self.miniaturas.currentItemChanged.connect(
            lambda item, _: item and self.exibe(self._do_arquivo(item.data(Qt.ItemDataRole.UserRole)))
        )
        self.icones_prontos = {}
        self.espera_icones = QTimer(self, singleShot=True, interval=30)
        self.espera_icones.timeout.connect(self._carrega_visiveis)
        self.miniaturas.verticalScrollBar().valueChanged.connect(lambda _: self.espera_icones.start())
        self.total_arquivos = rotulo(nome="dica")
        arquivos = QVBoxLayout()
        arquivos.setSpacing(6)
        arquivos.addWidget(self.total_arquivos)
        arquivos.addWidget(self.miniaturas)

        meio = QHBoxLayout()
        meio.setSpacing(8)
        meio.addWidget(moldura, 1)
        meio.addLayout(arquivos)
        return self._painel(topo, meio)

    def _aba_historico(self):
        self.busca = QLineEdit(placeholderText="Filtrar por condição, data ou arquivo…", clearButtonEnabled=True)
        self.busca.setFixedWidth(270)
        self.busca.textChanged.connect(self.filtra)
        self.tabela = self._tabela("Nº", "Condição", "Aumento", "Dimensões", "Coloração", "Data", "Arquivo")
        self.tabela.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.tabela.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.tabela.activated.connect(lambda _: self.abre_do_historico())
        topo = linha(
            rotulo("Histórico de Lâminas", "titulo"),
            None,
            self.busca,
            botao("Visualizar", "olho", self.abre_do_historico, "Abrir a lâmina selecionada"),
            botao("Limpar", None, self.limpa_historico, "Limpar o histórico (as imagens são mantidas)"),
        )
        return self._painel(topo, self.tabela)

    def _aba_estatisticas(self):
        self.escopo = QComboBox()
        self.escopo.addItems(["Lâmina atual", "Todo o histórico"])
        self.escopo.setMinimumWidth(170)
        self.escopo.currentIndexChanged.connect(self.atualiza_estatisticas)
        self.resumo = rotulo(nome="etiqueta")
        self.numeros = self._tabela("Grupo", "Célula", "Contagem", "% do grupo", "")
        self.numeros.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        aviso = rotulo(
            "Contagens das células desenhadas no campo. Inclusões: percentual em relação às hemácias. "
            "Os valores são ilustrativos e não servem como referência clínica.",
            "dica",
            True,
        )
        return self._painel(
            linha(rotulo("Estatísticas", "titulo"), self.resumo, None, self.escopo), self.numeros, aviso
        )

    def _painel(self, topo, *conteudo):
        painel = QWidget(objectName="painel")
        v = QVBoxLayout(painel)
        v.setContentsMargins(14, 14, 14, 14)
        v.setSpacing(12)
        v.addLayout(topo)
        for i, item in enumerate(conteudo):
            (v.addWidget if isinstance(item, QWidget) else v.addLayout)(item, 0 if i else 1)
        return painel

    def _tabela(self, *colunas):
        t = QTableWidget(0, len(colunas))
        t.setHorizontalHeaderLabels(colunas)
        t.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        t.setAlternatingRowColors(True)
        t.setWordWrap(False)
        t.verticalHeader().hide()
        t.horizontalHeader().setDefaultAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        t.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        t.horizontalHeader().setStretchLastSection(True)
        return t

    def _menus(self):
        def acao(menu, texto, funcao, atalho=None):
            a = menu.addAction(texto)
            a.triggered.connect(lambda _: funcao())
            if atalho:
                a.setShortcut(QKeySequence(atalho))
            return a

        arquivo = self.menuBar().addMenu("&Arquivo")
        acao(arquivo, "Gerar / parar", self.alterna, "Ctrl+G")
        arquivo.addSeparator()
        self.a_salvar = acao(arquivo, "Salvar lâmina…", self.salva_copia, "Ctrl+S")
        self.a_png = acao(arquivo, "Exportar PNG…", self.exporta_png, "Ctrl+E")
        arquivo.addSeparator()
        acao(arquivo, "Escolher pasta de saída…", self.escolhe, "Ctrl+O")
        acao(arquivo, "Abrir pasta de saída", self.abre_pasta)
        arquivo.addSeparator()
        acao(arquivo, "Sair", self.close, "Ctrl+Q")

        config = self.menuBar().addMenu("&Configurações")
        for titulo, caixa in (("Aumento", self.aumento), ("Coloração", self.coloracao), ("Artefatos", self.artefatos)):
            sub, grupo = config.addMenu(titulo), QActionGroup(self)
            for i in range(caixa.count()):
                a = acao(sub, caixa.itemText(i), lambda caixa=caixa, i=i: caixa.setCurrentIndex(i))
                a.setCheckable(True)
                a.setChecked(i == caixa.currentIndex())
                grupo.addAction(a)
            caixa.currentIndexChanged.connect(lambda i, g=grupo: g.actions()[i].setChecked(True))
        config.addSeparator()
        acao(config, "Restaurar opções padrão", self.restaura)

        ferramentas = self.menuBar().addMenu("&Ferramentas")
        self.a_variante = acao(ferramentas, "Nova variante", self.nova_variante, "Ctrl+N")
        self.a_copia = acao(ferramentas, "Copiar imagem", self.copia_imagem, "Ctrl+Shift+C")
        self.a_vista = acao(ferramentas, "Salvar trecho visível com escala…", self.salva_vista)
        self.a_cheia = acao(ferramentas, "Tela cheia", self.tela_cheia, "F11")
        ferramentas.addSeparator()
        acao(ferramentas, "Limpar histórico…", self.limpa_historico)

        ajuda = self.menuBar().addMenu("A&juda")
        acao(ajuda, "Como usar", self.como_usar, "F1")
        acao(ajuda, "Sobre", self.sobre)

    def _numero(self, minimo, maximo, valor):
        caixa = QSpinBox()
        caixa.setRange(minimo, maximo)
        caixa.setValue(valor)
        return caixa

    # ---------- painel lateral ----------

    def descreve(self):
        cod = self.doenca.currentData()
        texto = self.perfis[cod].get("notes", "") if cod else "Uma condição sorteada para cada lâmina."
        self.descricao.setText(texto)
        self.descricao.setVisible(bool(texto))

    def descreve_nome(self):
        nome = lamina.nome_arquivo(self.doenca.currentData() or "condicao", "12345678", self.com_condicao.isChecked())
        self.exemplo_nome.setText(f"Exemplo: {nome}.jpg")

    def descreve_aumento(self):
        self.dica_aumento.setText(AUMENTOS[self.aumento.currentData()][1])

    def _trava(self, ligado):
        self.razao = self.largura.value() / self.altura.value()
        self.elo.setIcon(icone("elo" if ligado else "elo_solto"))

    def _proporcao(self, outra, valor):
        if self.elo.isChecked():
            outra.blockSignals(True)
            outra.setValue(round(valor))
            outra.blockSignals(False)

    def define_medidas(self, largura, altura):
        travado = self.elo.isChecked()
        self.elo.setChecked(False)
        self.largura.setValue(largura)
        self.altura.setValue(altura)
        self.elo.setChecked(travado)

    def alterna_avancado(self):
        abrir_ = self.avancado.isHidden()
        self.avancado.setVisible(abrir_)
        self.abre_avancado.setIcon(icone("cima" if abrir_ else "baixo"))
        if abrir_:
            QApplication.processEvents()  # a rolagem só conhece a altura nova depois do layout
            self.rolagem.ensureWidgetVisible(self.artefatos)

    def restaura(self):
        self.define_medidas(1600, 1000)
        self.quantidade.setValue(1)
        self.com_condicao.setChecked(True)
        self.densidade.setValue(100)
        for caixa, valor in (
            (self.doenca, "normal"),
            (self.aumento, "100x"),
            (self.coloracao, "padrão"),
            (self.artefatos, "normal"),
        ):
            caixa.setCurrentIndex(caixa.findData(valor))

    def escolhe(self):
        pasta = QFileDialog.getExistingDirectory(self, "Pasta para salvar as lâminas", self.pasta.text())
        if pasta:
            self.pasta.setText(QDir.toNativeSeparators(pasta))

    def abre_pasta(self):
        if os.path.isdir(self.pasta.text()):
            QDesktopServices.openUrl(QUrl.fromLocalFile(self.pasta.text()))
        else:
            self.avisa("A pasta ainda não existe. Ela é criada ao gerar a primeira lâmina.")

    def estado(self, texto, detalhe, cor="#59d99d"):
        self.situacao.setText(f'<b>Status:</b> <span style="color:{cor}">{texto}</span>')
        self.detalhe.setText(detalhe)

    def avisa(self, texto):
        QMessageBox.warning(self, TITULO, texto)

    # ---------- geração ----------

    def gerando(self):
        return bool(self.trabalho and self.trabalho.isRunning())

    def alterna(self):
        if self.gerando():
            self.trabalho.requestInterruption()
            self.estado("Parando…", "Terminando a lâmina em andamento.", "#f0b95a")
            return
        self.inicia(
            self.doenca.currentData(),
            self.quantidade.value(),
            dict(
                largura=self.largura.value(),
                altura=self.altura.value(),
                aumento=self.aumento.currentData(),
                densidade=self.densidade.value() / 100,
                coloracao=self.coloracao.currentData(),
                artefatos=self.artefatos.currentData(),
            ),
        )

    def nova_variante(self):
        if self.atual and self.atual["codigo"] and not self.gerando():
            self.inicia(self.atual["codigo"], 1, self.atual["opcoes"])

    def inicia(self, codigo, qtd, opcoes):
        pasta = self.pasta.text().strip()
        if not os.path.isabs(pasta):
            self.avisa("Escolha uma pasta de saída válida.")
            return
        self.preferencias.setValue("pasta", pasta)
        self.falhou, self.feitas = False, 0
        self.trabalho = Trabalho(self.perfis, codigo, qtd, pasta, opcoes, self.com_condicao.isChecked())
        self.trabalho.pronta.connect(self.recebe)
        self.trabalho.erro.connect(self.falha)
        self.trabalho.finished.connect(self.termina)
        self.barra.setRange(0, qtd if qtd > 1 else 0)  # uma só: barra em movimento
        self.barra.setValue(0)
        self.estado("Gerando…", f"Lâmina 1 de {qtd}.", "#f0b95a")
        self.trabalho.start()
        self._habilita()

    def recebe(self, registro):
        registro["n"] = self.registros[-1]["n"] + 1 if self.registros else 1
        self.registros.append(registro)
        qtd = self.trabalho.qtd
        self.feitas += 1
        self.barra.setRange(0, qtd)
        self.barra.setValue(self.feitas)
        if self.feitas < qtd and not self.trabalho.isInterruptionRequested():
            self.estado(f"Gerando • {100 * self.feitas // qtd}%", f"Lâmina {self.feitas + 1} de {qtd}.", "#f0b95a")
        self.ultima.setText(f"✓  Última lâmina salva com sucesso em {QDir.toNativeSeparators(registro['caminho'])}")
        try:
            with open(self.arquivo_historico, "a", encoding="utf-8") as f:
                f.write(json.dumps(registro, ensure_ascii=False) + "\n")
        except OSError as erro:
            self.ultima.setText(f"Lâmina salva, mas o histórico não pôde ser gravado: {erro}")
        self._poe_na_tabela(registro)
        self.sincroniza()
        self.exibe(registro)

    def falha(self, mensagem):
        self.falhou = True
        self.estado("Falha ao gerar", mensagem, "#ff7b81")
        QMessageBox.critical(self, "Falha ao gerar", mensagem)

    def termina(self):
        self.barra.setRange(0, self.trabalho.qtd)
        self.barra.setValue(self.feitas)
        if not self.falhou:
            completo = self.feitas == self.trabalho.qtd
            self.estado(
                "Pronto • 100% completo" if completo else f"Parado • {self.feitas} de {self.trabalho.qtd}",
                "Pronto para gerar nova lâmina.",
            )
        self._habilita()

    def _habilita(self):
        self._ajusta_largura()
        gerando = self.gerando()
        self.gerar.setText(" PARAR" if gerando else " GERAR LÂMINA")
        self.gerar.setIcon(icone("parar" if gerando else "brilho"))
        for w in (
            self.b_salvar,
            self.b_png,
            self.b_ajusta,
            self.b_vista,
            self.b_cheia,
            self.zoom,
            self.a_salvar,
            self.a_png,
            self.a_vista,
            self.a_cheia,
            self.a_copia,
        ):
            w.setEnabled(bool(self.atual))
        for w in (self.b_variante, self.a_variante):
            w.setEnabled(bool(self.atual and self.atual["codigo"]) and not gerando)

    # ---------- visualização ----------

    def _condicao(self, r):
        return self.perfis[r["codigo"]]["label"]

    def _registro(self, item):
        n = item.data(Qt.ItemDataRole.UserRole)
        return next(r for r in reversed(self.registros) if r["n"] == n)

    def exibe(self, registro):
        if registro is self.atual:
            return
        imagem = QPixmap(registro["caminho"])
        if imagem.isNull():
            self.avisa(f"Não foi possível abrir a imagem:\n{registro['caminho']}")
            return
        self.atual = registro
        if registro["codigo"]:
            o = registro["opcoes"]
            self.titulo.setText("Última Lâmina Gerada" if registro is self.registros[-1] else "Lâmina do Histórico")
            self.selo.setText(f"Lâmina #{registro['n']:03d}  •  {o['aumento']}  •  {o['largura']} × {o['altura']} px")
            partes = [self._condicao(registro), registro["data"]]
            if o["coloracao"] != "padrão":
                partes.append(f"Coloração {o['coloracao']}")
            if o["densidade"] != 1:
                partes.append(f"Densidade {o['densidade']:.0%}")
        else:
            self.titulo.setText("Imagem da Pasta")
            self.selo.setText(f"{imagem.width()} × {imagem.height()} px")
            partes = [os.path.basename(registro["caminho"]), "Sem dados no histórico"]
        self.subtitulo.setText("  •  ".join(partes))
        self.visor.mostra(imagem)
        self.mostra_zoom(self.visor.transform().m11())
        self._marca_atual()
        self.atualiza_estatisticas()
        self._habilita()

    def aplica_zoom(self):
        texto = self.zoom.currentText().replace("%", "").replace(",", ".").strip()
        try:
            self.visor.zoom(float(texto) / 100)
        except ValueError:  # "Ajustar" ou texto que não é número
            self.visor.ajusta()

    def mostra_zoom(self, valor):
        self.zoom.setEditText(f"{valor:.0%}")
        if self.atual:
            self.escala.define(self.atual["px_um"] * valor)

    def tela_cheia(self):
        if not self.atual:
            return
        janela = QDialog(self)
        janela.setWindowTitle(TITULO)
        v = QVBoxLayout(janela)
        v.setContentsMargins(0, 0, 0, 6)
        visor, escala, px_um = Visor(), Escala(), self.atual["px_um"]
        visor.mudou.connect(lambda z: escala.define(px_um * z))
        v.addWidget(visor, 1)
        rodape = linha(rotulo("Esc para sair  •  roda do mouse para zoom  •  arraste para mover", "dica"), None, escala)
        rodape.setContentsMargins(14, 0, 14, 0)
        v.addLayout(rodape)
        QShortcut(QKeySequence("F11"), janela, janela.close)
        janela.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        visor.mostra(self.visor.item.pixmap())
        janela.showFullScreen()

    # ---------- salvar ----------

    def _destino(self, titulo, sufixo, filtro):
        """Caminho escolhido pelo usuário, começando pelo nome da lâmina atual."""
        if not self.atual:
            return None
        pasta, nome = os.path.split(os.path.splitext(self.atual["caminho"])[0])
        if self.atual["codigo"]:
            nome = lamina.nome_arquivo(self.atual["codigo"], self.atual["seed"], self.com_condicao.isChecked())
        return QFileDialog.getSaveFileName(self, titulo, os.path.join(pasta, nome + sufixo), filtro)[0]

    def _conclui(self, salvou, destino):
        if salvou:
            self.ultima.setText(f"✓  Arquivo salvo em {QDir.toNativeSeparators(destino)}")
        else:
            self.avisa(f"Não foi possível salvar em:\n{destino}")

    def salva_copia(self):
        destino = self._destino("Salvar lâmina", "_copia.jpg", "Imagem JPG (*.jpg)")
        if destino:
            if self.atual["caminho"].lower().endswith(".png"):
                self._conclui(self.visor.item.pixmap().save(destino, "JPG", 94), destino)
                return
            try:
                shutil.copyfile(self.atual["caminho"], destino)
                self._conclui(True, destino)
            except OSError:
                self._conclui(False, destino)

    def exporta_png(self):
        destino = self._destino("Exportar PNG", ".png", "Imagem PNG (*.png)")
        if destino:
            self._conclui(self.visor.item.pixmap().save(destino, "PNG"), destino)

    def salva_vista(self):
        destino = self._destino("Salvar trecho visível", "_trecho.png", "Imagem PNG (*.png)")
        if destino:
            self._conclui(self.vista().save(destino, "PNG"), destino)

    def vista(self):
        """O que aparece no visor, com a barra de escala sobre fundo claro."""
        area = self.visor.viewport().rect() & self.visor.mapFromScene(self.visor.sceneRect()).boundingRect()
        imagem = self.visor.viewport().grab(area)
        if not self.escala.px_por_um:  # imagem sem dados: a escala é desconhecida
            return imagem
        w, h = area.width(), area.height()
        p = QPainter(imagem)
        p.fillRect(w - 142, h - 46, 132, 36, Qt.GlobalColor.white)
        desenha_escala(p, w - 76, h - 18, self.escala.px_por_um, "black")
        p.end()
        return imagem

    def copia_imagem(self):
        if self.atual:
            QApplication.clipboard().setPixmap(self.visor.item.pixmap())
            self.ultima.setText("✓  Imagem copiada.")

    # ---------- arquivos da pasta ----------

    def sincroniza(self):
        """Refaz a lista com as imagens que estão na pasta de saída, das mais novas para as mais antigas."""
        pasta, achados = self.pasta.text().strip(), []
        if os.path.isabs(pasta) and os.path.isdir(pasta):
            if pasta not in self.vigia.directories():
                if self.vigia.directories():
                    self.vigia.removePaths(self.vigia.directories())
                self.vigia.addPath(pasta)
            try:
                with os.scandir(pasta) as entradas:
                    achados = [
                        (e.stat().st_mtime_ns, e.name, e.path)
                        for e in entradas
                        if e.name.lower().endswith(IMAGENS) and e.is_file()
                    ]
            except OSError:
                pass  # pasta removida ou arquivo apagado no meio da leitura: o próximo aviso refaz a lista
        achados.sort(reverse=True)
        lista = self.miniaturas
        if achados != [lista.item(i).data(Qt.ItemDataRole.UserRole + 1) for i in range(lista.count())]:
            rolagem = lista.verticalScrollBar().value()
            with QSignalBlocker(lista):
                lista.clear()
                for chave in achados:
                    # o espaço de largura zero deixa o nome quebrar de linha depois de cada "_"
                    item = QListWidgetItem(self.icones_prontos.get(chave, QIcon()), chave[1].replace("_", "_\u200b"))
                    item.setSizeHint(QSize(154, 142))
                    item.setTextAlignment(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop)
                    item.setToolTip(chave[1])
                    item.setData(Qt.ItemDataRole.UserRole, chave[2])
                    item.setData(Qt.ItemDataRole.UserRole + 1, chave)
                    lista.addItem(item)
            atuais = set(achados)
            self.icones_prontos = {k: v for k, v in self.icones_prontos.items() if k in atuais}
            lista.verticalScrollBar().setValue(rolagem)
            self._marca_atual()
        self.total_arquivos.setText(f"Arquivos na pasta ({len(achados)})")
        self.espera_icones.start()

    def _carrega_visiveis(self):
        """Lê só as miniaturas à vista, para a lista abrir rápido mesmo com milhares de arquivos."""
        lista = self.miniaturas
        for i in range(max(0, lista.indexAt(QPoint(60, 12)).row()), lista.count()):
            item = lista.item(i)
            if lista.visualItemRect(item).top() > lista.viewport().height():
                break
            chave = item.data(Qt.ItemDataRole.UserRole + 1)
            if chave in self.icones_prontos:
                continue
            leitor = QImageReader(chave[2])
            leitor.setScaledSize(leitor.size().scaled(280, 184, Qt.AspectRatioMode.KeepAspectRatio))
            imagem = QPixmap.fromImage(leitor.read())
            if not imagem.isNull():  # nula: arquivo ainda sendo gravado ou estragado
                simbolo = QIcon()
                for modo in (QIcon.Mode.Normal, QIcon.Mode.Selected):  # sem isso a selecionada fica azulada
                    simbolo.addPixmap(imagem, modo)
                self.icones_prontos[chave] = simbolo
                item.setIcon(simbolo)

    def _do_arquivo(self, caminho):
        """Registro do histórico com esse arquivo ou, se não houver, um registro só com o caminho."""
        for r in reversed(self.registros):
            if mesmo_arquivo(r["caminho"], caminho):
                return r
        return {"n": None, "caminho": caminho, "codigo": None, "px_um": 0, "contagem": {}, "inclusoes": {}}

    def _marca_atual(self):
        linha_ = -1
        if self.atual:
            linha_ = next(
                (
                    i
                    for i in range(self.miniaturas.count())
                    if mesmo_arquivo(self.miniaturas.item(i).data(Qt.ItemDataRole.UserRole), self.atual["caminho"])
                ),
                -1,
            )
        with QSignalBlocker(self.miniaturas):  # só marca: não abre a imagem de novo
            self.miniaturas.setCurrentRow(linha_)

    # ---------- histórico ----------

    def _le_historico(self):
        """Últimas lâminas cujo arquivo ainda existe; linhas estragadas são ignoradas."""
        registros = []
        try:
            with open(self.arquivo_historico, encoding="utf-8", errors="replace") as f:
                for texto in f.readlines()[-MAX_HISTORICO:]:
                    try:
                        r = json.loads(texto)
                        if r["codigo"] in self.perfis and os.path.isfile(r["caminho"]):
                            registros.append(r)
                    except (ValueError, KeyError, TypeError):
                        continue
        except OSError:
            pass  # primeira execução
        return registros

    def _poe_na_tabela(self, r):
        o = r["opcoes"]
        self.tabela.insertRow(0)
        for coluna, texto in enumerate(
            (
                f"#{r['n']:03d}",
                self._condicao(r),
                o["aumento"],
                f"{o['largura']} × {o['altura']}",
                o["coloracao"].capitalize(),
                r["data"],
                os.path.basename(r["caminho"]),
            )
        ):
            self.tabela.setItem(0, coluna, QTableWidgetItem(texto))
        self.tabela.item(0, 6).setToolTip(QDir.toNativeSeparators(r["caminho"]))
        self.tabela.item(0, 0).setData(Qt.ItemDataRole.UserRole, r["n"])
        self._filtra_linha(0)

    def _filtra_linha(self, i):
        texto = self.busca.text().strip().casefold()
        self.tabela.setRowHidden(
            i, not any(texto in self.tabela.item(i, c).text().casefold() for c in range(self.tabela.columnCount()))
        )

    def filtra(self):
        for i in range(self.tabela.rowCount()):
            self._filtra_linha(i)

    def abre_do_historico(self):
        i = self.tabela.currentRow()
        if i >= 0 and not self.tabela.isRowHidden(i):
            self.exibe(self._registro(self.tabela.item(i, 0)))
            self.abas.setCurrentIndex(0)

    def limpa_historico(self):
        if self.gerando():
            self.avisa("Espere a geração terminar para limpar o histórico.")
            return
        sim = QMessageBox.StandardButton.Yes
        if (
            QMessageBox.question(
                self,
                "Limpar histórico",
                "Limpar a lista de lâminas? As imagens salvas são mantidas.",
                sim | QMessageBox.StandardButton.No,
            )
            != sim
        ):
            return
        try:
            open(self.arquivo_historico, "w").close()
        except OSError as erro:
            self.avisa(str(erro))
            return
        self.registros.clear()
        self.tabela.setRowCount(0)
        self.atual = None
        self._marca_atual()
        self.visor.mostra(QPixmap())
        self.escala.define(0)
        self.titulo.setText("Última Lâmina Gerada")
        self.selo.setText("")
        self.subtitulo.setText("Escolha a condição e clique em Gerar Lâmina.")
        self.atualiza_estatisticas()
        self._habilita()

    # ---------- estatísticas ----------

    def atualiza_estatisticas(self):
        if self.abas.currentIndex() != 2:
            return
        todas = self.escopo.currentIndex() == 1
        registros = self.registros if todas else [self.atual] if self.atual else []
        linhas = linhas_estatistica(registros)
        total = Counter()
        for grupo, _, n, _ in linhas:
            total[grupo] += n
        if todas or not registros:
            origem = f"{len(registros)} lâmina(s)"
        else:
            origem = f"Lâmina #{self.atual['n']:03d}" if self.atual["codigo"] else "Imagem sem dados no histórico"
        self.resumo.setText("  •  ".join([origem] + [f"{total[g]} {g.lower()}" for g in list(GRUPOS.values())[:3]]))
        self.numeros.setRowCount(len(linhas))
        for i, (grupo, nome, n, pct) in enumerate(linhas):
            repetido = i and linhas[i - 1][0] == grupo
            for coluna, texto in enumerate(("" if repetido else grupo, nome, str(n), f"{pct:.1f}%".replace(".", ","))):
                self.numeros.setItem(i, coluna, QTableWidgetItem(texto))
            barra = QProgressBar(textVisible=False)
            barra.setRange(0, 1000)
            barra.setValue(round(pct * 10))
            celula = QWidget()
            QVBoxLayout(celula).addWidget(barra)
            celula.layout().setContentsMargins(8, 0, 16, 0)
            self.numeros.setCellWidget(i, 4, celula)

    # ---------- ajuda ----------

    def como_usar(self):
        QMessageBox.information(
            self,
            "Como usar",
            (
                "1. Escolha a condição, o aumento, as dimensões e a quantidade.\n"
                "2. Escolha a pasta de saída e clique em Gerar Lâmina. Cada lâmina é salva nela em JPG.\n"
                "3. No visor, use a roda do mouse para o zoom e arraste para mover.\n\n"
                "Nova Variante gera outra lâmina com as mesmas opções da que está na tela.\n"
                "Histórico guarda as lâminas geradas; clique duas vezes para reabrir.\n"
                "Estatísticas mostra a contagem de células da lâmina ou de todo o histórico."
            ),
        )

    def sobre(self):
        QMessageBox.about(
            self,
            "Sobre",
            (
                f"<b>{TITULO}</b><br>Versão {__version__}<br><br>{CREDITO}<br><br>"
                "Imagens sintéticas para ensino e pesquisa. Não servem para diagnóstico."
            ),
        )

    def _ajusta_largura(self):
        estreita = self.width() < 1200
        self.selo.setVisible(bool(self.atual) and not estreita)
        self.b_cheia.setText("" if estreita else " Visualizar em tela cheia")

    def resizeEvent(self, evento):
        super().resizeEvent(evento)
        self._ajusta_largura()

    def closeEvent(self, evento):
        self.preferencias.setValue("pasta", self.pasta.text())
        self.preferencias.setValue("nome_da_condicao", self.com_condicao.isChecked())
        self.espera_pasta.stop()
        # espera a lâmina em andamento para não deixar arquivo pela metade
        if self.gerando():
            self.trabalho.requestInterruption()
            self.trabalho.wait()
        super().closeEvent(evento)


def prepara(app):
    app.setStyle("Fusion")
    QDir.addSearchPath("icones", os.path.join(AQUI, "icones"))
    with open(os.path.join(AQUI, "estilo.qss"), encoding="utf-8") as f:
        app.setStyleSheet(f.read())


def abrir(teste=False):
    app = QApplication.instance() or QApplication(sys.argv)
    app.setApplicationName("GeradorLaminas")
    prepara(app)
    try:
        perfis = lamina.carregar_perfis()
    except (OSError, ValueError, KeyError) as erro:
        QMessageBox.critical(None, "Erro em doencas.json", str(erro))
        return
    janela = Janela(perfis, QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppDataLocation))
    livre = janela.screen().availableSize()
    if livre.width() < janela.width() or livre.height() < janela.height() + 40:
        janela.showMaximized()
    else:
        janela.show()
    if teste:
        QTimer.singleShot(5000, janela.close)
    app.exec()
