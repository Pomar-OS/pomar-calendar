🇧🇷 Português · [🇺🇸 English](README.en.md)

# Pomar Calendário

O Calendário do macOS: dia, semana, mês e ano, feriados do Brasil, alertas e arquivos .ics.

Faz parte do **[Pomar OS](https://github.com/Pomar-OS/pomar-os)**, que dá o jeito do Mac a qualquer computador com Ubuntu 24.04, principalmente aos Macs antigos. O desenvolvimento acontece no `pomar-os`; este repositório é uma cópia sincronizada a cada versão, para quem quer estudar ou reaproveitar só este programa.

![Calendário](https://raw.githubusercontent.com/Pomar-OS/pomar-os/main/docs/imagens/calendario-semana.webp)

## O que faz

- Dia (⌘1), Semana (⌘2), Mês (⌘3) e Ano (⌘4), Hoje (⌘T), mini-mês e calendários coloridos na lateral
- Crie com duplo clique ou arrastando na grade; arraste para mover e puxe a borda para mudar a duração
- Título, local, dia inteiro, repetir, alerta, calendário e notas; eventos repetidos perguntam "só este" ou "todos"
- Feriados do Brasil calculados no próprio computador, com Carnaval, Páscoa e Corpus Christi
- Alertas com o app fechado (Adiar 5 min) e os próximos eventos no widget da Central de Notificações
- Um arquivo .ics por calendário; importa e exporta .ics, inclusive o do Google Agenda. Busca com ⌘F

## Atalhos

| Atalho | O que faz |
|---|---|
| ⌘1 / ⌘2 / ⌘3 / ⌘4 | Dia / Semana / Mês / Ano |
| ⌘T | hoje |
| ⌘← / ⌘→ | período anterior / seguinte |
| ⇧⌘T | ir para a data |
| ⌘N | novo evento |
| ⌥⌘N | novo calendário |
| ⇧⌘I | importar .ics |
| ⌘F | buscar |
| ⌫ | apagar o evento |

## Usar

O jeito mais simples é instalar o Pomar OS inteiro: veja o [guia de instalação](https://github.com/Pomar-OS/pomar-os/blob/main/docs/INSTALAR.md).

Para estudar ou rodar só este programa num Ubuntu 24.04 com KDE Plasma 5, o código está em `src/` (com `src/comum/`, a biblioteca comum dos apps). As dependências de cada app estão na etapa `75-macos.sh` do pomar-os.

Os nomes que aparecem na tela vêm do pacote de marca (`src/comum/marca.py`).

## Testes

Os arquivos `teste_*.py` rodam sem tela (`QT_QPA_PLATFORM=offscreen`), com dados e serviços falsos.

## Licença e autores

GPL-3.0. Criado por **Alan Grossi** e **Claude** (Anthropic), 2026.

