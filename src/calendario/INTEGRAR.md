# Integrar: Calendário (app, serviço de alertas e o widget da Central)

Tudo do app está em `scripts/remote/arquivos/calendario/`. Fora desta pasta mudei só
`notificacoes/notificacoes.py` e `notificacoes/teste_notificacoes.py` (seção 2, junto com o Relógio).
"Calendário" é o nome do próprio macOS em português: vale para as duas marcas, sem chave no pacote de marca.

## 1. Instalação (75-macos.sh)

Depois de instalar os apps do macOS (antes do bloco "7) Aplica agora na sessão aberta"):

```bash
# Calendário (estilo macOS), o serviço de alertas (systemd --user, ligado com --global) e a loja compartilhada
# com o widget Calendário da Central (/usr/local/share/pomar/calendario/calendario_dados.py + ics.py)
bash "$ARQ/calendario/instalar.sh" "$DESKTOP_USER" || aviso "Calendário não instalado"
```

No bloco "7) Aplica agora na sessão aberta", depois de `sess systemctl --user daemon-reload || true`:

```bash
  sess systemctl --user restart macbook-calendario-avisos.service || aviso "Calendário: serviço de alertas não iniciou"
```

No bloco `--remover`:

```bash
  bash "$ARQ/calendario/instalar.sh" --remover || true
```

Sem pacote novo (`python3-pyqt5` com QtDBus; `zoneinfo` é da biblioteca padrão). O `instalar.sh` roda o
`py_compile`, registra o `.desktop` com `MimeType=text/calendar` (`update-desktop-database`: "Abrir com" um `.ics` importa; para ser o padrão, `xdg-mime default macbook-calendario.desktop text/calendar` no 70-usuario.sh, se quiserem) e faz o `systemctl --global enable`.

## 2. Mudança fora da pasta: notificacoes/ (mínima, testada)

`notificacoes/notificacoes.py`:
- nova `loja_calendario()`: carrega `/usr/local/share/pomar/calendario/calendario_dados.py` (ou `POMAR_CALENDARIO_LIB`;
  vazia desliga), como a `loja_lembretes()`. Sem o app, o widget fica exatamente como antes (só o mês);
- `Calendario(hoje=None, loja=None)`: com a loja, embaixo do mês aparecem os próximos 3 eventos (hoje e os
  próximos 7 dias, feriados incluídos) com a cor do calendário e "Hoje, 10:00–12:00"; sem eventos, "Nenhum evento
  nos próximos dias". O widget cresce o necessário. Clicar num evento abre `macbook-calendario --data AAAA-MM-DD`.
  A loja recarrega sozinha quando os `.ics` mudam (a cada vez que a Central abre).
- O `Painel` cria `Calendario(loja=loja_calendario())`.

`notificacoes/teste_notificacoes.py`: `POMAR_CALENDARIO_LIB=''` no topo (os casos antigos não mudam) e o caso
novo `calendario_mostra_os_eventos_do_app` (usa a pasta `calendario/` ao lado, ou a instalada). Resultado:
servidor 21/22 (a falha é a antiga "monitor ve notify num barramento particular", falta `dbus.mainloop.pyqt5`
no servidor); VM 22/22.

## 3. Dock e Colheita (fora desta pasta; não editei)

Proposta: na Dock padrão (`70-usuario.sh`, linha do `for a in arquivos macbook-launchpad ...`), o Calendário logo
depois de `macbook-notas`, como no Mac (Notas, Lembretes e Calendário juntos):

```
... macbook-lembretes macbook-notas macbook-calendario org.kde.okular ...
```

`macos/launchpad.py`, lista `PRIMEIRA`: `'macbook-calendario.desktop'` depois de `'macbook-lembretes.desktop'`.

## 4. Testes (85-testes.sh)

```bash
teste_app "Calendário"           calendario/teste_calendario.py /usr/local/bin/macbook-calendario
```

Checagens:

```bash
chk "Calendário: serviço de alertas ativo" "sess systemctl --user is-active --quiet macbook-calendario-avisos.service"
chk "Calendário: abre .ics"                "grep -q 'text/calendar=.*macbook-calendario.desktop' /usr/local/share/applications/mimeinfo.cache"
```

Capturas:

```bash
  app 47-calendario-semana       macbook-calendario --semana
  app 47b-calendario-mes         macbook-calendario --mes
  app 47c-calendario-ano         macbook-calendario --ano
```

## 5. docs/DECISOES.md

| Data | Decisão | Motivo |
|---|---|---|
| 2026-12-24 | Calendário próprio (`macbook-calendario`, PyQt5) em vez do KOrganizer/Merkuro | Esses puxam o Akonadi (banco, vários processos) e não têm o visual do Mac. O nosso desenha Dia/Semana/Mês/Ano, mini-mês e calendários coloridos, cria e muda eventos arrastando, e guarda **um `.ics` por calendário** (RFC 5545) em `~/.local/share/pomar/calendario`: legível, copiável, importa o `.ics` do Google |
| 2026-12-24 | Feriados do Brasil calculados localmente (Páscoa de Meeus/Jones/Butcher: Carnaval, Sexta Santa, Corpus Christi) | Sem rede e sem assinatura de calendário; Consciência Negra nacional a partir de 2024 (Lei 14.759/2023) |
| 2026-12-24 | Alertas por um serviço leve da sessão (`macbook-calendario-avisos`, systemd --user, só QtCore+QtDBus) | Avisa com o app fechado; dorme até o próximo alerta (máx. 60 s) e acorda quando os arquivos mudam; a notificação é a do sistema, com Adiar 5 min |
| 2026-12-24 | CalDAV/Google fora desta versão; gancho `Loja.sincronizar()` | Sincronizar com segurança pede conta, OAuth e resolução de conflitos; por ora o Google entra por exportar/importar `.ics` |

## 6. scripts/publicar/apps.py

```python
    dict(repo='pomar-calendar', nome='Calendário', en='Calendar', pagina='calendario',
         papel='Calendário', papel_en='Calendar',
         fontes=['calendario'], bin='macbook-calendario',
         imagens=['calendario-semana', 'calendario-mes', 'calendario-ano'],
         resumo='O Calendário do macOS: dia, semana, mês e ano, feriados do Brasil, alertas e arquivos .ics.',
         resumo_en='The macOS Calendar: day, week, month and year views, Brazilian holidays, alerts and .ics files.',
         itens=['Dia (⌘1), Semana (⌘2), Mês (⌘3) e Ano (⌘4), Hoje (⌘T), mini-mês e calendários coloridos na lateral',
                'Crie com duplo clique ou arrastando na grade; arraste para mover e puxe a borda para mudar a duração',
                'Título, local, dia inteiro, repetir, alerta, calendário e notas; eventos repetidos perguntam "só este" ou "todos"',
                'Feriados do Brasil calculados no próprio computador, com Carnaval, Páscoa e Corpus Christi',
                'Alertas com o app fechado (Adiar 5 min) e os próximos eventos no widget da Central de Notificações',
                'Um arquivo .ics por calendário; importa e exporta .ics, inclusive o do Google Agenda. Busca com ⌘F'],
         itens_en=['Day (⌘1), Week (⌘2), Month (⌘3) and Year (⌘4), Today (⌘T), a mini-month and colored calendars in the sidebar',
                   'Create by double-clicking or dragging on the grid; drag to move and pull the edge to change the duration',
                   'Title, location, all-day, repeat, alert, calendar and notes; repeating events ask "this event" or "all events"',
                   'Brazilian holidays computed on your computer, including Carnival, Easter and Corpus Christi',
                   'Alerts with the app closed (Snooze 5 min) and upcoming events in the Notification Center widget',
                   'One .ics file per calendar; imports and exports .ics, including Google Calendar files. Search with ⌘F'],
         atalhos=[('⌘1 / ⌘2 / ⌘3 / ⌘4', 'Dia / Semana / Mês / Ano', 'Day / Week / Month / Year'),
                  ('⌘T', 'hoje', 'today'), ('⌘← / ⌘→', 'período anterior / seguinte', 'previous / next period'),
                  ('⇧⌘T', 'ir para a data', 'go to date'), ('⌘N', 'novo evento', 'new event'),
                  ('⌥⌘N', 'novo calendário', 'new calendar'), ('⇧⌘I', 'importar .ics', 'import .ics'),
                  ('⌘F', 'buscar', 'search'), ('⌫', 'apagar o evento', 'delete the event')]),
```

EQUIVALENCIAS (macOS → Pomar):

| pt | en |
|---|---|
| Calendário → Calendário (`macbook-calendario`) | Calendar → Calendário (`macbook-calendario`) |
| Calendário ▸ Visualizar ▸ Dia/Semana/Mês/Ano → as mesmas vistas (⌘1–⌘4) | Calendar ▸ View ▸ Day/Week/Month/Year → the same views (⌘1–⌘4) |
| Calendário ▸ Arquivo ▸ Importar/Exportar → Importar (⇧⌘I) e Exportar `.ics` | Calendar ▸ File ▸ Import/Export → Importar (⇧⌘I) and Exportar `.ics` |
| Calendário ▸ Contas (iCloud, Google, CalDAV) → ainda não; importar o `.ics` do Google | Calendar ▸ Accounts (iCloud, Google, CalDAV) → not yet; import the Google `.ics` |
| Calendário ▸ Feriados → "Feriados do Brasil" calculado no computador | Calendar ▸ Holidays → "Feriados do Brasil", computed locally |
| Central de Notificações ▸ widget Calendário (Próximo) → widget Calendário com os próximos eventos | Notification Center ▸ Calendar widget (Up Next) → Calendário widget with upcoming events |
