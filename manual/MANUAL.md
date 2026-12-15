# Manual de uso — CMIV → Anki

Guia prático para transformar o PDF **“Texto linha a linha”** do Curso de Inglês Mairo Vergara (CMIV/CIMV 5.0) e a pasta de MP3s em cartas do Anki.

---

## 1. O que este projeto faz

O CMIV → Anki:

1. Lê o PDF da aula (texto linha a linha).
2. Extrai pares **inglês → português**.
3. Casa cada frase com o arquivo `.mp3` correspondente (correspondência aproximada).
4. Gera cartas no modelo **Básico** do Anki, com áudio na frente.

Há duas formas de uso:

| Forma | Quando usar |
|-------|-------------|
| **Interface gráfica (GUI)** | Uso diário no Mac — recomendado |
| **Linha de comando (CLI)** | Automação, scripts ou terminal |

---

## 2. Formato das cartas

| Campo | Conteúdo |
|-------|----------|
| **Frente** | `[sound:arquivo.mp3]` + frase em inglês |
| **Verso** | Tradução em português; se houver nota, ela começa em linhas abaixo (`Nota:` + texto) |
| **Tags** | Nenhuma por padrão (opcional) |
| **Deck** | `CIMV 5.0` (pode mudar) |
| **Modelo** | `Básico` (campos `Frente` / `Verso`) |

> Notas da plataforma do curso **não** vêm no PDF. Na **GUI**, você pode acrescentar notas **manuais** por carta na pré-visualização (opcional; nem todas as frases precisam).

---

## 3. Requisitos

Antes de começar, confira:

- **Python 3.10 ou superior**
- **Anki** instalado e aberto (só para criar cartas de verdade)
- Add-on **AnkiConnect** — código na loja: `2055492159`
- Dependências Python: `pdfplumber`, `requests`, `customtkinter`

### Instalar o AnkiConnect

1. Abra o Anki.
2. Vá em **Ferramentas → Complementos → Obter complementos…**
3. Cole o código: `2055492159`
4. Reinicie o Anki.

---

## 4. Instalação do projeto

No terminal, na pasta do repositório:

```bash
cd /caminho/do/cimv-anki
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

Alternativa mínima:

```bash
pip install -r requirements.txt
pip install -e .
```

Depois da instalação, ficam disponíveis os comandos:

- `cmiv-anki` — CLI
- `cmiv-anki-gui` — interface gráfica

---

## 5. Uso pela interface gráfica (recomendado)

### 5.1 Abrir a janela

Com o ambiente virtual ativado:

```bash
python -m cmiv_anki.gui
```

Ou:

```bash
cmiv-anki-gui
```

### 5.2 Layout da janela

- **Header**: título, status do AnkiConnect (passe o mouse para ver a URL) e **Ir para o Anki**.
- **01 Arquivos e baralho** (esquerda): PDF, pasta de áudios, baralho, opção de pular sem áudio.
- **02 Pré-visualização** (direita): lista de cartas + campo de nota da carta selecionada.
- **Rodapé**: status do fluxo e botões **Exportar .txt**, **Criar no Anki**, **Pré-visualizar**.

### 5.3 Fluxo passo a passo

1. **PDF** — **Selecionar PDF** e escolha o *Texto linha a linha* da aula.
2. **Áudios** — **Selecionar áudios** e escolha a pasta com os `.mp3` da mesma aula.
3. **Baralho de destino** — escolha no combo (lista do Anki via AnkiConnect) ou digite um nome novo (ex.: `CIMV 5.0::Jack Hannaford`).
4. (Opcional) Marque **Pular cartas sem áudio correspondente**.
5. Clique em **Pré-visualizar**.
6. Na prévia, clique numa carta para:
   - **Editar** inglês, português e nota (barra de formatação estilo Anki: negrito, itálico, cores, listas, alinhamento…);
   - Preencher **Nota (opcional)** — no verso fica **abaixo** do português;
   - **Ouvir** o MP3 casado (▶ Ouvir);
   - **Excluir** a carta se não quiser importá-la.

   **Atalhos nos campos EN / PT / Nota** (⌘ = Command no Mac; Ctrl no Windows/Linux):

   | Ação | Mac | Windows / Linux |
   |------|-----|-----------------|
   | Selecionar tudo / copiar / cortar / colar | ⌘A / ⌘C / ⌘X / ⌘V | Ctrl+A / C / X / V |
   | Colar sem formatação | ⌘⇧V | Ctrl+Shift+V |
   | Desfazer / refazer | ⌘Z / ⌘⇧Z | Ctrl+Z / Ctrl+Y ou Ctrl+Shift+Z |
   | Negrito / itálico / sublinhado | ⌘B / ⌘I / ⌘U | Ctrl+B / I / U |
   | Localizar / substituir | ⌘F / ⌘H | Ctrl+F / Ctrl+H |
7. Escolha uma das saídas:
   - **Exportar .txt** — gera arquivo para importar no Anki sem AnkiConnect.
   - **Criar no Anki** — detecta modelo/campos no Anki, envia áudios e cria as cartas (Anki precisa estar aberto).

> O PDF “Texto linha a linha” pode trazer depois uma seção **Texto para treinamento** (texto contínuo). Essa seção é **ignorada** na extração — só entram os pares linha a linha.

### 5.4 Botões da interface

| Botão | Função |
|-------|--------|
| **Pré-visualizar** | Lê o PDF e casa áudios **offline** (não altera o Anki) |
| **Exportar .txt** | Salva arquivo tab-separated para **Arquivo → Importar** no Anki |
| **Criar no Anki** | Detecta modelo/campos, cria deck/cartas e envia MP3s via AnkiConnect |
| **Ir para o Anki** | Abre o aplicativo Anki (configure decks/modelos lá) |

Os botões **Exportar** e **Criar no Anki** só ficam ativos depois de uma pré-visualização bem-sucedida.

### 5.5 Conexão e modelo (automáticos)

- A URL do AnkiConnect (`http://127.0.0.1:8765`) aparece ao passar o mouse no **status** do header.
- Ao **Criar no Anki**, o app detecta o modelo (`Básico` / `Basic` ou o primeiro disponível) e os campos de frente/verso.
- Configure baralhos e modelos no próprio Anki (**Ir para o Anki**); a CLI ainda aceita `--anki-url`, `--model`, `--front-field`, `--back-field` e `--tags` se precisar.

### 5.6 Preferências lembradas

Últimos caminhos, deck e opções ficam salvos em:

```text
~/.config/cmiv-anki/ui.json
```

Assim, na próxima abertura, PDF, pasta de áudios e deck já aparecem preenchidos.

---

## 6. Uso pela linha de comando (CLI)

Ative o ambiente virtual e use `python -m cmiv_anki` ou `cmiv-anki`.

### 6.1 Pré-visualização offline (recomendado primeiro)

Não chama o AnkiConnect — só mostra o plano de casamento:

```bash
python -m cmiv_anki \
  --pdf "Jack_Hannaford_Part05_Texto.pdf" \
  --audio-dir "./audios" \
  --deck "CIMV 5.0::Jack Hannaford" \
  --dry-run
```

### 6.2 Criar cartas no Anki

Com o **Anki aberto** e o AnkiConnect ativo:

```bash
python -m cmiv_anki \
  --pdf "Jack_Hannaford_Part05_Texto.pdf" \
  --audio-dir "./audios" \
  --deck "CIMV 5.0::Jack Hannaford"
```

### 6.3 Exportar `.txt` (sem AnkiConnect)

```bash
python -m cmiv_anki \
  --pdf "aula.pdf" \
  --audio-dir "./audios" \
  --deck "CIMV 5.0::Minha Aula" \
  --dry-run \
  --export-txt "./exports/aula.txt"
```

Depois, no Anki: **Arquivo → Importar** e selecione o `.txt`.  
Os MP3s precisam estar (ou ser copiados) na pasta de mídia do Anki.

### 6.4 Opções da CLI

| Opção | Descrição |
|-------|-----------|
| `--pdf` | Caminho do PDF (obrigatório) |
| `--audio-dir` | Pasta com os `.mp3` (obrigatório) |
| `--deck` | Nome do deck (padrão: `CIMV 5.0`) |
| `--dry-run` | Só pré-visualiza; zero escrita no Anki |
| `--export-txt PATH` | Gera arquivo de importação |
| `--tags tag1 tag2` | Tags das notas |
| `--anki-url URL` | URL do AnkiConnect |
| `--model NOME` | Modelo de nota |
| `--front-field` / `--back-field` | Nomes dos campos |
| `--skip-unmatched` | Não cria carta sem áudio casado |

---

## 7. Como interpretar o resultado

Ao final (GUI ou CLI), o resumo traz:

| Indicador | Significado |
|-----------|-------------|
| **Frases encontradas** | Pares EN→PT lidos do PDF |
| **Áudios casados** | Frases com MP3 correspondente |
| **Sem áudio** | Frase sem arquivo casado |
| **Confiança baixa** | Casamento possível, mas incerto — revise |
| **Puladas** | Cartas ignoradas (ex.: com `--skip-unmatched`) |
| **Cartas criadas** | Notas efetivamente enviadas ao Anki |
| **Exportadas** | Linhas gravadas no `.txt` |

Avisos de confiança baixa aparecem na pré-visualização — vale conferir antes de criar no Anki.

---

## 8. Fluxo recomendado (checklist)

1. Baixe o PDF *Texto linha a linha* e os MP3s da aula.
2. Instale o projeto (seção 4) e o AnkiConnect (seção 3).
3. Abra a GUI ou use a CLI com `--dry-run`.
4. Confira casamentos e avisos.
5. Crie no Anki **ou** exporte `.txt` e importe manualmente.
6. Abra o deck no Anki e teste o áudio em algumas cartas.

---

## 9. Solução de problemas

### “AnkiConnect não responde” / falha ao criar

- O Anki está aberto?
- O add-on AnkiConnect está instalado e ativo?
- A URL está correta? Padrão: `http://127.0.0.1:8765`
- Feche e abra de novo a GUI (o status AnkiConnect é verificado na abertura).

### PDF sem pares / erro ao ler PDF

- Confirme que é o PDF **Texto linha a linha** do CMIV 5.0.
- O arquivo não está corrompido ou protegido por senha.

### Muitos “sem áudio” ou confiança baixa

- A pasta de áudios é da **mesma aula** do PDF?
- Os arquivos são `.mp3`?
- Revise a pré-visualização; use `--skip-unmatched` se quiser só cartas com áudio.

### Áudio não toca no Anki (após export `.txt`)

- No modo **Criar no Anki**, os MP3s são enviados automaticamente.
- No modo **Exportar .txt**, você precisa copiar os MP3s para a pasta de mídia do Anki (ou importar com mídia disponível).

### `customtkinter` ausente

```bash
pip install customtkinter
# ou
pip install -e .
```

---

## 10. O que não está incluído

Esta versão **não** faz:

- Login ou scraping da plataforma do curso (notas manuais na GUI são suportadas)
- Uso do add-on “Mairo Vergara - Importer” (foco é PDF + pasta de MP3s do 5.0)
- Geração de pacote `.apkg` / genanki

---

## 11. Testes (para quem desenvolve)

```bash
pip install -e ".[dev]"
pytest -q
```

---

## 12. Resumo rápido

| Quero… | Faça… |
|--------|--------|
| Usar no dia a dia | `python -m cmiv_anki.gui` |
| Só conferir o casamento | GUI → **Pré-visualizar** ou CLI com `--dry-run` |
| Acrescentar nota no verso | Após a prévia, selecione a carta e preencha **Nota (opcional)** |
| Ouvir o áudio da carta | Prévia → selecione a carta → **▶ Ouvir** |
| Editar ou excluir carta | Prévia → edite EN/PT ou clique **Excluir** |
| Criar cartas de verdade | Anki aberto → **Criar no Anki** (ou CLI sem `--dry-run`) |
| Importar sem AnkiConnect | **Exportar .txt** → Anki → **Arquivo → Importar** |

Em caso de dúvida, comece sempre pela **pré-visualização offline** antes de criar cartas no Anki.
