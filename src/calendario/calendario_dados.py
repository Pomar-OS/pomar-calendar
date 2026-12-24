"""Calendário do Pomar OS: os dados, sem interface (usados pelo app, pelo serviço de alertas e pela Central).

- Um arquivo iCalendar (.ics) por calendário em ~/.local/share/pomar/calendario/<id>.ics; nome, cor e se aparece
  ficam em calendarios.json. Gravação com arquivo temporário e troca atômica.
- Calendários padrão: Casa e Trabalho (editáveis) e Feriados do Brasil (calculados aqui, só leitura).
- `Loja.ocorrencias(ini, fim)`: eventos expandidos (repetição, exceções) num intervalo, já com cor e calendário.
- Importar/exportar .ics (o do Google Agenda inclusive), buscar, alertas (`Agendador`, relógio injetável).
- Sincronização online (CalDAV/Google): fora do escopo por enquanto; o gancho é `Loja.sincronizar()` (ver README).

Ambiente: POMAR_CALENDARIO_DADOS (pasta dos dados; senão $XDG_DATA_HOME/pomar/calendario).
"""
import copy
import json
import os
import re
import uuid
from datetime import date, datetime, time, timedelta

try:
    from . import ics          # noqa
except ImportError:
    import ics

__version__ = '1.0'
CORES = [('vermelho', '#FF3B30'), ('laranja', '#FF9500'), ('amarelo', '#FFCC00'), ('verde', '#34C759'),
         ('azul', '#0A84FF'), ('roxo', '#AF52DE'), ('rosa', '#FF2D55'), ('marrom', '#A2845E'), ('cinza', '#8E8E93')]
PADRAO = [{'id': 'casa', 'nome': 'Casa', 'cor': '#0A84FF', 'visivel': True},
          {'id': 'trabalho', 'nome': 'Trabalho', 'cor': '#FF9500', 'visivel': True}]
FERIADOS = {'id': 'feriados', 'nome': 'Feriados do Brasil', 'cor': '#34C759', 'visivel': True, 'leitura': True}
REPETICOES = [(None, 'Nunca'), ('DAILY', 'Todos os dias'), ('WEEKLY', 'Todas as semanas'),
              ('WEEKLY2', 'A cada 2 semanas'), ('MONTHLY', 'Todos os meses'), ('YEARLY', 'Todos os anos')]
ALERTAS = [(None, 'Nenhum'), (0, 'Na hora do evento'), (5, '5 minutos antes'), (10, '10 minutos antes'),
           (15, '15 minutos antes'), (30, '30 minutos antes'), (60, '1 hora antes'), (120, '2 horas antes'),
           (1440, '1 dia antes'), (2880, '2 dias antes')]
ALERTAS_DIA = [(None, 'Nenhum'), (-540, 'No dia do evento (9:00)'), (900, '1 dia antes (9:00)'),
               (2340, '2 dias antes (9:00)'), (9540, '1 semana antes (9:00)')]
JANELA_ATRASO = timedelta(minutes=30)       # alerta perdido (computador desligado) até 30 min ainda aparece
MESES = ['janeiro', 'fevereiro', 'março', 'abril', 'maio', 'junho', 'julho', 'agosto', 'setembro', 'outubro',
         'novembro', 'dezembro']
SEMANA = ['seg.', 'ter.', 'qua.', 'qui.', 'sex.', 'sáb.', 'dom.']
SEMANA_LONGA = ['segunda-feira', 'terça-feira', 'quarta-feira', 'quinta-feira', 'sexta-feira', 'sábado', 'domingo']


def dir_dados():
    d = os.environ.get('POMAR_CALENDARIO_DADOS')
    if not d:
        base = os.environ.get('XDG_DATA_HOME') or os.path.expanduser('~/.local/share')
        d = os.path.join(base, 'pomar', 'calendario')
    os.makedirs(d, exist_ok=True)
    return d


# ---------------------------------------------------------------- feriados
def pascoa(ano):
    """Domingo de Páscoa (algoritmo de Meeus/Jones/Butcher, calendário gregoriano)."""
    a, b, c = ano % 19, ano // 100, ano % 100
    d, e = b // 4, b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    mes = (h + l - 7 * m + 114) // 31
    dia = (h + l - 7 * m + 114) % 31 + 1
    return date(ano, mes, dia)


def feriados(ano):
    """Feriados nacionais (e os pontos facultativos de Carnaval e Corpus Christi, como no calendário do Mac)."""
    p = pascoa(ano)
    r = [(date(ano, 1, 1), 'Confraternização Universal'),
         (p - timedelta(days=48), 'Carnaval'), (p - timedelta(days=47), 'Carnaval'),
         (p - timedelta(days=46), 'Quarta-feira de Cinzas'),
         (p - timedelta(days=2), 'Sexta-feira Santa'), (p, 'Páscoa'),
         (date(ano, 4, 21), 'Tiradentes'), (date(ano, 5, 1), 'Dia do Trabalho'),
         (p + timedelta(days=60), 'Corpus Christi'), (date(ano, 9, 7), 'Independência do Brasil'),
         (date(ano, 10, 12), 'Nossa Senhora Aparecida'), (date(ano, 11, 2), 'Finados'),
         (date(ano, 11, 15), 'Proclamação da República'), (date(ano, 12, 24), 'Véspera de Natal'),
         (date(ano, 12, 25), 'Natal'), (date(ano, 12, 31), 'Véspera de Ano-Novo')]
    if ano >= 2024:                    # Lei 14.759/2023
        r.append((date(ano, 11, 20), 'Dia Nacional de Zumbi e da Consciência Negra'))
    return sorted(r)


def eventos_feriados(ano):
    return [{'uid': f'feriado-{d:%Y%m%d}-{i}@pomar', 'titulo': n, 'local': '', 'notas': '', 'dia_todo': True,
             'inicio': d, 'fim': d + timedelta(days=1), 'rrule': None, 'exdatas': [], 'alerta': None,
             'recorrencia': None, 'extra': []} for i, (d, n) in enumerate(feriados(ano))]


# ---------------------------------------------------------------- utilidades
def dia_de(x):
    return x.date() if isinstance(x, datetime) else x


def como_datetime(x):
    return x if isinstance(x, datetime) else datetime(x.year, x.month, x.day)


def novo_evento(inicio, fim=None, titulo='Novo Evento', dia_todo=False, calendario='casa'):
    if dia_todo:
        inicio = dia_de(inicio)
        fim = dia_de(fim) if fim else inicio + timedelta(days=1)
    else:
        fim = fim or inicio + timedelta(hours=1)
    return {'uid': uuid.uuid4().hex + '@pomar', 'titulo': titulo, 'local': '', 'notas': '', 'dia_todo': dia_todo,
            'inicio': inicio, 'fim': fim, 'rrule': None, 'exdatas': [], 'alerta': None, 'recorrencia': None,
            'extra': [], 'calendario': calendario}


def repeticao_de(chave):
    if chave is None:
        return None
    if chave == 'WEEKLY2':
        return {'freq': 'WEEKLY', 'interval': 2}
    return {'freq': chave}


def chave_repeticao(r):
    if not r:
        return None
    if r['freq'] == 'WEEKLY' and r.get('interval', 1) == 2 and not r.get('byday'):
        return 'WEEKLY2'
    if r.get('interval', 1) == 1 and not r.get('byday') and not r.get('bymonthday'):
        return r['freq']
    return 'PERSONALIZADO'


def texto_repeticao(r):
    k = chave_repeticao(r)
    return dict(REPETICOES).get(k, 'Personalizado') if k != 'PERSONALIZADO' else 'Personalizado'


def texto_hora(dt):
    return f'{dt.hour}:{dt.minute:02d}'


def texto_quando(o, hoje=None):
    """'Hoje, 10:00–11:00', 'Amanhã, dia inteiro', 'sex., 26 de dez., 9:00'."""
    hoje = hoje or date.today()
    d = dia_de(o['inicio'])
    if d == hoje:
        dia = 'Hoje'
    elif d == hoje + timedelta(days=1):
        dia = 'Amanhã'
    else:
        dia = f'{SEMANA[d.weekday()]}, {d.day} de {MESES[d.month - 1][:3]}.'
    if o['dia_todo']:
        return f'{dia}, dia inteiro'
    return f"{dia}, {texto_hora(o['inicio'])}–{texto_hora(o['fim'])}"


# ---------------------------------------------------------------- loja
class Loja:
    def __init__(self, pasta=None):
        self.pasta = pasta or dir_dados()
        self._marcas = None
        self.carregar()

    # ---------- arquivos
    def _arq(self, cid):
        return os.path.join(self.pasta, re.sub(r'[^a-zA-Z0-9_-]', '_', cid) + '.ics')

    def _marca(self):
        m = []
        try:
            for n in sorted(os.listdir(self.pasta)):
                if n.endswith(('.ics', '.json')):
                    st = os.stat(os.path.join(self.pasta, n))
                    m.append((n, st.st_mtime_ns, st.st_size))
        except OSError:
            pass
        return m

    def carregar(self):
        try:
            with open(os.path.join(self.pasta, 'calendarios.json'), encoding='utf-8') as f:
                cals = json.load(f)
            if not isinstance(cals, list):
                raise ValueError
        except (OSError, ValueError):
            cals = copy.deepcopy(PADRAO) + [dict(FERIADOS)]
        if not any(c['id'] == 'feriados' for c in cals):
            cals.append(dict(FERIADOS))
        self.calendarios = cals
        self.eventos = {}
        for c in cals:
            if c['id'] == 'feriados':
                continue
            try:
                with open(self._arq(c['id']), encoding='utf-8') as f:
                    _n, _c, evs = ics.ler(f.read())
            except OSError:
                evs = []
            for e in evs:
                e['calendario'] = c['id']
            self.eventos[c['id']] = evs
        self._cache = {}
        self._marcas = self._marca()

    def recarregar_se_mudou(self):
        if self._marca() != self._marcas:
            self.carregar()
            return True
        return False

    def _gravar_arq(self, caminho, texto):
        tmp = caminho + '.tmp'
        with open(tmp, 'w', encoding='utf-8', newline='') as f:
            f.write(texto)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, caminho)

    def salvar_calendarios(self):
        self._gravar_arq(os.path.join(self.pasta, 'calendarios.json'),
                         json.dumps(self.calendarios, ensure_ascii=False, indent=1))
        self._marcas = self._marca()

    def salvar(self, cid):
        c = self.calendario(cid)
        evs = [{k: v for k, v in e.items() if k != 'calendario'} for e in self.eventos.get(cid, [])]
        self._gravar_arq(self._arq(cid), ics.gravar(evs, c['nome'] if c else None, c.get('cor') if c else None))
        if not os.path.exists(os.path.join(self.pasta, 'calendarios.json')):
            self.salvar_calendarios()
        self._cache = {}
        self._marcas = self._marca()

    # ---------- calendários
    def calendario(self, cid):
        return next((c for c in self.calendarios if c['id'] == cid), None)

    def editaveis(self):
        return [c for c in self.calendarios if not c.get('leitura')]

    def cor(self, cid):
        c = self.calendario(cid)
        return c['cor'] if c else '#8E8E93'

    def novo_calendario(self, nome, cor=None):
        cid = re.sub(r'[^a-z0-9]+', '-', ics_slug(nome)).strip('-') or 'calendario'
        base, n = cid, 2
        while self.calendario(cid):
            cid, n = f'{base}-{n}', n + 1
        usadas = {c['cor'] for c in self.calendarios}
        cor = cor or next((h for _n, h in CORES if h not in usadas), '#AF52DE')
        pos = len([c for c in self.calendarios if not c.get('leitura')])
        self.calendarios.insert(pos, {'id': cid, 'nome': nome, 'cor': cor, 'visivel': True})
        self.eventos[cid] = []
        self.salvar_calendarios()
        self.salvar(cid)
        return cid

    def apagar_calendario(self, cid):
        c = self.calendario(cid)
        if not c or c.get('leitura'):
            return False
        self.calendarios.remove(c)
        self.eventos.pop(cid, None)
        try:
            os.remove(self._arq(cid))
        except OSError:
            pass
        self.salvar_calendarios()
        self._cache = {}
        return True

    def mostrar(self, cid, v):
        c = self.calendario(cid)
        if c:
            c['visivel'] = bool(v)
            self.salvar_calendarios()
            self._cache = {}

    def renomear(self, cid, nome=None, cor=None):
        c = self.calendario(cid)
        if not c:
            return
        if nome:
            c['nome'] = nome
        if cor:
            c['cor'] = cor
        self.salvar_calendarios()
        if not c.get('leitura'):
            self.salvar(cid)

    # ---------- eventos
    def todos(self, cid=None):
        for k, evs in self.eventos.items():
            if cid is None or k == cid:
                yield from evs

    def evento(self, uid, recorrencia=None):
        for e in self.todos():
            if e['uid'] == uid and e.get('recorrencia') == recorrencia:
                return e
        return None

    def gravar_evento(self, e):
        """Inclui ou troca (pelo uid+recorrencia) e grava o arquivo do calendário. Mudar o calendário move
        (a série inteira, com as exceções, quando é o evento principal)."""
        if e.get('recorrencia') is None:
            for cid, evs in self.eventos.items():
                if cid == e['calendario']:
                    continue
                ex = [x for x in evs if x['uid'] == e['uid'] and x.get('recorrencia') is not None]
                if ex:
                    evs[:] = [x for x in evs if x not in ex]
                    for x in ex:
                        x['calendario'] = e['calendario']
                    self.eventos.setdefault(e['calendario'], []).extend(ex)
                    self.salvar(cid)
        for cid, evs in self.eventos.items():
            for i, x in enumerate(evs):
                if x['uid'] == e['uid'] and x.get('recorrencia') == e.get('recorrencia'):
                    if cid != e['calendario']:
                        del evs[i]
                        self.salvar(cid)
                    else:
                        evs[i] = e
                        self.salvar(cid)
                        return e
                    break
        self.eventos.setdefault(e['calendario'], []).append(e)
        self.salvar(e['calendario'])
        return e

    def apagar_evento(self, uid, recorrencia=None):
        for cid, evs in self.eventos.items():
            n = len(evs)
            evs[:] = [x for x in evs if not (x['uid'] == uid and (recorrencia is None or
                                                                  x.get('recorrencia') == recorrencia))]
            if len(evs) != n:
                self.salvar(cid)
                return True
        return False

    def deslocar_serie(self, uid, delta):
        """Mover a série toda: as exceções (RECURRENCE-ID) e as datas excluídas andam junto."""
        for e in self.todos():
            if e['uid'] != uid:
                continue
            d = delta if isinstance(e['inicio'], datetime) else timedelta(days=delta.days)
            if e.get('recorrencia') is not None:
                r = e['recorrencia']
                e['recorrencia'] = r + (delta if isinstance(r, datetime) else timedelta(days=delta.days))
            elif e.get('exdatas'):
                e['exdatas'] = [x + d for x in e['exdatas']]

    def apagar_ocorrencia(self, uid, inicio):
        """Só esta ocorrência de um evento que se repete (EXDATE)."""
        e = self.evento(uid)
        if not e:
            return False
        e.setdefault('exdatas', []).append(inicio)
        self.apagar_evento(uid, inicio) if self.evento(uid, inicio) else None
        self.salvar(e['calendario'])
        return True

    def separar_ocorrencia(self, o):
        """Transforma uma ocorrência num evento próprio (exceção) para editar 'só este'. Devolve o evento novo."""
        mestre = self.evento(o['uid'])
        if not mestre or not mestre.get('rrule'):
            return mestre
        ex = self.evento(o['uid'], o['original'])
        if ex:
            return ex
        e = copy.deepcopy(mestre)
        e.update(inicio=o['inicio'], fim=o['fim'], rrule=None, exdatas=[], recorrencia=o['original'])
        self.eventos[mestre['calendario']].append(e)
        return e

    def ocorrencias(self, ini, fim, todos=False):
        """Ocorrências que tocam [ini, fim) (date ou datetime), ordenadas: dia inteiro primeiro, depois a hora.
        Cada uma é um dict novo: as chaves do evento + 'original' (início sem exceção) + 'cor'."""
        ini_dt, fim_dt = como_datetime(ini), como_datetime(fim)
        chave = (ini_dt, fim_dt, todos)
        if chave in self._cache:
            return self._cache[chave]
        vis = {c['id'] for c in self.calendarios if c.get('visivel', True) or todos}
        r = []
        for cid, evs in self.eventos.items():
            if cid not in vis:
                continue
            excecoes = {(e['uid'], ics._chave(e['recorrencia'])) for e in evs if e.get('recorrencia') is not None}
            for e in evs:
                dur = como_datetime(e['fim']) - como_datetime(e['inicio'])
                if e.get('recorrencia') is not None or not e.get('rrule'):
                    if como_datetime(e['inicio']) < fim_dt and (como_datetime(e['fim']) > ini_dt or
                                                                 (dur == timedelta(0) and
                                                                  como_datetime(e['inicio']) >= ini_dt)):
                        r.append(self._occ(e, e['inicio'], e['fim'], e.get('recorrencia') or e['inicio']))
                    continue
                limite = fim_dt if isinstance(e['inicio'], datetime) else fim_dt.date()
                for s in ics.ocorrencias(e['inicio'], e['rrule'], limite, e.get('exdatas') or []):
                    if (e['uid'], ics._chave(s)) in excecoes:
                        continue
                    f = s + dur if isinstance(s, datetime) else s + timedelta(days=dur.days)
                    if como_datetime(s) < fim_dt and (como_datetime(f) > ini_dt or
                                                       (dur == timedelta(0) and como_datetime(s) >= ini_dt)):
                        r.append(self._occ(e, s, f, s))
        if 'feriados' in vis:
            for ano in range(ini_dt.year, fim_dt.year + 1):
                for e in eventos_feriados(ano):
                    if como_datetime(e['inicio']) < fim_dt and como_datetime(e['fim']) > ini_dt:
                        e['calendario'] = 'feriados'
                        r.append(self._occ(e, e['inicio'], e['fim'], e['inicio']))
        r.sort(key=lambda o: (not o['dia_todo'], como_datetime(o['inicio']), o['titulo']))
        if len(self._cache) > 64:
            self._cache = {}
        self._cache[chave] = r
        return r

    def _occ(self, e, ini, fim, original):
        o = dict(e)
        o.update(inicio=ini, fim=fim, original=original, cor=self.cor(e['calendario']),
                 repete=bool(e.get('rrule')) or e.get('recorrencia') is not None)
        return o

    def do_dia(self, d):
        return self.ocorrencias(d, d + timedelta(days=1))

    def proximos(self, agora=None, dias=7, limite=6):
        """Eventos de hoje que ainda não acabaram e os dos próximos dias (para a Central de Notificações)."""
        agora = agora or datetime.now()
        hoje = agora.date()
        r = []
        for o in self.ocorrencias(hoje, hoje + timedelta(days=dias)):
            if not o['dia_todo'] and como_datetime(o['fim']) <= agora:
                continue
            if o['dia_todo'] and dia_de(o['fim']) <= hoje:
                continue
            r.append(o)
        r.sort(key=lambda o: (dia_de(o['inicio']) if dia_de(o['inicio']) >= hoje else hoje, not o['dia_todo'],
                              como_datetime(o['inicio'])))
        return r[:limite]

    def buscar(self, texto, limite=200):
        """Eventos (não expandidos) cujo título, local ou notas contém o texto (sem acento, sem caixa)."""
        t = sem_acento(texto)
        if not t:
            return []
        r = []
        vis = {c['id'] for c in self.calendarios}
        for e in self.todos():
            if e['calendario'] not in vis:
                continue
            if any(t in sem_acento(e.get(k) or '') for k in ('titulo', 'local', 'notas')):
                o = self._occ(e, e['inicio'], e['fim'], e['inicio'])
                r.append(o)
        anos = {date.today().year - 1, date.today().year, date.today().year + 1}
        for ano in sorted(anos):
            for e in eventos_feriados(ano):
                if t in sem_acento(e['titulo']):
                    e['calendario'] = 'feriados'
                    r.append(self._occ(e, e['inicio'], e['fim'], e['inicio']))
        r.sort(key=lambda o: como_datetime(o['inicio']))
        return r[:limite]

    # ---------- importar / exportar
    def importar(self, texto, cid=None):
        """Lê um .ics. Sem `cid`, cria um calendário com o nome do arquivo (X-WR-CALNAME) ou usa 'casa'.
        Mesmo UID substitui. Devolve (calendário, quantos eventos)."""
        nome, cor, evs = ics.ler(texto)
        if cid is None:
            if nome:
                existente = next((c['id'] for c in self.editaveis() if c['nome'] == nome), None)
                cid = existente or self.novo_calendario(nome, cor if cor and re.fullmatch(r'#[0-9A-Fa-f]{6}',
                                                                                           cor[:7]) else None)
            else:
                cid = self.editaveis()[0]['id'] if self.editaveis() else self.novo_calendario('Importado')
        lista = self.eventos.setdefault(cid, [])
        idx = {(e['uid'], ics._chave(e['recorrencia']) if e.get('recorrencia') else None): i
               for i, e in enumerate(lista)}
        for e in evs:
            e['calendario'] = cid
            k = (e['uid'], ics._chave(e['recorrencia']) if e.get('recorrencia') else None)
            if k in idx:
                lista[idx[k]] = e
            else:
                idx[k] = len(lista)
                lista.append(e)
        self.salvar(cid)
        return cid, len(evs)

    def exportar(self, cid):
        c = self.calendario(cid)
        if cid == 'feriados':
            a = date.today().year
            evs = eventos_feriados(a) + eventos_feriados(a + 1)
        else:
            evs = [{k: v for k, v in e.items() if k != 'calendario'} for e in self.eventos.get(cid, [])]
        return ics.gravar(evs, c['nome'] if c else cid, c.get('cor') if c else None)

    # ---------- sincronização (gancho)
    def sincronizar(self, conta=None):
        """Gancho para CalDAV/Google: ainda não implementado. Um provedor futuro deve baixar/enviar os .ics de
        cada calendário (mesmos UIDs) e chamar importar(texto, cid). Devolve False (nada sincronizado)."""
        return False


def ics_slug(s):
    return sem_acento(s)


def sem_acento(s):
    import unicodedata
    return ''.join(c for c in unicodedata.normalize('NFD', (s or '').lower()) if unicodedata.category(c) != 'Mn')


# ---------------------------------------------------------------- alertas
def momentos_alerta(loja, desde, ate):
    """[(quando, ocorrência)] dos alertas entre desde (exclusivo) e ate (inclusive)."""
    r = []
    # alertas de até 1 semana antes: olha os eventos que começam até 8 dias depois de `ate`
    for o in loja.ocorrencias(dia_de(desde) - timedelta(days=1), como_datetime(ate) + timedelta(days=8)):
        if o.get('alerta') is None:
            continue
        q = como_datetime(o['inicio']) - timedelta(minutes=o['alerta'])
        if desde < q <= ate:
            r.append((q, o))
    r.sort(key=lambda x: x[0])
    return r


class Agendador:
    """Decide os alertas. `agora()` injetável; `notificar(ocorrência, quando)` mostra."""

    def __init__(self, loja, notificar, agora=None):
        self.loja, self.notificar = loja, notificar
        self.agora = agora or datetime.now
        self.ultima = self.agora() - JANELA_ATRASO
        self.adiados = []           # [(quando, ocorrência)]

    def verificar(self, teto=60):
        self.loja.recarregar_se_mudou()
        agora = self.agora()
        for q, o in momentos_alerta(self.loja, self.ultima, agora):
            self.notificar(o, q)
        for q, o in [x for x in self.adiados if x[0] <= agora]:
            self.adiados.remove((q, o))
            self.notificar(o, q)
        self.ultima = agora
        return self.espera(teto)

    def adiar(self, o, minutos=5):
        self.adiados.append((self.agora() + timedelta(minutes=minutos), o))

    def proximo(self):
        agora = self.agora()
        ts = [q for q, _o in momentos_alerta(self.loja, agora, agora + timedelta(days=1))]
        ts += [q for q, _o in self.adiados]
        ts = [t for t in ts if t > agora]
        return min(ts) if ts else None

    def espera(self, teto=60):
        p = self.proximo()
        if p is None:
            return teto
        return max(1, min(teto, int((p - self.agora()).total_seconds()) + 1))


def texto_alerta(o, agora=None):
    agora = agora or datetime.now()
    corpo = texto_quando(o, agora.date())
    if o.get('local'):
        corpo += '\n' + o['local']
    return o.get('titulo') or 'Evento', corpo
