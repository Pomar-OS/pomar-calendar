#!/usr/bin/env python3
"""Testes do Calendário, sem tela (offscreen), com HOME falso e relógio falso.
Uso: python3 teste_calendario.py [caminho/do/calendario]     SO=trecho filtra os casos."""
import os
import shutil
import sys
import tempfile
import traceback
from datetime import date, datetime, timedelta, timezone
from importlib.machinery import SourceFileLoader
from importlib.util import module_from_spec, spec_from_loader
from pathlib import Path

os.environ['QT_QPA_PLATFORM'] = 'offscreen'
os.environ['MACBOOK_APARENCIA'] = 'claro'
os.environ['TZ'] = 'America/Sao_Paulo'
import time as _t       # noqa: E402
_t.tzset()
BASE = Path(tempfile.mkdtemp(prefix='teste-calendario-'))
os.environ['HOME'] = str(BASE)
os.environ['XDG_CONFIG_HOME'] = str(BASE / 'config')
os.environ['XDG_DATA_HOME'] = str(BASE / 'dados')
os.environ['POMAR_CALENDARIO_DADOS'] = str(BASE / 'cal')
AQUI = Path(__file__).resolve().parent
APP = Path(sys.argv[1] if len(sys.argv) > 1 else AQUI / 'calendario.py')
for p in (str(AQUI), '/usr/local/share/pomar/calendario'):
    if os.path.isfile(os.path.join(p, 'calendario_dados.py')):
        sys.path.insert(0, p)
        break
import calendario_dados as D     # noqa: E402
import ics                       # noqa: E402

casos = []


def caso(f):
    casos.append(f)
    return f


def igual(a, b, msg=''):
    assert a == b, f'{msg} esperado {b!r}, veio {a!r}'


def loja_nova():
    shutil.rmtree(BASE / 'cal', ignore_errors=True)
    return D.Loja()


_app = None


def janela():
    global _app
    from PyQt5.QtWidgets import QApplication
    _app = QApplication.instance() or QApplication([])
    loader = SourceFileLoader('calendario_app', str(APP))
    m = module_from_spec(spec_from_loader('calendario_app', loader))
    loader.exec_module(m)
    return _app, m


# ---------------------------------------------------------------- iCalendar
@caso
def ics_ida_e_volta():
    e1 = D.novo_evento(datetime(2026, 12, 24, 19, 30), datetime(2026, 12, 24, 23, 0), 'Ceia; família, amigos')
    e1.update(local='Casa da vó\\sala', notas='Levar:\n- vinho\n- pudim ' + 'x' * 120, alerta=60,
              rrule={'freq': 'YEARLY'}, exdatas=[datetime(2027, 12, 24, 19, 30)])
    e2 = D.novo_evento(date(2026, 12, 31), date(2027, 1, 2), 'Viagem ✈ à praia', dia_todo=True)
    e2['alerta'] = -540
    e2['extra'] = ['X-DESCONHECIDO;PARAM=1:guardado', 'URL:https://exemplo.org/a']
    txt = ics.gravar([e1, e2], 'Casa', '#0A84FF', tzid='America/Sao_Paulo')
    assert all(len(l.encode()) <= 75 for l in txt.split('\r\n')), 'linhas dobradas em 75 octetos'
    assert 'SUMMARY:Ceia\\; família\\, amigos' in txt
    nome, cor, evs = ics.ler(txt)
    igual((nome, cor, len(evs)), ('Casa', '#0A84FF', 2))
    a, b = evs
    for k in ('uid', 'titulo', 'local', 'notas', 'inicio', 'fim', 'alerta', 'rrule', 'exdatas', 'dia_todo'):
        igual(a[k], e1[k], k)
    igual((b['inicio'], b['fim'], b['dia_todo'], b['alerta']), (date(2026, 12, 31), date(2027, 1, 2), True, -540))
    igual(b['extra'], e2['extra'], 'propriedades desconhecidas preservadas')
    # segunda volta idêntica (menos o DTSTAMP)
    t2 = ics.gravar(evs, 'Casa', '#0A84FF', tzid='America/Sao_Paulo')
    limpa = lambda s: [l for l in s.split('\r\n') if not l.startswith('DTSTAMP')]    # noqa: E731
    igual(limpa(t2), limpa(txt))


GOOGLE = """BEGIN:VCALENDAR\r
PRODID:-//Google Inc//Google Calendar 70.9054//EN\r
VERSION:2.0\r
CALSCALE:GREGORIAN\r
METHOD:PUBLISH\r
X-WR-CALNAME:Agenda Google\r
X-WR-TIMEZONE:America/Sao_Paulo\r
BEGIN:VTIMEZONE\r
TZID:America/Sao_Paulo\r
BEGIN:STANDARD\r
TZOFFSETFROM:-0300\r
TZOFFSETTO:-0300\r
TZNAME:-03\r
DTSTART:19700101T000000\r
END:STANDARD\r
END:VTIMEZONE\r
BEGIN:VEVENT\r
DTSTART:20261228T130000Z\r
DTEND:20261228T140000Z\r
DTSTAMP:20261224T120000Z\r
UID:abc123@google.com\r
SUMMARY:Reunião em UTC\r
END:VEVENT\r
BEGIN:VEVENT\r
DTSTART;TZID=America/New_York:20261229T090000\r
DTEND;TZID=America/New_York:20261229T100000\r
RRULE:FREQ=WEEKLY;COUNT=3;BYDAY=TU\r
UID:semanal@google.com\r
SUMMARY:Call com NY\r
DESCRIPTION:Linha 1\\nLinha 2 com uma descrição bem comprida que foi dobrada pe\r
 lo Google em setenta e cinco octetos\r
BEGIN:VALARM\r
ACTION:DISPLAY\r
TRIGGER:-P0DT0H10M0S\r
END:VALARM\r
END:VEVENT\r
BEGIN:VEVENT\r
DTSTART;TZID=America/New_York:20270105T150000\r
DTEND;TZID=America/New_York:20270105T160000\r
RECURRENCE-ID;TZID=America/New_York:20270105T090000\r
UID:semanal@google.com\r
SUMMARY:Call com NY (remarcada)\r
END:VEVENT\r
BEGIN:VEVENT\r
DTSTART;VALUE=DATE:20270101\r
DTEND;VALUE=DATE:20270102\r
UID:anonovo@google.com\r
SUMMARY:Ano-Novo\r
END:VEVENT\r
END:VCALENDAR\r
"""


@caso
def importa_arquivo_do_google():
    l = loja_nova()
    cid, n = l.importar(GOOGLE)
    igual(n, 4)
    igual(l.calendario(cid)['nome'], 'Agenda Google')
    oc = l.ocorrencias(date(2026, 12, 28), date(2027, 1, 20))
    meus = [o for o in oc if o['calendario'] == cid]
    t = {(o['titulo'], o['inicio']) for o in meus}
    assert ('Reunião em UTC', datetime(2026, 12, 28, 10, 0)) in t, 'UTC → hora local (−3)'
    assert ('Call com NY', datetime(2026, 12, 29, 11, 0)) in t, 'TZID de NY → local (+2 h no inverno de lá)'
    assert ('Call com NY (remarcada)', datetime(2027, 1, 5, 17, 0)) in t, 'exceção (RECURRENCE-ID)'
    assert ('Call com NY', datetime(2027, 1, 5, 11, 0)) not in t, 'a ocorrência original some'
    assert ('Call com NY', datetime(2027, 1, 12, 11, 0)) in t
    igual(len([o for o in meus if o['titulo'].startswith('Call')]), 3, 'COUNT=3')
    call = l.evento('semanal@google.com')
    igual(call['alerta'], 10)
    assert 'dobrada pelo Google' in call['notas'] and '\n' in call['notas']
    # reimportar o mesmo arquivo não duplica (mesmo UID)
    l.importar(GOOGLE)
    igual(len(list(l.todos(cid))), 4)
    # e grava num .ics que se lê de novo
    l2 = D.Loja()
    igual(len(list(l2.todos(cid))), 4)


@caso
def repeticoes():
    o = ics.ocorrencias
    igual(o(date(2026, 1, 31), {'freq': 'MONTHLY'}, date(2026, 6, 1)),
          [date(2026, 1, 31), date(2026, 3, 31), date(2026, 5, 31)], 'dia 31 pula os meses curtos')
    igual(o(date(2024, 2, 29), {'freq': 'YEARLY'}, date(2033, 1, 1)),
          [date(2024, 2, 29), date(2028, 2, 29), date(2032, 2, 29)])
    igual(o(datetime(2026, 12, 1, 9), {'freq': 'DAILY', 'interval': 2, 'count': 3}, datetime(2027, 1, 1)),
          [datetime(2026, 12, 1, 9), datetime(2026, 12, 3, 9), datetime(2026, 12, 5, 9)])
    igual(o(date(2026, 12, 1), {'freq': 'WEEKLY', 'byday': ['TU', 'TH'], 'until': date(2026, 12, 10)},
            date(2027, 1, 1)), [date(2026, 12, 1), date(2026, 12, 3), date(2026, 12, 8), date(2026, 12, 10)])
    igual(o(datetime(2026, 1, 1, 9), {'freq': 'MONTHLY', 'byday': ['-1FR'], 'count': 3}, datetime(2027, 1, 1)),
          [datetime(2026, 1, 30, 9), datetime(2026, 2, 27, 9), datetime(2026, 3, 27, 9)], 'última sexta')
    igual(o(date(2026, 1, 1), {'freq': 'MONTHLY', 'byday': ['2MO']}, date(2026, 3, 31)),
          [date(2026, 1, 12), date(2026, 2, 9), date(2026, 3, 9)], 'segunda segunda-feira')
    igual(o(date(2026, 1, 5), {'freq': 'WEEKLY', 'interval': 2}, date(2026, 2, 10), [date(2026, 1, 19)]),
          [date(2026, 1, 5), date(2026, 2, 2)], 'a cada 2 semanas, com EXDATE')
    igual(o(date(2026, 11, 26), {'freq': 'YEARLY', 'bymonth': [11], 'byday': ['4TH']}, date(2028, 12, 1)),
          [date(2026, 11, 26), date(2027, 11, 25), date(2028, 11, 23)], 'Ação de Graças')
    igual(ics.ler_rrule('FREQ=HOURLY'), None, 'frequência não suportada vira evento simples')
    igual(ics.ler_duracao('-P1DT9H'), -timedelta(days=1, hours=9))
    igual(ics.gravar_duracao(timedelta(minutes=-15)), '-PT15M')
    igual(ics.gravar_duracao(timedelta(hours=9)), 'PT9H')


@caso
def feriados_de_varios_anos():
    pascoas = {2000: date(2000, 4, 23), 2019: date(2019, 4, 21), 2024: date(2024, 3, 31), 2025: date(2025, 4, 20),
               2026: date(2026, 4, 5), 2027: date(2027, 3, 28), 2030: date(2030, 4, 21), 2038: date(2038, 4, 25)}
    for a, d in pascoas.items():
        igual(D.pascoa(a), d, f'Páscoa {a}')
    f26 = dict((n, d) for d, n in D.feriados(2026) if n != 'Carnaval')
    carn26 = [d for d, n in D.feriados(2026) if n == 'Carnaval']
    igual(carn26, [date(2026, 2, 16), date(2026, 2, 17)])
    igual(f26['Sexta-feira Santa'], date(2026, 4, 3))
    igual(f26['Corpus Christi'], date(2026, 6, 4))
    igual(f26['Tiradentes'], date(2026, 4, 21))
    igual(f26['Dia Nacional de Zumbi e da Consciência Negra'], date(2026, 11, 20))
    carn25 = [d for d, n in D.feriados(2025) if n == 'Carnaval']
    igual(carn25, [date(2025, 3, 3), date(2025, 3, 4)])
    igual(dict((n, d) for d, n in D.feriados(2025))['Corpus Christi'], date(2025, 6, 19))
    igual(dict((n, d) for d, n in D.feriados(2027))['Corpus Christi'], date(2027, 5, 27))
    assert 'Dia Nacional de Zumbi e da Consciência Negra' not in [n for _d, n in D.feriados(2023)], 'lei de 2023'
    for a in range(1990, 2100):
        fs = D.feriados(a)
        assert all(d.year == a for d, _n in fs)
        assert D.pascoa(a).weekday() == 6, f'Páscoa {a} num domingo'
    l = loja_nova()
    natal = [o for o in l.do_dia(date(2031, 12, 25)) if o['calendario'] == 'feriados']
    igual([o['titulo'] for o in natal], ['Natal'])
    l.mostrar('feriados', False)
    igual([o for o in l.do_dia(date(2031, 12, 25)) if o['calendario'] == 'feriados'], [])


# ---------------------------------------------------------------- loja
@caso
def loja_grava_move_e_separa():
    l = loja_nova()
    e = D.novo_evento(datetime(2026, 12, 7, 10), titulo='Pilates', calendario='trabalho')
    e['rrule'] = {'freq': 'WEEKLY'}
    l.gravar_evento(e)
    assert os.path.isfile(os.path.join(l.pasta, 'trabalho.ics'))
    oc = [o for o in l.ocorrencias(date(2026, 12, 1), date(2027, 1, 1)) if o['titulo'] == 'Pilates']
    igual([o['inicio'].day for o in oc], [7, 14, 21, 28])
    igual(oc[0]['cor'], '#FF9500')
    # só esta: remarca a do dia 14
    o14 = oc[1]
    x = l.separar_ocorrencia(o14)
    x.update(inicio=datetime(2026, 12, 15, 18), fim=datetime(2026, 12, 15, 19))
    l.gravar_evento(x)
    l2 = D.Loja()
    oc = [o for o in l2.ocorrencias(date(2026, 12, 1), date(2027, 1, 1)) if o['titulo'] == 'Pilates']
    igual([(o['inicio'].day, o['inicio'].hour) for o in oc], [(7, 10), (15, 18), (21, 10), (28, 10)])
    # apagar só a do dia 21
    l2.apagar_ocorrencia(e['uid'], datetime(2026, 12, 21, 10))
    oc = [o for o in l2.ocorrencias(date(2026, 12, 1), date(2027, 1, 1)) if o['titulo'] == 'Pilates']
    igual([o['inicio'].day for o in oc], [7, 15, 28])
    # mudar de calendário move de arquivo
    ev = l2.evento(e['uid'])
    ev['calendario'] = 'casa'
    l2.gravar_evento(ev)
    l3 = D.Loja()
    igual(l3.evento(e['uid'])['calendario'], 'casa')
    assert not any(x['uid'] == e['uid'] and x.get('recorrencia') is None for x in l3.todos('trabalho'))
    # calendário novo, renomear, esconder, apagar
    cid = l3.novo_calendario('Aniversários')
    igual(cid, 'aniversarios')
    l3.renomear(cid, 'Aniversários da Família')
    igual(D.Loja().calendario(cid)['nome'], 'Aniversários da Família')
    l3.mostrar('casa', False)
    assert not [o for o in l3.ocorrencias(date(2026, 12, 1), date(2027, 1, 1)) if o['titulo'] == 'Pilates']
    assert l3.apagar_calendario(cid) and not l3.apagar_calendario('feriados')


@caso
def busca_e_proximos():
    l = loja_nova()
    l.gravar_evento(dict(D.novo_evento(datetime(2026, 12, 24, 20), titulo='Ceia de Natal'), local='Casa da Vovó'))
    l.gravar_evento(D.novo_evento(datetime(2026, 12, 24, 8), titulo='Café cedo'))
    l.gravar_evento(D.novo_evento(date(2026, 12, 26), titulo='Folga', dia_todo=True))
    igual([o['titulo'] for o in l.buscar('vovo')], ['Ceia de Natal'], 'sem acento e no local')
    assert any(o['titulo'] == 'Natal' for o in l.buscar('natal')), 'feriado também aparece'
    pr = l.proximos(datetime(2026, 12, 24, 12, 0), dias=3)
    nomes = [o['titulo'] for o in pr]
    assert 'Café cedo' not in nomes, 'o que já acabou some'
    igual(nomes[:2], ['Véspera de Natal', 'Ceia de Natal'])
    assert 'Natal' in nomes and 'Folga' in nomes
    igual(D.texto_quando(pr[1], date(2026, 12, 24)), 'Hoje, 20:00–21:00')
    igual(D.texto_quando(next(o for o in pr if o['titulo'] == 'Natal'), date(2026, 12, 24)), 'Amanhã, dia inteiro')


class Relogio:
    def __init__(self, t):
        self.t = t

    def __call__(self):
        return self.t


@caso
def alertas_com_relogio_falso():
    l = loja_nova()
    e = D.novo_evento(datetime(2026, 12, 24, 20), titulo='Ceia')
    e['alerta'] = 30
    l.gravar_evento(e)
    d = D.novo_evento(date(2026, 12, 26), titulo='Folga', dia_todo=True)
    d['alerta'] = 900                     # 1 dia antes, 9:00
    l.gravar_evento(d)
    rel = Relogio(datetime(2026, 12, 24, 19, 0))
    vistos = []
    ag = D.Agendador(l, lambda o, q: vistos.append((o['titulo'], q)), rel)
    ag.ultima = rel.t
    s = ag.verificar()
    igual(vistos, [])
    igual(s, 60, 'teto de 60 s')
    rel.t = datetime(2026, 12, 24, 19, 29, 30)
    igual(ag.espera(), 31)
    rel.t = datetime(2026, 12, 24, 19, 30, 1)
    ag.verificar()
    igual(vistos, [('Ceia', datetime(2026, 12, 24, 19, 30))])
    ag.verificar()
    igual(len(vistos), 1, 'não repete')
    ag.adiar({'titulo': 'Ceia', 'inicio': e['inicio']}, 5)
    rel.t = datetime(2026, 12, 24, 19, 35, 2)
    ag.verificar()
    igual(len(vistos), 2, 'adiado 5 min')
    rel.t = datetime(2026, 12, 25, 9, 0, 1)
    ag.verificar()
    igual(vistos[-1], ('Folga', datetime(2026, 12, 25, 9, 0)))
    t, c = D.texto_alerta(dict(l.ocorrencias(date(2026, 12, 24), date(2026, 12, 25))[-1]),
                          datetime(2026, 12, 24, 19, 30))
    igual(t, 'Ceia')


# ---------------------------------------------------------------- geometria
@caso
def geometria_das_vistas():
    app, C = janela()
    p0, n = C.semanas_do_mes(2026, 12)
    igual((p0, n), (date(2026, 11, 29), 5))
    igual(C.semanas_do_mes(2026, 8), (date(2026, 7, 26), 6))
    igual(C.semanas_do_mes(2026, 2), (date(2026, 2, 1), 4))
    igual(C.inicio_semana(date(2026, 12, 24)), date(2026, 12, 20))
    igual(C.inicio_semana(date(2026, 12, 20)), date(2026, 12, 20))
    igual(C.somar_meses(date(2026, 1, 31), 1), date(2026, 2, 28))
    igual(C.minutos_de_y(C.ALT_HORA * 9.3), 9 * 60 + 15)
    igual(C.minutos_de_y(-50), 0)
    igual(C.titulo_periodo('semana', date(2026, 12, 30)), ('dez. de 2026 – jan. de 2027', ''))
    igual(C.titulo_periodo('semana', date(2026, 11, 30)), ('nov. – dez. de 2026', ''))
    igual(C.titulo_periodo('dia', date(2026, 12, 24)), ('24 de dezembro de 2026', 'quinta-feira'))
    igual(C.avancar('mes', date(2026, 12, 31), 2), date(2027, 2, 28))
    mk = lambda a, b: {'inicio': datetime(2026, 1, 1, *a), 'fim': datetime(2026, 1, 1, *b), 'id': (a, b)}   # noqa
    lay = C.colunas_sobrepostas([mk((9, 0), (10, 0)), mk((9, 30), (11, 0)), mk((10, 0), (10, 30)),
                                 mk((12, 0), (13, 0))])
    pos = {o['id']: (col, tot) for o, col, tot in lay}
    igual(pos[((9, 0), (10, 0))], (0, 2))
    igual(pos[((9, 30), (11, 0))], (1, 2))
    igual(pos[((10, 0), (10, 30))], (0, 2), 'reaproveita a coluna livre')
    igual(pos[((12, 0), (13, 0))], (0, 1), 'grupo separado usa a largura toda')
    l = loja_nova()
    l.gravar_evento(D.novo_evento(datetime(2026, 12, 23, 9), datetime(2026, 12, 23, 10, 30), 'A'))
    l.gravar_evento(D.novo_evento(datetime(2026, 12, 23, 9, 30), datetime(2026, 12, 23, 10), 'B'))
    v = C.VistaMes(l)
    v.resize(840, 630)
    v.data = date(2026, 12, 1)
    for d in (date(2026, 11, 29), date(2026, 12, 15), date(2027, 1, 2)):
        r = v.ret_dia(d)
        igual(v.dia_em(r.center()), d)
    igual(v.ret_dia(date(2026, 11, 29)).left(), 0.0)
    igual(round(v.ret_dia(date(2026, 12, 1)).width()), 120)
    evs, _mais = v.rets_eventos()
    nomes = [o['titulo'] for _r, o in evs if D.dia_de(o['inicio']) == date(2026, 12, 23)]
    igual(nomes, ['A', 'B'])
    assert v.evento_em(evs[0][0].center()) is not None
    s = C.VistaGrade(l, 7)
    s.resize(900, 700)
    s.show()
    app.processEvents()
    s.data = date(2026, 12, 23)
    igual(s.dias()[0], date(2026, 12, 20))
    rs = s.corpo.rets_eventos()
    a = next(r for r, o in rs if o['titulo'] == 'A')
    b = next(r for r, o in rs if o['titulo'] == 'B')
    igual(round(a.top()), round(C.y_de_hora(9)) + 1)
    igual(round(a.height()), round(C.ALT_HORA * 1.5) - 2)
    assert a.right() <= b.left() + 1, 'sobrepostos lado a lado'
    igual(s.col_em(s.x_col(3) + 5), 3)
    col, t = s.corpo.momento_em(a.center())
    igual((col, t.hour), (3, 9))
    s.grab()
    s.close()
    ano = C.VistaAno(l)
    ano.resize(1000, 700)
    ano.data = date(2026, 1, 1)
    igual(ano.dia_em(ano.ret_dia(date(2026, 7, 14)).center()), date(2026, 7, 14))


# ---------------------------------------------------------------- janela
@caso
def janela_cria_move_edita_e_apaga():
    app, C = janela()
    l = loja_nova()
    os.environ['POMAR_CALENDARIO_RESPOSTA'] = 'este'
    j = C.Calendario(l)
    j.show()
    for k, _n, at in C.VISTAS:
        j.definir_vista(k)
        app.processEvents()
        assert j.pilha.currentWidget() is j.vistas[k]
        igual(j.a_vistas[k].shortcut().toString(), at)
        j.grab()
    j.ir(date(2026, 12, 23), 'semana')
    igual(j.titulo.text(), 'Dezembro')
    e = j.criar(datetime(2026, 12, 23, 14), datetime(2026, 12, 23, 15), False, dialogo=False)
    igual(l.evento(e['uid'])['calendario'], 'casa')
    o = next(x for x in l.do_dia(date(2026, 12, 23)) if x['uid'] == e['uid'])
    j.mover(o, datetime(2026, 12, 24, 16), datetime(2026, 12, 24, 17, 30))
    igual(D.Loja().evento(e['uid'])['inicio'], datetime(2026, 12, 24, 16))
    # série: mover só esta
    s = D.novo_evento(datetime(2026, 12, 21, 8), titulo='Corrida')
    s['rrule'] = {'freq': 'DAILY', 'count': 5}
    l.gravar_evento(s)
    o = next(x for x in l.do_dia(date(2026, 12, 23)) if x['titulo'] == 'Corrida')
    j.mover(o, datetime(2026, 12, 23, 9), datetime(2026, 12, 23, 10))
    horas = [x['inicio'].hour for x in l.ocorrencias(date(2026, 12, 21), date(2026, 12, 26)) if x['titulo'] == 'Corrida']
    igual(horas, [8, 8, 9, 8, 8])
    # série: mover todas
    os.environ['POMAR_CALENDARIO_RESPOSTA'] = 'todos'
    o = next(x for x in l.do_dia(date(2026, 12, 21)) if x['titulo'] == 'Corrida')
    j.mover(o, datetime(2026, 12, 21, 7), datetime(2026, 12, 21, 8))
    horas = [x['inicio'].hour for x in l.ocorrencias(date(2026, 12, 21), date(2026, 12, 26)) if x['titulo'] == 'Corrida']
    igual(horas, [7, 7, 9, 7, 7], 'a exceção continua')
    # editor (sem abrir): resultado de dia inteiro
    ed = C.EditorEvento(l, D.novo_evento(date(2026, 12, 31), dia_todo=True, calendario='trabalho'), True, j)
    ed.titulo.setText('Réveillon')
    r = ed.resultado()
    igual((r['inicio'], r['fim'], r['calendario'], r['titulo']), (date(2026, 12, 31), date(2027, 1, 1), 'trabalho',
                                                                  'Réveillon'))
    ed.dia_todo.setChecked(False)
    ed.repetir.setCurrentIndex(ed.repetir.findData('YEARLY'))
    r = ed.resultado()
    assert isinstance(r['inicio'], datetime) and r['rrule'] == {'freq': 'YEARLY'}
    # apagar só uma da série
    os.environ['POMAR_CALENDARIO_RESPOSTA'] = 'este'
    o = next(x for x in l.do_dia(date(2026, 12, 22)) if x['titulo'] == 'Corrida')
    j.apagar(o)
    igual(len([x for x in l.ocorrencias(date(2026, 12, 21), date(2026, 12, 26)) if x['titulo'] == 'Corrida']), 4)
    # busca
    r = j.buscar('corr')
    assert r and j.resultados.isVisible() is not None
    j._resultado(j.resultados.item(0))
    igual(j.data, D.dia_de(r[0]['inicio']))
    # importar e exportar
    arq = BASE / 'g.ics'
    arq.write_text(GOOGLE, encoding='utf-8')
    cid, n = j.importar(str(arq))
    igual(n, 4)
    saida = j.exportar(cid, str(BASE / 'saida.ics'))
    igual(len(ics.ler(open(saida, encoding='utf-8').read())[2]), 4)
    assert 'Natal' in j.loja.exportar('feriados')
    del os.environ['POMAR_CALENDARIO_RESPOSTA']
    j.close()


@caso
def aparencia_clara_e_escura():
    app, C = janela()
    loja_nova()
    os.environ['MACBOOK_APARENCIA'] = 'claro'
    j = C.Calendario()
    assert not j.escuro and j.v_mes.cores.fundo.lightness() > 200
    j.grab()
    j.close()
    os.environ['MACBOOK_APARENCIA'] = 'escuro'
    j = C.Calendario()
    assert j.escuro and j.v_semana.cores.fundo.lightness() < 60
    j.grab()
    j.close()


@caso
def servico_de_alertas_carrega():
    import importlib.util
    spec = importlib.util.spec_from_file_location('cal_avisos', str(AQUI / 'avisos.py'))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    assert m.Avisos and m.ACOES


def main():
    so = os.environ.get('SO', '')
    sel = [c for c in casos if so in c.__name__]
    ok = 0
    for c in sel:
        try:
            c()
            ok += 1
            print(f'OK    calendario: {c.__name__.replace("_", " ")}')
        except Exception as e:
            print(f'FALHA calendario: {c.__name__.replace("_", " ")}\n        → {e}')
            if os.environ.get('DEPURAR'):
                traceback.print_exc()
    print(f'== Calendário: {ok}/{len(sel)} OK')
    shutil.rmtree(BASE, ignore_errors=True)
    return 0 if ok == len(sel) else 1


if __name__ == '__main__':
    sys.exit(main())
