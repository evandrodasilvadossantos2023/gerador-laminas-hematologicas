# Gerador de Lâminas Hematológicas Sintéticas
# Desenvolvido por Evandro Santos para fins acadêmicos (curso de Hematologia).
"""Verificações da interface, sem abrir janela na tela."""

import os
import tempfile
import time
import unittest
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QApplication, QFileDialog, QMessageBox

from laminas import gui, lamina
from laminas.visor import medida

APP = QApplication.instance() or QApplication([])
gui.prepara(APP)
PERFIS = lamina.carregar_perfis()


class TestesInterface(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.dados, self.saida = os.path.join(temp.name, "dados"), os.path.join(temp.name, "saida")
        self.j = self.janela()
        self.j.pasta.setText(self.saida)
        self.j.define_medidas(800, 500)

    def janela(self):
        j = gui.Janela(PERFIS, self.dados)
        j.show()
        self.addCleanup(j.close)
        return j

    def espera(self):
        while self.j.gerando():
            APP.processEvents()
        APP.processEvents()

    def test_gera_historico_estatisticas_e_variante(self):
        j = self.j
        j.quantidade.setValue(2)
        j.coloracao.setCurrentIndex(j.coloracao.findData("azulada"))
        j.densidade.setValue(80)
        j.gerar.click()
        self.assertEqual(j.gerar.text().strip(), "PARAR")
        self.espera()
        self.assertEqual(len(os.listdir(self.saida)), 2)
        self.assertEqual((j.miniaturas.count(), j.tabela.rowCount()), (2, 2))
        self.assertIn("100%", j.situacao.text())
        # a variante repete as opções da lâmina na tela, não as do painel
        j.restaura()
        j.b_variante.click()
        self.espera()
        self.assertEqual(j.atual["opcoes"], j.registros[0]["opcoes"])
        self.assertEqual(j.atual["n"], 3)
        j.abas.setCurrentIndex(2)
        self.assertGreater(j.numeros.rowCount(), 0)
        # reabrir: o histórico continua, menos a imagem apagada
        os.remove(j.registros[0]["caminho"])
        with open(j.arquivo_historico, "a") as f:
            f.write("linha estragada\n")
        outra = self.janela()
        self.assertEqual([r["n"] for r in outra.registros], [2, 3])
        outra.tabela.selectRow(1)
        outra.abre_do_historico()
        self.assertEqual(outra.atual["n"], 2)
        self.assertEqual(outra.miniaturas.currentRow(), 1)
        outra.miniaturas.setCurrentRow(0)
        self.assertIs(outra.atual, outra.registros[-1])
        with mock.patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.Yes):
            outra.limpa_historico()
        self.assertEqual((outra.tabela.rowCount(), len(os.listdir(self.saida))), (0, 2))
        self.assertFalse(outra.b_salvar.isEnabled())

    def test_salvar_exportar_e_zoom(self):
        j = self.j
        j.gerar.click()
        self.espera()
        for funcao, nome in ((j.salva_copia, "c.jpg"), (j.exporta_png, "c.png"), (j.salva_vista, "v.png")):
            destino = os.path.join(self.saida, nome)
            with mock.patch.object(QFileDialog, "getSaveFileName", return_value=(destino, "")):
                funcao()
            self.assertFalse(QPixmap(destino).isNull(), nome)
        self.assertEqual(QPixmap(os.path.join(self.saida, "c.png")).width(), 800)
        j.zoom.setEditText("200%")
        j.aplica_zoom()
        self.assertAlmostEqual(j.visor.transform().m11(), 2)
        self.assertAlmostEqual(j.escala.px_por_um, 22)
        self.assertEqual(medida(22), (5, 110))
        j.zoom.setEditText("abc")
        j.aplica_zoom()
        self.assertTrue(j.visor.ajustado)

    def test_lista_acompanha_a_pasta(self):
        def nomes():
            return [j.miniaturas.item(i).toolTip() for i in range(j.miniaturas.count())]

        def espera_nomes(certos):
            fim = time.monotonic() + 5
            while sorted(nomes()) != sorted(certos) and time.monotonic() < fim:
                APP.processEvents()
            self.assertEqual(sorted(nomes()), sorted(certos))

        j = self.j
        j.gerar.click()
        self.espera()
        caminho = j.atual["caminho"]
        lamina_ = os.path.basename(caminho)
        self.assertEqual(nomes(), [lamina_])
        # arquivo de fora: aparece, abre sem dados e não permite variante
        de_fora = os.path.join(self.saida, "de_fora.png")
        QPixmap(caminho).save(de_fora)
        espera_nomes([lamina_, "de_fora.png"])
        j.miniaturas.setCurrentRow(nomes().index("de_fora.png"))
        self.assertIsNone(j.atual["codigo"])
        self.assertFalse(j.b_variante.isEnabled())
        self.assertFalse(j.vista().isNull())
        j.abas.setCurrentIndex(2)
        j.abas.setCurrentIndex(0)
        # apagar e renomear fora do programa
        os.remove(de_fora)
        espera_nomes([lamina_])
        os.rename(caminho, os.path.join(self.saida, "outro nome.jpg"))
        espera_nomes(["outro nome.jpg"])
        # trocar de pasta
        j.pasta.setText(os.path.join(self.saida, "nao_existe"))
        espera_nomes([])

    def test_nome_do_arquivo_segue_a_caixa(self):
        j = self.j
        self.assertTrue(j.com_condicao.isChecked())
        j.gerar.click()
        self.espera()
        j.com_condicao.click()
        j.gerar.click()
        self.espera()
        self.assertEqual([n.split("_")[0] for n in sorted(os.listdir(self.saida))], ["lamina", "normal"])
        # a exportação segue a caixa, não o nome com que a lâmina foi salva
        with mock.patch.object(QFileDialog, "getSaveFileName", return_value=("", "")) as dialogo:
            j.exporta_png()
            j.com_condicao.click()
            j.exporta_png()
        nomes = [os.path.basename(c.args[2]) for c in dialogo.call_args_list]
        seed = j.atual["seed"]
        self.assertEqual(nomes, [f"lamina_{seed}.png", f"normal_{seed}.png"])
        j.com_condicao.click()
        j.close()
        self.assertFalse(self.janela().com_condicao.isChecked())

    def test_proporcao_travada(self):
        self.j.define_medidas(1600, 1000)
        self.j.elo.click()
        self.j.largura.setValue(800)
        self.assertEqual(self.j.altura.value(), 500)
        self.j.define_medidas(1920, 1080)
        self.assertEqual((self.j.largura.value(), self.j.altura.value()), (1920, 1080))

    def test_falha_nao_aparece_como_pronto(self):
        with open(self.saida, "w"):
            pass  # um arquivo no lugar da pasta
        with mock.patch.object(QMessageBox, "critical") as caixa:
            self.j.gerar.click()
            self.espera()
        caixa.assert_called_once()
        self.assertIn("Falha", self.j.situacao.text())

    def test_todas_as_celulas_tem_nome(self):
        for prefixo, tipos in (
            ("hemacia_", lamina.c.HEMACIAS),
            ("leucocito_", lamina.c.LEUCOCITOS),
            ("", lamina.c.INCLUSOES),
        ):
            for tipo in tipos:
                self.assertIn(prefixo + tipo, gui.NOMES)


if __name__ == "__main__":
    unittest.main()
