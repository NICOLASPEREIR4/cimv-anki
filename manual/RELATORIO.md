# Relatório do projeto — CMIV → Anki

Documento que descreve **tudo o que o projeto faz**: propósito, fluxo, módulos, interface, CLI, saídas e limites.

---

## 1. Propósito

**CMIV → Anki** é uma ferramenta local em Python (CLI + interface gráfica) que transforma o material do **Curso de Inglês Mairo Vergara (CMIV/CIMV 5.0)** em cartas do Anki.

Entradas típicas:

- PDF **“Texto linha a linha”** da aula
- Pasta com os arquivos **`.mp3`** da mesma aula

Saídas:

- Cartas no modelo **Básico** do Anki (frente com áudio + inglês; verso com português e nota opcional), via **AnkiConnect**
- Ou arquivo **`.txt`** tab-separated para importar manualmente no Anki

Não faz login/scraping da plataforma do curso; não gera `.apkg`; não usa o add-on “Mairo Vergara - Importer”.

---

## 2. Formato das cartas geradas

| Campo | Conteúdo |
|-------|----------|
| **Frente** | `[sound:arquivo.mp3]` + frase em inglês (HTML possível se houver formatação na GUI) |
| **Verso** | Tradução em português; se houver nota, abaixo com rótulo `Nota:` |
| **Tags** | Nenhuma por padrão (opcional na CLI) |
| **Deck** | Padrão `CIMV 5.0` (configurável; hierarquia tipo `CIMV 5.0::Jack Hannaford`) |
| **Modelo** | Preferência por `Básico` / `Basic`; na GUI/criação, o app pode **detectar** modelo e campos automaticamente |

Notas da plataforma **não** vêm no PDF. Na **GUI**, o usuário pode acrescentar **notas manuais** por carta na pré-visualização.

---

## 3. Fluxo geral (pipeline)

1. **Extrair** pares inglês → português do PDF (`pdf_extract`)
2. **Listar** MP3s e **casar** cada frase com o melhor arquivo (`audio_match` — similaridade fuzzy + níveis de confiança)
3. **Montar** o plano de cartas (`pipeline`: frente, verso, skip opcional)
4. **Revisar** (GUI) ou só imprimir (CLI `--dry-run`)
5. **Exportar** `.txt` e/ou **criar** no Anki (`export_txt` / `anki_client` + `storeMediaFile` + `addNote`)

Resumo final típico: frases encontradas, áudios casados, sem áudio, confiança baixa, puladas, criadas, exportadas.

---

## 4. O que cada parte do código faz

### Núcleo (`src/cmiv_anki/`)

| Módulo | Função |
|--------|--------|
| `pdf_extract.py` | Lê o PDF com `pdfplumber`; limpa cabeçalhos/lixo; para na seção **“Texto para treinamento”** (ignorada); classifica linhas EN/PT por heurísticas e monta `PhrasePair` |
| `audio_match.py` | Normaliza texto; lista `.mp3`; compara stem do arquivo com a frase; atribui score e confiança (`high` / `medium` / `low` / `none`) |
| `pipeline.py` | Orquestra validação, plano, resumo, export, criação no Anki; `build_front` / `build_back`; listagem de decks e detecção de layout de nota |
| `anki_client.py` | Cliente HTTP do AnkiConnect (ping, decks, modelos, mídia, notas) |
| `export_txt.py` | Gera `.txt` no formato de importação do Anki |
| `models.py` | Dataclasses: `PhrasePair`, `AudioMatch`, `CardPlan`, `RunSummary` |
| `cli.py` | Argumentos e saída no terminal |

### Interface gráfica (`src/cmiv_anki/gui/`)

| Módulo | Função |
|--------|--------|
| `app.py` | Janela principal (CustomTkinter): seleção de PDF/áudios, deck, prévia, edição, export/criar, preferências em `~/.config/cmiv-anki/ui.json` |
| `format_toolbar.py` | Barra de formatação estilo Anki (negrito, itálico, cores, listas, alinhamento, etc.) |
| `richtext.py` | Tags no `tk.Text`, conversão widget ↔ HTML para o Anki |
| `edit_shortcuts.py` | Atalhos: clipboard, colar sem formatação, undo/redo, B/I/U, localizar/substituir |
| `utils.py` | Truncar texto, tocar/parar áudio local na prévia |
| `workers.py` | Executa tarefas pesadas em thread para não travar a UI |
| `theme.py` | Cores/tema da interface |

### Documentação e testes

- `README.md` — visão rápida e instalação
- `manual/MANUAL.md` — guia de uso completo
- `manual/RELATORIO.md` — este relatório do que o projeto faz
- `tests/` — pytest (extração PDF, casamento de áudio, pipeline, export, Anki client mock, richtext, atalhos)

---

## 5. Interface gráfica — o que o usuário pode fazer

1. Selecionar **PDF** e pasta de **áudios**
2. Escolher ou digitar o **baralho** (combo alimentado pelo AnkiConnect, se disponível)
3. Opcionalmente marcar **pular cartas sem áudio**
4. **Pré-visualizar** (offline — não altera o Anki)
5. Na prévia, por carta:
   - Editar inglês, português e nota (rich text + toolbar + atalhos)
   - Ouvir o MP3 casado
   - Excluir a carta do plano
6. **Exportar .txt** e/ou **Criar no Anki**
7. **Ir para o Anki** (abre o app)
8. Ver status do AnkiConnect no header (URL no tooltip)

Preferências lembradas: últimos caminhos, deck e opções.

---

## 6. CLI — o que o usuário pode fazer

```bash
python -m cmiv_anki --pdf ... --audio-dir ... [--deck ...] [--dry-run] [--export-txt ...] ...
```

Opções principais: `--tags`, `--anki-url`, `--model`, `--front-field` / `--back-field`, `--skip-unmatched`, `--export-txt`, `--dry-run`.

Comandos instaláveis após `pip install -e .`: `cmiv-anki` e `cmiv-anki-gui`.

---

## 7. Requisitos técnicos

- Python **3.10+**
- Dependências: `pdfplumber`, `requests`, `customtkinter`
- Para criar cartas de verdade: **Anki aberto** + add-on **AnkiConnect** (`2055492159`), URL padrão `http://127.0.0.1:8765`

---

## 8. Fora de escopo (esta versão)

- Login ou scraping da plataforma do curso
- Integração com o importer oficial “Mairo Vergara”
- Geração de pacote `.apkg` / genanki
- Atalhos de formatação avançados além de B/I/U (cores/listas/alinhamento ficam na toolbar, não em atalho dedicado)

---

## 9. Em uma frase

O projeto **lê o PDF linha a linha do CMIV 5.0, casa cada frase com um MP3, deixa revisar e formatar na GUI (ou só planejar na CLI) e envia cartas com áudio ao Anki — ou exporta um `.txt` para importação manual.**
