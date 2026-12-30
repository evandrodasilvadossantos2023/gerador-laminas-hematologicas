<div align="justify">

# Gerador de Lâminas Hematológicas Sintéticas

[English](README.md) | **Português**

[![DOI](https://img.shields.io/badge/DOI-10.5281%2Fzenodo.25729661-1682D4)](https://doi.org/10.5281/zenodo.25729661)
[![Finalidade acadêmica](https://img.shields.io/badge/finalidade-acad%C3%AAmica-6e7781)](#limitações)
[![Licença: direitos reservados](https://img.shields.io/badge/licen%C3%A7a-direitos%20reservados-lightgrey)](LICENSE)
[![NumPy](https://img.shields.io/badge/NumPy-013243?logo=numpy&logoColor=white)](https://numpy.org)
[![Pillow](https://img.shields.io/badge/Pillow-3776AB?logo=python&logoColor=white)](https://python-pillow.github.io)
[![PySide6](https://img.shields.io/badge/PySide6-41CD52?logo=qt&logoColor=white)](https://doc.qt.io/qtforpython-6/)
[![Python](https://img.shields.io/badge/Python%203.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org)
[![Testes](https://img.shields.io/github/actions/workflow/status/evandrosantos-codes/gerador-laminas-hematologicas/tests.yml?label=testes)](https://github.com/evandrosantos-codes/gerador-laminas-hematologicas/actions/workflows/tests.yml)
[![Última atualização](https://img.shields.io/github/last-commit/evandrosantos-codes/gerador-laminas-hematologicas?label=atualizado)](https://github.com/evandrosantos-codes/gerador-laminas-hematologicas/commits/main)
[![Versão](https://img.shields.io/github/v/release/evandrosantos-codes/gerador-laminas-hematologicas?label=vers%C3%A3o&color=d5333b)](https://github.com/evandrosantos-codes/gerador-laminas-hematologicas/releases/latest)

Programa que desenha campos microscópicos de esfregaço de sangue periférico, com aparência de coloração
May-Grünwald-Giemsa, a partir de 31 perfis hematológicos. Cada célula é construída por código, em
micrômetros, e a imagem final passa por uma simulação da óptica do microscópio.

**Desenvolvido para fins acadêmicos.**

> [!WARNING]
> As imagens são sintéticas e servem para ensino e pesquisa. **Não use para diagnóstico.** As proporções
> celulares são ilustrativas e as lâminas ainda não foram validadas por especialistas.

![Interface do programa](docs/interface.png)

## Sumário

- [Visão geral](#visão-geral)
- [Galeria](#galeria)
- [Download](#download)
- [Instalação pelo código](#instalação-pelo-código)
- [Uso](#uso)
- [Saída e anotações](#saída-e-anotações)
- [Condições disponíveis](#condições-disponíveis)
- [Arquitetura](#arquitetura)
- [Como a lâmina é gerada](#como-a-lâmina-é-gerada)
- [Criar ou ajustar uma condição](#criar-ou-ajustar-uma-condição)
- [Testes](#testes)
- [Gerar os executáveis](#gerar-os-executáveis)
- [Limitações](#limitações)
- [Licença](#licença)

## Visão geral

Lâminas reais dependem de amostras, equipamento e autorização de uso, e algumas alterações são raras na
rotina. O gerador produz quantos campos forem necessários de cada condição, sem dados de pacientes e com a
posição de cada célula já conhecida.

**O que o programa oferece**

- 31 condições: normal, anemias, hemoglobinopatias, alterações de leucócitos e plaquetas, neoplasias e parasitoses.
- 15 tipos de hemácia, 11 de leucócito, 6 de inclusão ou parasita intraeritrocitário, plaquetas isoladas ou agregadas e *Trypanosoma*.
- Objetivas de 100x e 40x, com dimensões de 400 × 300 até 4000 × 3000 pixels.
- Controle de densidade de hemácias, coloração e artefatos (precipitado de corante e células rompidas).
- Interface gráfica com visor, histórico e estatísticas, além de linha de comando para gerar em lote.
- Anotações em JSON com a classe e a caixa delimitadora de cada célula.
- Resultado reproduzível: os mesmos parâmetros e a mesma seed geram a mesma lâmina.

## Galeria

![Doze condições geradas pelo programa](docs/galeria.jpg)

*Todas as imagens foram geradas pelo programa, com objetiva de 100x.*

## Download

Programa pronto para usar, sem instalar Python. Clique no arquivo do seu sistema:

| Sistema | Arquivo | Como abrir |
|---|---|---|
| Windows 10 ou 11 (64 bits) | [GeradorLaminas-Windows.exe](https://github.com/evandrosantos-codes/gerador-laminas-hematologicas/releases/latest/download/GeradorLaminas-Windows.exe) (67 MB) | Dois cliques |
| Linux (64 bits; Ubuntu 22.04, Debian 12 ou mais novo) | [GeradorLaminas-Linux](https://github.com/evandrosantos-codes/gerador-laminas-hematologicas/releases/latest/download/GeradorLaminas-Linux) (102 MB) | `chmod +x GeradorLaminas-Linux` e depois `./GeradorLaminas-Linux` |
| macOS 11 ou mais novo (Intel) | [GeradorLaminas-macOS-x86_64.zip](https://github.com/evandrosantos-codes/gerador-laminas-hematologicas/releases/latest/download/GeradorLaminas-macOS-x86_64.zip) (51 MB) | Descompacte e abra o aplicativo |

Os programas não têm assinatura digital paga, por isso o sistema pode exibir um aviso na primeira vez. No Windows,
clique em **Mais informações** e em **Executar assim mesmo**. No macOS, tente abrir uma vez e depois vá em
**Ajustes do Sistema → Privacidade e Segurança → Abrir Mesmo Assim**. A primeira abertura pode demorar alguns segundos.
A versão para macOS ainda não foi testada em um Mac. Em Apple Silicon, use a [instalação pelo código](#instalação-pelo-código).

## Instalação pelo código

Requer Python 3.10 ou mais novo.

```bash
git clone https://github.com/evandrosantos-codes/gerador-laminas-hematologicas.git
cd gerador-laminas-hematologicas
pip install -r requirements.txt
```

| Dependência | Uso |
|---|---|
| [NumPy](https://numpy.org) | Sorteios, posições, texturas e composição da imagem |
| [Pillow](https://python-pillow.org) | Máscaras das células, filtros e gravação dos arquivos |
| [PySide6](https://doc.qt.io/qtforpython-6/) | Interface gráfica |

## Uso

### Interface gráfica

```bash
python main.py
```

1. Escolha a condição, o aumento, as dimensões e a quantidade.
2. Escolha a pasta de saída.
3. Clique em **Gerar Lâmina**. Cada imagem é salva na pasta e aparece no visor.

| Área | Recursos |
|---|---|
| Visualização Atual | Zoom, arraste, barra de escala em µm, tela cheia, lista dos arquivos da pasta de saída, cópia em JPG, exportação em PNG e nova variante com as mesmas opções |
| Histórico de Lâminas | Lista com filtro, mantida entre as sessões |
| Estatísticas | Contagem e percentual por tipo de célula, da lâmina atual ou de todo o histórico |
| Avançado | Densidade, coloração e artefatos |

![Aba de estatísticas](docs/estatisticas.png)

<details>
<summary>Atalhos de teclado</summary>

| Atalho | Ação |
|---|---|
| `Ctrl+G` | Gerar ou parar |
| `Ctrl+N` | Nova variante |
| `Ctrl+S` | Salvar uma cópia em JPG |
| `Ctrl+E` | Exportar em PNG |
| `Ctrl+O` | Escolher a pasta de saída |
| `Ctrl+Shift+C` | Copiar a imagem |
| `F11` | Tela cheia |
| `F1` | Como usar |

</details>

### Linha de comando

```bash
python main.py --listar                                      # códigos das condições
python main.py --doenca malaria --qtd 10                     # dez lâminas de malária
python main.py --doenca todas --saida dataset --seed 1       # uma de cada condição
python main.py --doenca normal --coloracao clara --densidade 0.6
```

| Opção | Padrão | Descrição |
|---|---|---|
| `--doenca` | `normal` | Código da condição ou `todas` |
| `--qtd` | `1` | Lâminas por condição |
| `--seed` | aleatória | Seed inicial; as lâminas seguintes somam 1 |
| `--saida` | `saida` | Pasta de destino |
| `--aumento` | `100x` | `100x` ou `40x` |
| `--largura`, `--altura` | `1600`, `1000` | Dimensões em pixels |
| `--densidade` | `1.0` | Multiplica a densidade de hemácias do perfil (0.5 a 1.4) |
| `--coloracao` | `padrão` | `padrão`, `clara`, `intensa`, `rosada`, `azulada` |
| `--artefatos` | `normal` | `nenhum`, `normal`, `muitos` |
| `--sem-anotacoes` | desligado | Não grava o arquivo JSON |
| `--listar` | | Mostra as condições e sai |

### Como biblioteca

```python
from laminas import lamina

perfis = lamina.carregar_perfis()
imagem, anotacoes = lamina.gerar("anemia_falciforme", perfis, seed=42)

imagem.save("falciforme.png")
print(anotacoes["contagem"])
```

## Saída e anotações

Os arquivos recebem o nome `<condição>_<seed>`. Na interface, desmarque **Nome da condição no arquivo** para usar
`lamina_<seed>`, útil em provas e avaliações às cegas. A interface grava só o `.jpg`; a linha de comando grava
também um `.json`:

```json
{
  "doenca": "malaria",
  "seed": 1,
  "aumento": "100x",
  "pixels_por_um": 11.0,
  "largura": 1600,
  "altura": 1000,
  "densidade": 1.0,
  "coloracao": "padrão",
  "artefatos": "normal",
  "sintetica": true,
  "desenvolvedor": "Evandro Santos",
  "finalidade": "acadêmica",
  "contagem": {"hemacia_normal": 192, "hemacia_policromatica": 2, "plaqueta": 7},
  "inclusoes": {"plasmodium_anel": 15, "plasmodium_trofozoito": 3, "plasmodium_gametocito": 1},
  "celulas": [
    {"classe": "hemacia_normal", "caixa": [148, 0, 228, 46]}
  ]
}
```

*Exemplo resumido.* `caixa` traz `[x0, y0, x1, y1]` em pixels, com origem no canto superior esquerdo.
Células infectadas ou com inclusão têm também o campo `inclusao`. Células rompidas aparecem com o prefixo `artefato_`. Células com 30% ou menos da área
dentro do campo não são anotadas.

## Condições disponíveis

<details>
<summary>Ver as 31 condições</summary>

| Grupo | Condição | Código | Descrição |
|---|---|---|---|
| Normal | Sangue periférico normal | `normal` | Sangue periférico sem alterações morfológicas. |
| Anemias | Anemia ferropriva | `anemia_ferropriva` | Anemia causada por deficiência de ferro. |
|  | Anemia megaloblástica | `anemia_megaloblastica` | Anemia devido à deficiência de B12 ou folato. |
|  | Anemia da doença crônica | `anemia_doenca_cronica` | Anemia associada a inflamação/doença crônica. |
| Hemoglobinopatias | Anemia falciforme | `anemia_falciforme` | Hemoglobinopatia com hemácias falcizadas e anisopoiquilocitose. |
|  | Talassemia | `talassemia` | Hemoglobinopatia com microcitose e células-alvo. |
| Anemias hemolíticas | Esferocitose hereditária | `esferocitose` | Anemia hemolítica hereditária com esferócitos. |
|  | Eliptocitose hereditária | `eliptocitose` | Anemia hereditária com eliptócitos predominantes. |
|  | Deficiência de G6PD | `g6pd_heinz` | Células mordidas (bite cells) e em bolha. Corpos de Heinz não aparecem na coloração de Romanowsky: exigem coloração supravital. |
|  | Anemia hemolítica microangiopática | `microangiopatia` | Esquizócitos, policromasia e plaquetas reduzidas (PTT, SHU, CIVD). |
| Arranjo das hemácias | Rouleaux eritrocitário | `rouleaux` | Empilhamento de hemácias por aumento de proteínas plasmáticas. |
|  | Aglutinação eritrocitária | `aglutinacao` | Aglutinação de hemácias por anticorpos (autoimune). |
| Leucócitos | Neutrofilia | `neutrofilia` | Aumento de neutrófilos, comum em infecções bacterianas. |
|  | Linfocitose | `linfocitose` | Aumento de linfócitos, típico de infecções virais. |
|  | Monocitose | `monocitose` | Aumento de monócitos, associado a inflamação crônica. |
|  | Eosinofilia | `eosinofilia` | Aumento de eosinófilos em alergias e parasitoses. |
|  | Basofilia | `basofilia` | Aumento de basófilos, pode sugerir neoplasia mieloproliferativa. |
|  | Leucopenia | `leucopenia` | Redução global de leucócitos no sangue periférico. |
|  | Sepse (desvio à esquerda) | `sepse` | Bastonetes, granulação tóxica, corpúsculos de Döhle e vacúolos. |
| Neoplasias | Leucemia aguda (blastos circulantes) | `leucemia_aguda` | Presença de blastos circulantes compatível com leucemia aguda. |
|  | Mielofibrose | `mielofibrose` | Dacriócitos, precursores mieloides e plaquetas grandes. |
|  | Síndrome mielodisplásica | `mielodisplasia` | Neutrófilos pseudo-Pelger, macrocitose e citopenias. |
| Plaquetas | Trombocitopenia | `trombocitopenia` | Redução na contagem de plaquetas, com risco hemorrágico. |
|  | Trombocitose | `trombocitose` | Aumento na contagem de plaquetas (reacional ou clonal). |
|  | Macroplaquetas | `macroplaquetas` | Plaquetas aumentadas de tamanho, podendo indicar produção acelerada. |
| Parasitoses | Malária (Plasmodium spp.) | `malaria` | Parasitemia por Plasmodium com formas intraeritrocitárias. |
|  | Babesiose | `babesiose` | Infecção por Babesia com formas intraeritrocitárias. |
|  | Doença de Chagas (fase aguda) | `chagas` | Tripomastigotas de T. cruzi circulantes no plasma (fase aguda). |
| Outras | Pós-esplenectomia | `pos_esplenectomia` | Howell-Jolly por hipoesplenismo/esplenectomia. |
|  | Hepatopatia | `hepatopatia` | Células-alvo, acantócitos e macrocitose. |
|  | Uremia (doença renal) | `uremia` | Equinócitos (hemácias crenadas). |

</details>

## Arquitetura

O motor não depende da interface: a tela e a linha de comando usam as mesmas funções. As características
de cada condição ficam em um arquivo de dados, separadas do código que desenha.

```mermaid
flowchart TD
    M[main.py<br/>linha de comando] --> L
    M -->|sem argumentos| G[gui.py<br/>interface PySide6]
    G --> V[visor.py<br/>zoom e escala]
    G --> L[lamina.py<br/>composição e óptica]
    D[(doencas.json<br/>perfis)] --> L
    L --> C[celulas.py<br/>desenho das células]
    L --> S[/Imagem JPG e anotações JSON/]
```

| Arquivo | Responsabilidade |
|---|---|
| `main.py` | Entrada do programa e argumentos da linha de comando |
| `laminas/lamina.py` | Lê e valida os perfis, posiciona as células, compõe o campo, simula a óptica e grava os arquivos |
| `laminas/celulas.py` | Desenha hemácias, inclusões, leucócitos, plaquetas e parasitas |
| `laminas/doencas.json` | Perfis das condições |
| `laminas/gui.py` | Janela, histórico, estatísticas e geração em segundo plano |
| `laminas/visor.py` | Visor com zoom e barra de escala |
| `laminas/estilo.qss`, `laminas/icones/` | Aparência da interface |
| `construir.py` | Gera o executável do sistema atual |
| `executaveis/` | Criada por `construir.py`; os programas prontos estão em [Releases](https://github.com/evandrosantos-codes/gerador-laminas-hematologicas/releases/latest) |
| `tests/` | Testes automáticos do motor e da interface |
| `docs/` | Imagens desta página |

**Decisões de projeto**

- **Medidas em micrômetros.** As células são definidas no tamanho físico e convertidas em pixels só ao desenhar (11,0 px/µm em 100x e 4,6 px/µm em 40x). Por isso a barra de escala corresponde à imagem e os dois aumentos usam o mesmo desenho.
- **Condições como dados.** Cada perfil informa apenas o que muda em relação ao `normal`. Nomes desconhecidos são recusados na leitura.
- **Um único gerador aleatório por lâmina.** Todos os sorteios partem da seed, o que torna o resultado reproduzível.
- **Geração fora da linha principal da interface.** A janela continua respondendo, e uma lâmina em andamento termina antes de o programa fechar.

## Como a lâmina é gerada

1. **Perfil e contagens.** As quantidades do perfil valem para um campo de 1600 × 1000 pixels em 100x e são ajustadas à área pedida.
2. **Posições.** Os leucócitos reservam espaço primeiro. As hemácias partem de uma grade hexagonal perturbada, com regiões mais cheias e mais vazias, e se afastam até encostar. Cerca de um quinto fica parcialmente sobreposto. Rouleaux e aglutinação substituem parte delas por pilhas ou grupos.
3. **Hemácias.** Cada uma tem contorno irregular, variação de cor e textura e halo central conforme a palidez do perfil. Células encostadas se achatam no contato e sobreposições escurecem, como na luz transmitida. Cada célula tem também um foco um pouco diferente.
4. **Leucócitos, plaquetas e parasitas.** Os núcleos recebem cromatina com grumos e membrana, e o citoplasma recebe grânulos quando o tipo celular os tem.
5. **Coloração.** A opção escolhida altera a densidade óptica de cada canal de cor.
6. **Óptica e sensor.** São aplicados halo de refração, precipitado de corante, perda de foco nas bordas, contraste local, aberração cromática, vinheta e ruído.

## Criar ou ajustar uma condição

Acrescente um item à lista `diseases` de `laminas/doencas.json`. O bloco `lamina` só precisa do que muda em
relação ao perfil `normal`:

```json
{
  "code": "minha_condicao",
  "label": "Minha condição",
  "notes": "Texto mostrado na interface.",
  "lamina": {
    "hemacias": {"normal": 0.8, "codocito": 0.2},
    "diametro": 6.8,
    "plaquetas": [15, 28]
  }
}
```

| Parâmetro | Significado |
|---|---|
| `hemacias` | Proporção de cada tipo de hemácia |
| `diametro`, `cv` | Diâmetro médio (µm) e coeficiente de variação |
| `palidez` | Fração do raio ocupada pelo halo central |
| `densidade` | Densidade de hemácias em relação ao normal |
| `arranjo` | `null`, `"rouleaux"` ou `"aglutinacao"` |
| `inclusoes` | Fração de hemácias com cada inclusão |
| `leucocitos`, `n_leucocitos` | Proporção dos tipos e faixa de quantidade por campo |
| `plaquetas`, `plaqueta_um` | Faixa de quantidade por campo e diâmetro (µm) |
| `agregados`, `tripanossomas` | Faixa de quantidade por campo |

<details>
<summary>Tipos de célula aceitos</summary>

- **Hemácias:** `normal`, `esferocito`, `eliptocito`, `ovalocito`, `drepanocito`, `codocito`, `estomatocito`, `dacriocito`, `esquizocito`, `equinocito`, `acantocito`, `mordida`, `bolha`, `policromatica`, `densa`
- **Leucócitos:** `neutrofilo`, `bastonete`, `hipersegmentado`, `toxico`, `pseudo_pelger`, `eosinofilo`, `basofilo`, `linfocito`, `linfocito_reativo`, `monocito`, `blasto`
- **Inclusões:** `howell_jolly`, `pontilhado`, `plasmodium_anel`, `plasmodium_trofozoito`, `plasmodium_gametocito`, `babesia`

</details>

## Testes

```bash
python -m unittest
```

Os testes conferem se todas as condições geram imagem, se o achado característico aparece, se a mesma seed
repete a lâmina, se perfis inválidos são recusados e se a interface gera, salva, exporta e mantém o histórico.

## Gerar os executáveis

No sistema para o qual o programa será gerado:

```bash
pip install -r requirements.txt pyinstaller
python construir.py
```

O resultado fica em `executaveis/`.

## Limitações

- O realismo foi avaliado apenas por inspeção visual. Não houve comparação quantitativa com lâminas reais nem avaliação por hematologistas.
- As proporções e contagens são ilustrativas e não substituem valores de referência clínicos.
- Os perfis mostram quadros típicos. Não representam estágios, associações entre doenças nem variação entre laboratórios.
- A condição leucemia aguda não separa os subtipos. Alguns blastos têm bastonete de Auer, achado da linhagem mieloide.
- Corpos de Heinz não são desenhados, pois exigem coloração supravital.
- Não há evidência de que modelos treinados só com estas imagens funcionem em lâminas reais.

## Licença

Copyright (c) 2026 Evandro Santos. Todos os direitos reservados. Veja as condições em [LICENSE](LICENSE).

Os executáveis gerados a partir desta versão incluem o Qt for Python (PySide6), distribuído sob a LGPL v3. Os publicados antes foram feitos com PyQt6 e seguem a GPL v3.

</div>
