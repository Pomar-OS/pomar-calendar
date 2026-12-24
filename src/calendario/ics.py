"""iCalendar (RFC 5545) mínimo e sem dependências: ler e gravar VEVENT, repetir (RRULE) e alertas (VALARM).

Evento (dict): uid, titulo, local, notas, dia_todo, inicio, fim (datetime local ingênuo, ou date se dia_todo;
no dia inteiro o fim é exclusivo, como no .ics), rrule (dict ou None), exdatas (lista de datetime/date),
alerta (minutos ANTES do início, ou None; negativo = depois), recorrencia (RECURRENCE-ID de uma exceção) e
extra (linhas desconhecidas, preservadas na gravação).
Fusos: TZID conhecido pelo zoneinfo e UTC (Z) viram a hora local; hora "flutuante" fica como está.
"""
import re
from datetime import date, datetime, timedelta, timezone

PRODID = '-//Pomar OS//Calendario 1.0//PT'
DIAS_ICS = ['MO', 'TU', 'WE', 'TH', 'FR', 'SA', 'SU']


def fuso_local():
    """Nome do fuso do sistema (para gravar TZID) ou None."""
    try:
        import os
        alvo = os.path.realpath('/etc/localtime')
        if '/zoneinfo/' in alvo:
            return alvo.split('/zoneinfo/', 1)[1]
    except OSError:
        pass
    try:
        return open('/etc/timezone').read().strip() or None
    except OSError:
        return None


# ---------------------------------------------------------------- linhas
def desdobrar(texto):
    """Junta as linhas dobradas (continuação começa com espaço ou tab)."""
    linhas = []
    for l in texto.replace('\r\n', '\n').replace('\r', '\n').split('\n'):
        if l[:1] in (' ', '\t') and linhas:
            linhas[-1] += l[1:]
        elif l:
            linhas.append(l)
    return linhas


def dobrar(linha):
    """Dobra em 75 octetos (UTF-8), sem cortar caracteres."""
    out, atual, n = [], '', 0
    for ch in linha:
        b = len(ch.encode('utf-8'))
        if n + b > (75 if not out else 74):
            out.append(atual)
            atual, n = '', 0
        atual += ch
        n += b
    out.append(atual)
    return '\r\n '.join(out)


def escapar(s):
    return (s or '').replace('\\', '\\\\').replace(';', '\\;').replace(',', '\\,').replace('\n', '\\n')


def desescapar(s):
    return re.sub(r'\\(.)', lambda m: '\n' if m.group(1) in 'nN' else m.group(1), s or '')


def partir(linha):
    """'DTSTART;TZID=America/Sao_Paulo:20261224T100000' → ('DTSTART', {'TZID': ...}, '2026...')."""
    # dois-pontos dentro de parâmetros entre aspas não separam
    i, aspas = 0, False
    for i, ch in enumerate(linha):
        if ch == '"':
            aspas = not aspas
        elif ch == ':' and not aspas:
            break
    cab, valor = linha[:i], linha[i + 1:]
    partes = cab.split(';')
    params = {}
    for p in partes[1:]:
        if '=' in p:
            k, v = p.split('=', 1)
            params[k.upper()] = v.strip('"')
    return partes[0].upper(), params, valor


# ---------------------------------------------------------------- datas
def ler_data(valor, params):
    """Valor de DTSTART/DTEND/EXDATE → (date|datetime local ingênuo, dia_todo)."""
    v = valor.strip()
    if params.get('VALUE') == 'DATE' or re.fullmatch(r'\d{8}', v):
        return date(int(v[:4]), int(v[4:6]), int(v[6:8])), True
    dt = datetime(int(v[:4]), int(v[4:6]), int(v[6:8]), int(v[9:11]), int(v[11:13]), int(v[13:15] or 0))
    if v.endswith('Z'):
        return dt.replace(tzinfo=timezone.utc).astimezone().replace(tzinfo=None), False
    tz = params.get('TZID')
    if tz:
        try:
            from zoneinfo import ZoneInfo
            return dt.replace(tzinfo=ZoneInfo(tz)).astimezone().replace(tzinfo=None), False
        except Exception:
            pass
    return dt, False


def gravar_data(nome, d, tzid=None):
    if isinstance(d, datetime):
        if tzid:
            return f'{nome};TZID={tzid}:{d:%Y%m%dT%H%M%S}'
        return f'{nome}:{d:%Y%m%dT%H%M%S}'
    return f'{nome};VALUE=DATE:{d:%Y%m%d}'


def ler_duracao(v):
    """'-PT15M' → timedelta(-15 min); 'P1D', 'PT1H30M', '-P1DT9H'..."""
    m = re.fullmatch(r'([+-])?P(?:(\d+)W)?(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?)?', v.strip())
    if not m:
        return None
    s, w, d, h, mi, se = m.groups()
    td = timedelta(weeks=int(w or 0), days=int(d or 0), hours=int(h or 0), minutes=int(mi or 0),
                   seconds=int(se or 0))
    return -td if s == '-' else td


def gravar_duracao(td):
    neg = td < timedelta(0)
    s = int(abs(td.total_seconds()))
    d, s = divmod(s, 86400)
    h, s = divmod(s, 3600)
    m, s = divmod(s, 60)
    r = ('-' if neg else '') + 'P' + (f'{d}D' if d else '')
    t = (f'{h}H' if h else '') + (f'{m}M' if m else '') + (f'{s}S' if s else '')
    if t:
        r += 'T' + t
    if r in ('P', '-P'):
        r = 'PT0S'
    return r


# ---------------------------------------------------------------- RRULE
def ler_rrule(v):
    r = {}
    for parte in v.split(';'):
        if '=' not in parte:
            continue
        k, val = parte.split('=', 1)
        k = k.upper()
        if k in ('INTERVAL', 'COUNT'):
            r[k.lower()] = int(val)
        elif k == 'FREQ':
            r['freq'] = val.upper()
        elif k == 'UNTIL':
            r['until'] = ler_data(val, {})[0]
        elif k == 'BYDAY':
            r['byday'] = [x.strip().upper() for x in val.split(',') if x.strip()]
        elif k == 'BYMONTHDAY':
            r['bymonthday'] = [int(x) for x in val.split(',') if x.strip()]
        elif k == 'BYMONTH':
            r['bymonth'] = [int(x) for x in val.split(',') if x.strip()]
        elif k == 'WKST':
            r['wkst'] = val
    return r if r.get('freq') in ('DAILY', 'WEEKLY', 'MONTHLY', 'YEARLY') else None


def gravar_rrule(r):
    p = [f"FREQ={r['freq']}"]
    if r.get('interval', 1) != 1:
        p.append(f"INTERVAL={r['interval']}")
    if r.get('count'):
        p.append(f"COUNT={r['count']}")
    if r.get('until') is not None:
        u = r['until']
        p.append('UNTIL=' + (u.strftime('%Y%m%dT%H%M%S') if isinstance(u, datetime) else u.strftime('%Y%m%d')))
    if r.get('byday'):
        p.append('BYDAY=' + ','.join(r['byday']))
    if r.get('bymonthday'):
        p.append('BYMONTHDAY=' + ','.join(map(str, r['bymonthday'])))
    if r.get('bymonth'):
        p.append('BYMONTH=' + ','.join(map(str, r['bymonth'])))
    return ';'.join(p)


def _ultimo_dia(ano, mes):
    return ((date(ano + mes // 12, mes % 12 + 1, 1)) - timedelta(days=1)).day


def _dias_do_mes(ano, mes, r, base):
    """Dias (int) do mês que a regra MONTHLY/YEARLY escolhe."""
    ult = _ultimo_dia(ano, mes)
    dias = set()
    if r.get('bymonthday'):
        for d in r['bymonthday']:
            d = d if d > 0 else ult + 1 + d
            if 1 <= d <= ult:
                dias.add(d)
    if r.get('byday'):
        for b in r['byday']:
            m = re.fullmatch(r'([+-]?\d+)?(MO|TU|WE|TH|FR|SA|SU)', b)
            if not m:
                continue
            n, wd = m.group(1), DIAS_ICS.index(m.group(2))
            todos = [d for d in range(1, ult + 1) if date(ano, mes, d).weekday() == wd]
            if n:
                k = int(n)
                if -len(todos) <= k <= len(todos) and k != 0:
                    dias.add(todos[k - 1] if k > 0 else todos[k])
            else:
                dias.update(todos)
    if not dias and base.day <= ult:
        dias.add(base.day)
    return sorted(dias)


def ocorrencias(inicio, r, ate, exdatas=(), limite=5000):
    """Inícios das ocorrências (date ou datetime, como `inicio`) até `ate` (inclusive), em ordem."""
    if not r:
        return [inicio] if _comparavel(inicio, ate) <= 0 else []
    intervalo = max(1, int(r.get('interval', 1)))
    count, until = r.get('count'), r.get('until')
    if until is not None and isinstance(inicio, datetime) and not isinstance(until, datetime):
        until = datetime(until.year, until.month, until.day, 23, 59, 59)
    elif until is not None and not isinstance(inicio, datetime) and isinstance(until, datetime):
        until = until.date()
    ex = {_chave(x) for x in exdatas}
    hora = (inicio.hour, inicio.minute, inicio.second) if isinstance(inicio, datetime) else None

    def montar(d):
        return datetime(d.year, d.month, d.day, *hora) if hora else d

    out, n = [], 0
    d0 = inicio.date() if isinstance(inicio, datetime) else inicio
    f = r['freq']
    passo = 0
    while passo < limite * 4:
        if f == 'DAILY':
            cands = [d0 + timedelta(days=passo * intervalo)]
        elif f == 'WEEKLY':
            seg = d0 - timedelta(days=d0.weekday()) + timedelta(weeks=passo * intervalo)
            wds = sorted({DIAS_ICS.index(b[-2:]) for b in r.get('byday') or []} or {d0.weekday()})
            cands = [seg + timedelta(days=w) for w in wds]
        elif f == 'MONTHLY':
            mm = d0.month - 1 + passo * intervalo
            ano, mes = d0.year + mm // 12, mm % 12 + 1
            cands = [date(ano, mes, d) for d in _dias_do_mes(ano, mes, r, d0)]
        else:   # YEARLY
            ano = d0.year + passo * intervalo
            meses = r.get('bymonth') or [d0.month]
            cands = []
            for mes in meses:
                if r.get('byday') or r.get('bymonthday'):
                    cands += [date(ano, mes, d) for d in _dias_do_mes(ano, mes, r, d0)]
                elif d0.day <= _ultimo_dia(ano, mes):
                    cands.append(date(ano, mes, d0.day))      # 29/2 só nos anos bissextos
        passo += 1
        parar = False
        for d in cands:
            if d < d0:
                continue
            x = montar(d)
            if until is not None and _comparavel(x, until) > 0:
                parar = True
                break
            if count and n >= count:
                parar = True
                break
            n += 1
            if _comparavel(x, ate) > 0:
                parar = True
                break
            if _chave(x) not in ex:
                out.append(x)
            if len(out) >= limite:
                parar = True
                break
        if parar:
            break
    return out


def _chave(x):
    return x.strftime('%Y%m%dT%H%M%S') if isinstance(x, datetime) else x.strftime('%Y%m%d')


def _comparavel(a, b):
    """Compara date com datetime sem erro (date vira o começo do dia)."""
    if isinstance(a, datetime) != isinstance(b, datetime):
        a = a if isinstance(a, datetime) else datetime(a.year, a.month, a.day)
        b = b if isinstance(b, datetime) else datetime(b.year, b.month, b.day)
    return (a > b) - (a < b)


# ---------------------------------------------------------------- ler e gravar
def ler(texto):
    """Texto .ics → (nome do calendário ou None, cor ou None, [eventos])."""
    nome, cor, eventos = None, None, []
    atual, alarme, pilha = None, None, []
    for linha in desdobrar(texto):
        k, params, v = partir(linha)
        if k == 'BEGIN':
            pilha.append(v.upper())
            if v.upper() == 'VEVENT':
                atual = {'uid': '', 'titulo': '', 'local': '', 'notas': '', 'dia_todo': False, 'inicio': None,
                         'fim': None, 'rrule': None, 'exdatas': [], 'alerta': None, 'recorrencia': None,
                         'extra': [], '_dur': None}
            elif v.upper() == 'VALARM' and atual is not None:
                alarme = {}
            continue
        if k == 'END':
            fim = pilha.pop() if pilha else ''
            if fim == 'VALARM' and atual is not None and alarme is not None:
                td = alarme.get('trigger')
                if td is not None and atual['alerta'] is None:
                    atual['alerta'] = int(-td.total_seconds() // 60)
                alarme = None
            elif fim == 'VEVENT' and atual is not None:
                ev = _fechar(atual)
                if ev:
                    eventos.append(ev)
                atual = None
            continue
        if alarme is not None:
            if k == 'TRIGGER' and params.get('VALUE') != 'DATE-TIME':
                alarme['trigger'] = ler_duracao(v)
            continue
        if atual is None:
            if k == 'X-WR-CALNAME':
                nome = desescapar(v)
            elif k in ('X-APPLE-CALENDAR-COLOR', 'COLOR'):
                cor = v.strip()
            continue
        if pilha and pilha[-1] != 'VEVENT':
            continue
        if k == 'UID':
            atual['uid'] = v.strip()
        elif k == 'SUMMARY':
            atual['titulo'] = desescapar(v)
        elif k == 'LOCATION':
            atual['local'] = desescapar(v)
        elif k == 'DESCRIPTION':
            atual['notas'] = desescapar(v)
        elif k == 'DTSTART':
            atual['inicio'], atual['dia_todo'] = ler_data(v, params)
        elif k == 'DTEND':
            atual['fim'] = ler_data(v, params)[0]
        elif k == 'DURATION':
            atual['_dur'] = ler_duracao(v)
        elif k == 'RRULE':
            atual['rrule'] = ler_rrule(v)
        elif k == 'EXDATE':
            for x in v.split(','):
                if x.strip():
                    atual['exdatas'].append(ler_data(x, params)[0])
        elif k == 'RECURRENCE-ID':
            atual['recorrencia'] = ler_data(v, params)[0]
        elif k in ('DTSTAMP', 'CREATED', 'LAST-MODIFIED', 'SEQUENCE'):
            pass
        else:
            atual['extra'].append(linha)
    return nome, cor, eventos


def _fechar(e):
    if e['inicio'] is None:
        return None
    if e['fim'] is None:
        if e['_dur'] is not None:
            e['fim'] = e['inicio'] + e['_dur']
        else:
            e['fim'] = e['inicio'] + (timedelta(days=1) if e['dia_todo'] else timedelta(0))
    if e['dia_todo'] and isinstance(e['fim'], datetime):
        e['fim'] = e['fim'].date()
    if not e['dia_todo'] and not isinstance(e['fim'], datetime):
        e['fim'] = datetime(e['fim'].year, e['fim'].month, e['fim'].day)
    if e['fim'] < e['inicio']:
        e['fim'] = e['inicio']
    if not e['uid']:
        import uuid
        e['uid'] = uuid.uuid4().hex + '@pomar'
    del e['_dur']
    return e


def gravar(eventos, nome=None, cor=None, tzid=None, agora=None):
    """[eventos] → texto .ics (CRLF, linhas dobradas)."""
    tzid = tzid if tzid is not None else fuso_local()
    stamp = (agora or datetime.now(timezone.utc)).strftime('%Y%m%dT%H%M%SZ')
    L = ['BEGIN:VCALENDAR', 'VERSION:2.0', 'PRODID:' + PRODID, 'CALSCALE:GREGORIAN']
    if nome:
        L.append('X-WR-CALNAME:' + escapar(nome))
    if cor:
        L.append('X-APPLE-CALENDAR-COLOR:' + cor)
    for e in eventos:
        L += ['BEGIN:VEVENT', 'UID:' + e['uid'], 'DTSTAMP:' + stamp]
        L.append(gravar_data('DTSTART', e['inicio'], tzid))
        L.append(gravar_data('DTEND', e['fim'], tzid))
        if e.get('recorrencia') is not None:
            L.append(gravar_data('RECURRENCE-ID', e['recorrencia'], tzid))
        L.append('SUMMARY:' + escapar(e.get('titulo', '')))
        if e.get('local'):
            L.append('LOCATION:' + escapar(e['local']))
        if e.get('notas'):
            L.append('DESCRIPTION:' + escapar(e['notas']))
        if e.get('rrule'):
            L.append('RRULE:' + gravar_rrule(e['rrule']))
        for x in e.get('exdatas') or []:
            L.append(gravar_data('EXDATE', x, tzid))
        L += e.get('extra') or []
        if e.get('alerta') is not None:
            L += ['BEGIN:VALARM', 'ACTION:DISPLAY', 'DESCRIPTION:' + escapar(e.get('titulo', '')),
                  'TRIGGER:' + gravar_duracao(timedelta(minutes=-e['alerta'])), 'END:VALARM']
        L.append('END:VEVENT')
    L.append('END:VCALENDAR')
    return '\r\n'.join(dobrar(x) for x in L) + '\r\n'
