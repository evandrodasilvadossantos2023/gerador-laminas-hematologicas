# Gerador de Lâminas Hematológicas Sintéticas
# Desenvolvido por Evandro Santos para fins acadêmicos (curso de Hematologia).
"""Visor da lâmina: zoom, arraste e barra de escala em µm."""

from PySide6.QtCore import QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPixmap
from PySide6.QtWidgets import QGraphicsScene, QGraphicsView, QWidget

ZOOM_MIN, ZOOM_MAX = 0.05, 8.0


class Visor(QGraphicsView):
    mudou = Signal(float)  # zoom atual (1.0 = 100%)

    def __init__(self):
        super().__init__()
        self.cena = QGraphicsScene(self)
        self.setScene(self.cena)
        self.item = self.cena.addPixmap(QPixmap())
        self.item.setTransformationMode(Qt.TransformationMode.SmoothTransformation)
        self.ajustado = True
        self.setObjectName("visor")
        self.setAccessibleName("Imagem da lâmina")
        self.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        self.setDragMode(QGraphicsView.DragMode.ScrollHandDrag)
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)

    def mostra(self, pixmap):
        self.item.setPixmap(pixmap)
        self.cena.setSceneRect(QRectF(pixmap.rect()))
        if self.ajustado:
            self.ajusta()

    def ajusta(self):
        self.ajustado = True
        if not self.item.pixmap().isNull():
            self.fitInView(self.item, Qt.AspectRatioMode.KeepAspectRatio)
        self.mudou.emit(self.transform().m11())

    def zoom(self, valor):
        self.ajustado = False
        valor = min(ZOOM_MAX, max(ZOOM_MIN, valor))
        fator = valor / self.transform().m11()
        self.scale(fator, fator)
        self.mudou.emit(valor)

    def wheelEvent(self, evento):
        if evento.angleDelta().y() and not self.item.pixmap().isNull():
            self.zoom(self.transform().m11() * 1.2 ** (evento.angleDelta().y() / 120))

    def resizeEvent(self, evento):
        super().resizeEvent(evento)
        if self.ajustado:
            self.ajusta()


def medida(px_por_um):
    """(µm, pixels) da maior medida redonda que cabe em 110 pixels."""
    um = max((v for v in (0.5, 1, 2, 5, 10, 20, 50, 100, 200, 500, 1000) if v * px_por_um <= 110), default=0.5)
    return um, um * px_por_um


def desenha_escala(p, x, y, px_por_um, cor):
    """Barra com a base centrada em (x, y)."""
    um, comprimento = medida(px_por_um)
    p.setPen(QColor(cor))
    x0, x1, y = int(x - comprimento / 2), int(x + comprimento / 2), int(y)
    p.drawLine(x0, y, x1, y)
    p.drawLine(x0, y - 4, x0, y + 4)
    p.drawLine(x1, y - 4, x1, y + 4)
    p.drawText(QRectF(x - 60, y - 23, 120, 18), Qt.AlignmentFlag.AlignCenter, f"{um:g} µm".replace(".", ","))


class Escala(QWidget):
    px_por_um = 0

    def sizeHint(self):
        return QSize(124, 34)

    minimumSizeHint = sizeHint

    def define(self, px_por_um):
        self.px_por_um = px_por_um
        self.update()

    def paintEvent(self, _):
        if self.px_por_um:
            p = QPainter(self)
            desenha_escala(p, self.width() / 2, self.height() - 7, self.px_por_um, "#c9d4e0")
            p.end()
