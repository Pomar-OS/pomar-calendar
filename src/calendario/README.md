# Calendário

O Calendário do macOS, feito para o Pomar OS (PyQt5). Binários: `macbook-calendario` (o app) e
`macbook-calendario-avisos` (o serviço de alertas da sessão).

## O que tem
- **Dia (⌘1), Semana (⌘2), Mês (⌘3) e Ano (⌘4)**; **Hoje (⌘T)**, ⌘← / ⌘→ para voltar e avançar, Ir para Data (⇧⌘T).
  A semana começa no domingo, como no Mac em português. Linha vermelha da hora atual nas vistas Dia e Semana.
- **Lateral**: os calendários com a cor e a caixa de mostrar (Casa, Trabalho, Feriados do Brasil e os criados ou
  importados; botão direito: Renomear, Cor, Exportar, Apagar) e o mês pequeno embaixo (clique vai para o dia).
- **Criar**: duplo clique na grade (Dia/Semana, 1 hora, encaixa na meia hora), arrastar na grade (de 15 em 15 min),
  duplo clique num dia do Mês (dia inteiro), duplo clique na faixa "dia inteiro", ⌘N ou o botão +.
- **Mudar**: arrastar o evento move (também para outro dia); a borda de baixo muda a duração; no Mês, arrastar
  para outro dia. ⌫ apaga. Eventos que se repetem perguntam "Só Este Evento" ou "Todos os Eventos".
- **Editor**: título, local, dia inteiro, início, término, repetir (todo dia, semana, 2 semanas, mês, ano),
  alerta (de "na hora" a "2 dias antes"; dia inteiro: "no dia às 9:00", "1 dia antes"...), calendário e notas.
- **Feriados do Brasil** calculados aqui, sem rede: Confraternização, Carnaval (segunda e terça), Quarta-feira de
  Cinzas, Sexta-feira Santa, Páscoa, Tiradentes, Dia do Trabalho, Corpus Christi, Independência, Aparecida,
  Finados, Proclamação da República, Consciência Negra (desde 2024), vésperas de Natal e Ano-Novo e Natal.
- **Buscar (⌘F)** no título, local e notas (sem acento); Enter ou clique vai ao evento.
- **Importar (⇧⌘I) e Exportar** `.ics`: o arquivo do Google Agenda (Configurações ▸ Importar e exportar) entra
  como um calendário com o nome dele; reimportar substitui pelo UID, sem duplicar. Abrir um `.ics` nos Arquivos
  também importa (text/calendar).
- **Alertas** pelo `macbook-calendario-avisos` (systemd --user, ligado para todos): dorme até o próximo alerta
  (no máximo 60 s), acorda quando os arquivos mudam e notifica pelo org.freedesktop.Notifications com
  "Adiar 5 min" e "Fechar"; clicar abre o dia do evento. Alertas perdidos até 30 min atrás ainda aparecem.
- **Central de Notificações**: o widget Calendário mostra os próximos 3 eventos (hoje e os próximos dias).
- Claro/escuro seguem `~/.config/macbook-aparencia` na hora.

## Dados
Um arquivo iCalendar por calendário em `~/.local/share/pomar/calendario/<id>.ics` (RFC 5545: VEVENT, RRULE
diária/semanal/mensal/anual com INTERVAL, COUNT, UNTIL, BYDAY, BYMONTHDAY, BYMONTH; EXDATE; RECURRENCE-ID; VALARM;
TZID e UTC; linhas dobradas; propriedades desconhecidas são preservadas). Nome, cor e visibilidade em
`calendarios.json`. Gravação atômica (temporário + fsync + troca).

## Sincronização online
CalDAV/Google **ainda não** (fora do escopo desta versão). O gancho é `Loja.sincronizar()` em
`calendario_dados.py`: um provedor futuro baixa e envia os `.ics` de cada calendário com os mesmos UIDs e chama
`Loja.importar(texto, cid)`. Hoje dá para trazer a agenda do Google exportando o `.ics` e importando aqui.

## Arquivos
- `calendario.py` → `/usr/local/bin/macbook-calendario` (janela, vistas desenhadas, editor, menus)
- `avisos.py` → `/usr/local/bin/macbook-calendario-avisos`; `macbook-calendario-avisos.service`
- `calendario_dados.py`, `ics.py` → `/usr/local/share/pomar/calendario/` (sem Qt; a Central usa)
- `macbook-calendario.desktop`, `macbook-calendario.svg`, `instalar.sh` (root: `instalar.sh [usuário]`, `--remover`)
- `teste_calendario.py`: `python3 teste_calendario.py [/usr/local/bin/macbook-calendario]` (offscreen)

Opções: `--dia`, `--semana`, `--mes`, `--ano`, `--data AAAA-MM-DD`, `--novo`, `arquivo.ics` (importa), `--version`.
