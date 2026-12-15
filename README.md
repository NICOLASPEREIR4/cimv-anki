# CMIV → Anki

CLI e **interface gráfica** (CustomTkinter) locais em Python que transformam o PDF **“Texto linha a linha”** do Curso de Inglês Mairo Vergara (CMIV/CIMV 5.0) + pasta de MP3s em cartas do Anki (modelo **Básico**), via [AnkiConnect](https://ankiweb.net/shared/info/2055492159).

## Formato das cartas

| Campo | Conteúdo |
|-------|----------|
| **Frente** | `[sound:arquivo.mp3]` + frase em inglês |
| **Verso** | Tradução em português |
| **Tags** | Nenhuma por padrão (`--tags` opcional) |
| **Deck** | `CIMV 5.0` (configurável) |

> Notas extras da plataforma **não** vêm no PDF e não são importadas nesta versão.

## Requisitos

- Python 3.10+
- Anki aberto (apenas no modo de criação real)
- Add-on **AnkiConnect** — código `2055492159`
- Dependências: `pdfplumber`, `requests`, `customtkinter`

## Instalação

```bash
cd /caminho/do/repo
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
# ou: pip install -r requirements.txt && pip install -e .
```

## Interface gráfica (recomendado no Mac)

```bash
python -m cmiv_anki.gui
# ou, após install: cmiv-anki-gui
```

Na janela: escolha o PDF e a pasta de MP3s → **Pré-visualizar** (offline) → revise o casamento (e notas manuais opcionais) → **Exportar .txt** e/ou **Criar no Anki**.

- Pré-visualizar **não** fala com o AnkiConnect.
- Modelo e campos das cartas são detectados automaticamente no Anki ao **Criar no Anki**.
- **Ir para o Anki** abre o app; passe o mouse no status AnkiConnect para ver a URL.
- Na prévia: editar EN/PT, nota multilinha, **ouvir** o áudio e **excluir** cartas.
- A seção “Texto para treinamento” do PDF é ignorada (só o “linha a linha”).
- Últimos caminhos/deck ficam lembrados em `~/.config/cmiv-anki/ui.json`.

## Uso via CLI

### Pré-visualização offline (recomendado primeiro)

`--dry-run` **não** chama o AnkiConnect (sem `createDeck`, `storeMediaFile` nem `addNote`):

```bash
python -m cmiv_anki \
  --pdf "Jack_Hannaford_Part05_Texto.pdf" \
  --audio-dir "./audios" \
  --deck "CIMV 5.0::Jack Hannaford" \
  --dry-run
```

### Importar no Anki (Anki aberto + AnkiConnect)

```bash
python -m cmiv_anki \
  --pdf "Jack_Hannaford_Part05_Texto.pdf" \
  --audio-dir "./audios" \
  --deck "CIMV 5.0::Jack Hannaford"
```

Também funciona o console script `cmiv-anki` após `pip install -e .`.

### Exportar `.txt` tab-separated (fallback sem AnkiConnect)

```bash
python -m cmiv_anki \
  --pdf "aula.pdf" \
  --audio-dir "./audios" \
  --deck "CIMV 5.0::Minha Aula" \
  --dry-run \
  --export-txt "./exports/aula.txt"
```

Importe o `.txt` no Anki: **Arquivo → Importar**. Os MP3s precisam estar (ou ser copiados) na pasta de mídia do Anki.

### Opções úteis

| Opção | Descrição |
|-------|-----------|
| `--tags tag1 tag2` | Tags opcionais (vazio por padrão) |
| `--anki-url URL` | URL do AnkiConnect (padrão `http://127.0.0.1:8765`) |
| `--model NOME` | Modelo de nota (padrão `Básico`) |
| `--front-field` / `--back-field` | Nomes dos campos (padrão `Frente` / `Verso`) |
| `--skip-unmatched` | Não cria carta sem áudio casado |
| `--export-txt PATH` | Gera arquivo de importação Anki |

## Como funciona

1. Extrai pares EN→PT do PDF com heurísticas de idioma.
2. Lista os `.mp3` e casa cada frase com o nome do arquivo (fuzzy + avisos de baixa confiança).
3. Em dry-run / export: só mostra o plano (e grava `.txt` se pedido).
4. Em modo real: envia áudios (`storeMediaFile`) e cria notas (`addNote`).

Ao final imprime: **casados / sem áudio / confiança baixa / puladas / criadas**.

## Testes

```bash
pip install -e ".[dev]"
pytest -q
```

## Fora de escopo

- Login/scraping da plataforma do curso
- Add-on “Mairo Vergara - Importer” (não cobre PDF + ZIP separados do 5.0)
- Geração de `.apkg` / genanki
