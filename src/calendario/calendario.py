#!/usr/bin/env python3
"""Calendário: o Calendário do macOS para o Pomar OS (PyQt5).

- Dia (⌘1), Semana (⌘2), Mês (⌘3) e Ano (⌘4); Hoje (⌘T), ⌘← e ⌘→ para voltar e avançar.
- Lateral com os calendários (Casa, Trabalho, Feriados do Brasil e os criados ou importados), com a cor e a caixa
  de mostrar, e o mês pequeno embaixo.
- Criar evento: duplo clique ou arrastar na grade (Dia/Semana), duplo clique num dia (Mês) ou ⌘N. Arrastar
  move; a borda de baixo muda a duração. O editor tem título, local, dia inteiro, início e fim, repetição,
  alerta, calendário e notas. Eventos que se repetem perguntam "só este" ou "todos".
- Busca (⌘F) no título, local e notas. Importar e exportar .ics (o do Google Agenda inclusive).
- Os dados ficam em .ics, um por calendário, em ~/.local/share/pomar/calendario (calendario_dados.py); os alertas
  saem pelo serviço macbook-calendario-avisos, com o app fechado.
Claro/escuro seguem ~/.config/macbook-aparencia.
"""
import json
import os
import shutil
import subprocess
import sys
from datetime import date, datetime, time, timedelta

AQUI = os.path.dirname(os.path.abspath(__file__))
for _p in (AQUI, '/usr/local/share/pomar/calendario', os.path.join(AQUI, '..', 'comum')):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import calendario_dados as D          # noqa: E402

try:
    import macmenu
except ImportError:
    macmenu = None

from PyQt5.QtCore import QDate, QDateTime, QEvent, QFileSystemWatcher, QPointF, QRectF, QSize, QTime, QTimer, Qt, \
    pyqtSignal   # noqa: E402
from PyQt5.QtGui import (QColor, QFont, QFontMetricsF, QIcon, QKeySequence, QPainter, QPainterPath, QPalette,  # noqa
                         QPen, QPixmap)
from PyQt5.QtWidgets import (QAction, QActionGroup, QApplication, QCheckBox, QComboBox, QDateEdit,  # noqa: E402
                             QDateTimeEdit, QDialog, QFileDialog, QFormLayout, QHBoxLayout, QInputDialog, QLabel,
                             QLineEdit, QListWidget, QListWidgetItem, QMainWindow, QMenu, QMessageBox,
                             QPlainTextEdit, QPushButton, QScrollArea, QStackedWidget, QVBoxLayout, QWidget)

__version__ = '1.0.0'
NOME = 'Calendário'
VERMELHO = QColor('#ff3b30')
AZUL = QColor('#0a84ff')
CFG_DIR = os.environ.get('XDG_CONFIG_HOME') or os.path.expanduser('~/.config')
APARENCIA = os.path.join(CFG_DIR, 'macbook-aparencia')
CONFIG = os.path.join(CFG_DIR, 'macbook-calendario.json')
VISTAS = [('dia', 'Dia', 'Ctrl+1'), ('semana', 'Semana', 'Ctrl+2'), ('mes', 'Mês', 'Ctrl+3'), ('ano', 'Ano', 'Ctrl+4')]
SEMANA_CURTA = ['dom.', 'seg.', 'ter.', 'qua.', 'qui.', 'sex.', 'sáb.']        # começa no domingo (pt-BR)
SEMANA_LETRA = ['D', 'S', 'T', 'Q', 'Q', 'S', 'S']
ALT_HORA = 48
CALHA = 58                 # coluna das horas
PASSO_MIN = 15             # arrastar encaixa de 15 em 15 min


# ---------------------------------------------------------------- aparência
def tema_escuro():
    v = os.environ.get('MACBOOK_APARENCIA', '').strip()
    if v in ('claro', 'escuro'):
        return v == 'escuro'
    try:
        with open(APARENCIA) as f:
            return f.read().strip() == 'escuro'
    except OSError:
        app = QApplication.instance()
        return bool(app) and app.palette().color(QPalette.Window).lightness() < 128


class Cores:
    def __init__(self, escuro):
        self.escuro = escuro
        if escuro:
            self.fundo, self.texto, self.sub = QColor('#1e1e1e'), QColor('#f5f5f7'), QColor('#8e8e93')
            self.lateral, self.barra, self.linha = QColor('#262628'), QColor('#2b2b2d'), QColor(255, 255, 255, 30)
            self.linha_forte, self.fora, self.fim_semana = QColor(255, 255, 255, 50), QColor('#5a5a5e'), \
                QColor(255, 255, 255, 6)
            self.sel = QColor(255, 255, 255, 30)
        else:
            self.fundo, self.texto, self.sub = QColor('#ffffff'), QColor('#1c1c1e'), QColor('#8a8a8e')
            self.lateral, self.barra, self.linha = QColor('#ececee'), QColor('#f4f4f6'), QColor(0, 0, 0, 22)
            self.linha_forte, self.fora, self.fim_semana = QColor(0, 0, 0, 40), QColor('#b8b8bc'), \
                QColor(0, 0, 0, 7)
            self.sel = QColor(0, 0, 0, 16)

    def tinta(self, cor):
        """Texto do evento: a cor do calendário mais escura (claro) ou mais clara (escuro)."""
        c = QColor(cor)
        return c.lighter(135) if self.escuro else c.darker(150)

    def preenchimento(self, cor, selecionado=False):
        c = QColor(cor)
        if selecionado:
            return c
        c.setAlpha(70 if self.escuro else 46)
        return c


def paleta(escuro):
    c = Cores(escuro)
    p = QPalette()
    for papel, cor in ((QPalette.Window, c.fundo), (QPalette.WindowText, c.texto), (QPalette.Text, c.texto),
                       (QPalette.Base, QColor('#2a2a2c') if escuro else QColor('#ffffff')),
                       (QPalette.AlternateBase, c.lateral), (QPalette.Button, QColor('#3a3a3c') if escuro else
                                                             QColor('#ffffff')),
                       (QPalette.ButtonText, c.texto), (QPalette.Highlight, AZUL),
                       (QPalette.HighlightedText, QColor('#ffffff')), (QPalette.ToolTipBase, c.lateral),
                       (QPalette.ToolTipText, c.texto), (QPalette.PlaceholderText, c.sub)):
        p.setColor(papel, cor)
    p.setColor(QPalette.Disabled, QPalette.Text, c.sub)
    p.setColor(QPalette.Disabled, QPalette.WindowText, c.sub)
    return p


def _seta(cor):
    """Setinha ▾ das caixas de seleção, desenhada num SVG pequeno (o Qt não desenha triângulo só com CSS)."""
    import tempfile
    caminho = os.path.join(tempfile.gettempdir(), f'pomar-seta-{os.getuid()}-{cor.strip("#")}.svg')
    if not os.path.isfile(caminho):
        try:
            with open(caminho, 'w') as f:
                f.write('<svg xmlns="http://www.w3.org/2000/svg" width="10" height="12" viewBox="0 0 10 12">'
                        f'<path d="M2 4.5 L5 1.5 L8 4.5 M2 7.5 L5 10.5 L8 7.5" fill="none" stroke="{cor}" '
                        'stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/></svg>')
        except OSError:
            return ''
    return caminho


def css_formularios(escuro, destaque='#0a84ff'):
    """Folhas, campos, listas e botões dos diálogos no estilo do macOS (o Qt puro parece Linux)."""
    fundo, campo, borda = ('#2c2c2e', '#3a3a3c', 'rgba(255,255,255,0.10)') if escuro else \
        ('#f5f5f7', '#ffffff', 'rgba(0,0,0,0.14)')
    texto, sub, botao = ('#f5f5f7', '#98989d', '#4a4a4d') if escuro else ('#1c1c1e', '#86868b', '#ffffff')
    return f"""
        QDialog {{ background: {fundo}; }}
        QDialog QLabel {{ color: {sub}; font-size: 12px; }}
        QDialog QLineEdit, QDialog QPlainTextEdit, QDialog QComboBox, QDialog QAbstractSpinBox {{
            background: {campo}; color: {texto}; border: 1px solid {borda}; border-radius: 6px; padding: 4px 8px;
            selection-background-color: {destaque}; selection-color: white; }}
        QDialog QLineEdit:focus, QDialog QPlainTextEdit:focus {{ border: 2px solid {destaque}; padding: 3px 7px; }}
        QComboBox::drop-down, QAbstractSpinBox::drop-down {{ border: none; width: 18px; }}
        QComboBox::down-arrow, QDateTimeEdit::down-arrow {{ image: url({_seta(sub)}); width: 10px; height: 12px; }}
        QAbstractSpinBox::up-button, QAbstractSpinBox::down-button {{ width: 0; border: none; }}
        QComboBox QAbstractItemView {{ background: {campo}; color: {texto}; border: 1px solid {borda};
            selection-background-color: {destaque}; selection-color: white; outline: none; }}
        QDialog QPushButton {{ background: {botao}; color: {texto}; border: 1px solid {borda}; border-radius: 6px;
            padding: 4px 16px; min-height: 18px; }}
        QDialog QPushButton:default {{ background: {destaque}; color: white; border: none; }}
        QDialog QPushButton:pressed {{ background: {sub}; }}
        QDialog QPushButton:disabled {{ color: {sub}; }}
        QDialog QCheckBox {{ color: {texto}; spacing: 6px; }}
        QDialog QCheckBox::indicator {{ width: 14px; height: 14px; border-radius: 4px; border: 1px solid {borda};
            background: {campo}; }}
        QDialog QCheckBox::indicator:checked {{ background: {destaque}; border: 1px solid {destaque}; }}
        QDialog QListWidget {{ background: {campo}; color: {texto}; border: 1px solid {borda}; border-radius: 8px;
            outline: none; padding: 2px; }}
        QDialog QListWidget::item {{ padding: 6px 8px; border-radius: 5px; }}
        QDialog QListWidget::item:selected {{ background: {destaque}; color: white; }}
        QMessageBox {{ background: {fundo}; }}
        QMessageBox QLabel {{ color: {texto}; font-size: 13px; }}
        QMessageBox QPushButton {{ background: {botao}; color: {texto}; border: 1px solid {borda}; border-radius: 6px;
            padding: 4px 14px; }}
        QMessageBox QPushButton:default {{ background: {destaque}; color: white; border: none; }}
    """

def fonte(px, peso=QFont.Normal):
    f = QFont()
    f.setPixelSize(max(1, int(px)))
    f.setWeight(peso)
    return f


def bolinha(cor, tam=12):
    px = QPixmap(tam, tam)
    px.fill(Qt.transparent)
    p = QPainter(px)
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(cor))
    p.drawEllipse(QRectF(1, 1, tam - 2, tam - 2))
    p.end()
    return QIcon(px)


# ---------------------------------------------------------------- datas e geometria (testáveis)
def inicio_semana(d):
    """Domingo da semana de d."""
    return d - timedelta(days=(d.weekday() + 1) % 7)


def semanas_do_mes(ano, mes):
    """Primeiro dia da grade do mês (domingo) e o número de semanas (5 ou 6, como no Mac: sempre 6 se precisar)."""
    p = inicio_semana(date(ano, mes, 1))
    ult = (date(ano + mes // 12, mes % 12 + 1, 1) - timedelta(days=1))
    n = ((ult - p).days // 7) + 1
    return p, n


def somar_meses(d, n):
    m = d.month - 1 + n
    ano, mes = d.year + m // 12, m % 12 + 1
    ult = (date(ano + mes // 12, mes % 12 + 1, 1) - timedelta(days=1)).day
    return date(ano, mes, min(d.day, ult))


def y_de_hora(h, m=0):
    return (h + m / 60) * ALT_HORA


def minutos_de_y(y, passo=PASSO_MIN):
    """y na grade → minutos desde 0:00, encaixados no passo e limitados ao dia."""
    m = int(round(y / ALT_HORA * 60 / passo)) * passo
    return max(0, min(24 * 60, m))


def colunas_sobrepostas(ocs):
    """Disposição dos eventos com hora de um dia: [(ocorrência, coluna, total de colunas do grupo)].
    Eventos que se cruzam dividem a largura, como no Calendário do Mac."""
    itens = sorted(ocs, key=lambda o: (o['inicio'], -(o['fim'] - o['inicio']).total_seconds()))
    r, grupo, fim_grupo = [], [], None

    def fechar():
        cols = []
        pos = []
        for o in grupo:
            for i, f in enumerate(cols):
                if f <= o['inicio']:
                    cols[i] = max(o['fim'], o['inicio'] + timedelta(minutes=20))
                    pos.append((o, i))
                    break
            else:
                cols.append(max(o['fim'], o['inicio'] + timedelta(minutes=20)))
                pos.append((o, len(cols) - 1))
        r.extend((o, i, len(cols)) for o, i in pos)

    for o in itens:
        fim = max(o['fim'], o['inicio'] + timedelta(minutes=20))
        if fim_grupo is not None and o['inicio'] >= fim_grupo:
            fechar()
            grupo, fim_grupo = [], None
        grupo.append(o)
        fim_grupo = fim if fim_grupo is None else max(fim_grupo, fim)
    if grupo:
        fechar()
    return r


def titulo_periodo(vista, d):
    if vista == 'dia':
        return f'{d.day} de {D.MESES[d.month - 1]} de {d.year}', D.SEMANA_LONGA[d.weekday()]
    if vista == 'semana':
        s = inicio_semana(d)
        f = s + timedelta(days=6)
        if s.month == f.month:
            return f'{D.MESES[s.month - 1]} de {s.year}', ''
        if s.year == f.year:
            return f'{D.MESES[s.month - 1][:3]}. – {D.MESES[f.month - 1][:3]}. de {f.year}', ''
        return f'{D.MESES[s.month - 1][:3]}. de {s.year} – {D.MESES[f.month - 1][:3]}. de {f.year}', ''
    if vista == 'mes':
        return f'{D.MESES[d.month - 1]} de {d.year}', ''
    return str(d.year), ''


def avancar(vista, d, n):
    if vista == 'dia':
        return d + timedelta(days=n)
    if vista == 'semana':
        return d + timedelta(weeks=n)
    if vista == 'mes':
        return somar_meses(d, n)
    return somar_meses(d, 12 * n)


# ---------------------------------------------------------------- editor
class EditorEvento(QDialog):
    def __init__(self, loja, ev, novo=False, pai=None):
        super().__init__(pai)
        self.loja, self.ev, self.novo = loja, dict(ev), novo
        self.apagar = False
        self.setWindowTitle('Novo Evento' if novo else 'Evento')
        self.setModal(True)
        self.setMinimumWidth(400)
        v = QVBoxLayout(self)
        v.setSpacing(8)
        self.titulo = QLineEdit(ev.get('titulo', ''))
        self.titulo.setPlaceholderText('Novo Evento')
        self.titulo.setObjectName('tituloEvento')
        v.addWidget(self.titulo)
        self.local = QLineEdit(ev.get('local', ''))
        self.local.setPlaceholderText('Adicionar local')
        v.addWidget(self.local)
        f = QFormLayout()
        f.setLabelAlignment(Qt.AlignRight)
        self.dia_todo = QCheckBox()
        self.dia_todo.setChecked(ev.get('dia_todo', False))
        f.addRow('dia inteiro:', self.dia_todo)
        self.ini = QDateTimeEdit()
        self.fim = QDateTimeEdit()
        for w in (self.ini, self.fim):
            w.setCalendarPopup(True)
        f.addRow('início:', self.ini)
        f.addRow('término:', self.fim)
        self.repetir = QComboBox()
        for k, n in D.REPETICOES:
            self.repetir.addItem(n, k)
        chave = D.chave_repeticao(ev.get('rrule'))
        if chave == 'PERSONALIZADO':
            self.repetir.addItem('Personalizado', 'PERSONALIZADO')
        self.repetir.setCurrentIndex(max(0, self.repetir.findData(chave)))
        f.addRow('repetir:', self.repetir)
        self.alerta = QComboBox()
        f.addRow('alerta:', self.alerta)
        self.cal = QComboBox()
        for c in loja.editaveis():
            self.cal.addItem(bolinha(c['cor']), c['nome'], c['id'])
        self.cal.setCurrentIndex(max(0, self.cal.findData(ev.get('calendario'))))
        f.addRow('calendário:', self.cal)
        v.addLayout(f)
        self.notas = QPlainTextEdit(ev.get('notas', ''))
        self.notas.setPlaceholderText('Adicionar notas')
        self.notas.setFixedHeight(80)
        v.addWidget(self.notas)
        h = QHBoxLayout()
        if not novo:
            b = QPushButton('Apagar Evento')
            b.clicked.connect(self._apagar)
            h.addWidget(b)
        h.addStretch(1)
        b = QPushButton('Cancelar')
        b.clicked.connect(self.reject)
        h.addWidget(b)
        self.ok = QPushButton('OK')
        self.ok.setDefault(True)
        self.ok.clicked.connect(self.accept)
        h.addWidget(self.ok)
        v.addLayout(h)
        self._datas(ev)
        self.titulo.selectAll()
        self.titulo.setFocus()
        self.dia_todo.toggled.connect(self._trocar_dia_todo)
        self.ini.dateTimeChanged.connect(self._ini_mudou)
        self._ini_antes = self.ini.dateTime()

    def _datas(self, ev):
        ini, fim = ev['inicio'], ev['fim']
        if ev.get('dia_todo'):
            fim = D.dia_de(fim) - timedelta(days=1)         # o .ics guarda o fim exclusivo; o Mac mostra o último dia
            ini = D.como_datetime(ini).replace(hour=9)
            fim = D.como_datetime(max(fim, D.dia_de(ev['inicio']))).replace(hour=10)
        self.ini.setDateTime(QDateTime(ini))
        self.fim.setDateTime(QDateTime(fim))
        self._formato()
        self._alertas(ev.get('alerta'))

    def _formato(self):
        fmt = 'dd/MM/yyyy' if self.dia_todo.isChecked() else 'dd/MM/yyyy  HH:mm'
        self.ini.setDisplayFormat(fmt)
        self.fim.setDisplayFormat(fmt)

    def _alertas(self, valor):
        self.alerta.clear()
        lista = D.ALERTAS_DIA if self.dia_todo.isChecked() else D.ALERTAS
        for k, n in lista:
            self.alerta.addItem(n, k)
        i = self.alerta.findData(valor)
        if i < 0 and valor is not None:
            self.alerta.addItem(f'{valor} minutos antes', valor)
            i = self.alerta.count() - 1
        self.alerta.setCurrentIndex(max(0, i))

    def _trocar_dia_todo(self, v):
        self._formato()
        self._alertas(None)

    def _ini_mudou(self, novo):
        # mover o início leva o término junto (mesma duração)
        delta = self._ini_antes.secsTo(novo)
        self._ini_antes = novo
        self.fim.setDateTime(self.fim.dateTime().addSecs(delta))

    def _apagar(self):
        self.apagar = True
        self.accept()

    def resultado(self):
        e = self.ev
        ini = self.ini.dateTime().toPyDateTime().replace(second=0, microsecond=0)
        fim = self.fim.dateTime().toPyDateTime().replace(second=0, microsecond=0)
        if self.dia_todo.isChecked():
            ini, fim = ini.date(), max(fim.date(), ini.date()) + timedelta(days=1)
        elif fim < ini:
            fim = ini + timedelta(hours=1)
        chave = self.repetir.currentData()
        rrule = e.get('rrule') if chave == 'PERSONALIZADO' else D.repeticao_de(chave)
        e.update(titulo=self.titulo.text().strip() or 'Novo Evento', local=self.local.text().strip(),
                 dia_todo=self.dia_todo.isChecked(), inicio=ini, fim=fim, rrule=rrule,
                 alerta=self.alerta.currentData(), calendario=self.cal.currentData() or e.get('calendario'),
                 notas=self.notas.toPlainText().strip())
        return e


# ---------------------------------------------------------------- vistas
class Vista(QWidget):
    """Base: guarda a loja, a data, as cores e a seleção; avisa a janela por sinais."""
    abrir_evento = pyqtSignal(dict)            # ocorrência
    criar = pyqtSignal(object, object, bool)   # início, fim, dia inteiro
    mover = pyqtSignal(dict, object, object)   # ocorrência, novo início, novo fim
    ir_para = pyqtSignal(object, str)          # data, vista
    selecionado = pyqtSignal(object)

    def __init__(self, loja, pai=None):
        super().__init__(pai)
        self.loja = loja
        self.data = date.today()
        self.hoje = None
        self.cores = Cores(True)
        self.sel = None              # (uid, original)
        self.setFocusPolicy(Qt.StrongFocus)

    def dia_hoje(self):
        return self.hoje or date.today()

    def agora(self):
        h = self.hoje
        return datetime.combine(h, time(10, 30)) if h else datetime.now()

    def eh_sel(self, o):
        return self.sel == (o['uid'], o['original'])

    def selecionar(self, o):
        self.sel = (o['uid'], o['original']) if o else None
        self.selecionado.emit(o)
        self.update()


def desenhar_pilula(p, c, r, o, sel, texto=None, hora=False):
    """Evento de dia inteiro (ou de hora, na vista Mês) numa linha."""
    cor = QColor(o['cor'])
    if hora and not sel:
        p.setPen(Qt.NoPen)
        p.setBrush(cor)
        p.drawEllipse(QPointF(r.left() + 6, r.center().y()), 3.2, 3.2)
        p.setPen(c.texto)
        p.setFont(fonte(11))
        t = texto or o['titulo']
        fm = QFontMetricsF(p.font())
        h = D.texto_hora(o['inicio'])
        larg_h = fm.horizontalAdvance(h) + 4
        p.drawText(r.adjusted(13, 0, -larg_h, 0), Qt.AlignLeft | Qt.AlignVCenter,
                   fm.elidedText(t, Qt.ElideRight, max(0, r.width() - 13 - larg_h)))
        p.setPen(c.sub)
        p.drawText(r.adjusted(0, 0, -3, 0), Qt.AlignRight | Qt.AlignVCenter, h)
        return
    p.setPen(Qt.NoPen)
    p.setBrush(c.preenchimento(cor, sel))
    p.drawRoundedRect(r, 4, 4)
    p.setPen(QColor('white') if sel else c.tinta(cor))
    p.setFont(fonte(11, QFont.DemiBold))
    fm = QFontMetricsF(p.font())
    p.drawText(r.adjusted(6, 0, -4, 0), Qt.AlignLeft | Qt.AlignVCenter,
               fm.elidedText(texto or o['titulo'], Qt.ElideRight, max(0, r.width() - 10)))


class VistaMes(Vista):
    ALT_CAB = 30
    ALT_LINHA = 18

    def grade(self):
        return semanas_do_mes(self.data.year, self.data.month)

    def ret_dia(self, d):
        p0, n = self.grade()
        i = (d - p0).days
        if not 0 <= i < n * 7:
            return None
        lin, col = divmod(i, 7)
        w = self.width() / 7
        h = (self.height() - self.ALT_CAB) / n
        return QRectF(col * w, self.ALT_CAB + lin * h, w, h)

    def dia_em(self, pt):
        p0, n = self.grade()
        if pt.y() < self.ALT_CAB:
            return None
        w = self.width() / 7
        h = (self.height() - self.ALT_CAB) / n
        col = min(6, max(0, int(pt.x() // w)))
        lin = min(n - 1, max(0, int((pt.y() - self.ALT_CAB) // h)))
        return p0 + timedelta(days=lin * 7 + col)

    def itens_do_dia(self, d, ocs):
        r = [o for o in ocs if D.dia_de(o['inicio']) <= d < (D.dia_de(o['fim']) if o['dia_todo'] else
                                                              D.dia_de(o['fim']) + timedelta(days=1))
             and (o['dia_todo'] or D.dia_de(o['inicio']) == d or
                  (D.dia_de(o['fim']) >= d and o['fim'] != datetime.combine(d, time(0))))]
        return r

    def ocs(self):
        p0, n = self.grade()
        return self.loja.ocorrencias(p0, p0 + timedelta(days=7 * n))

    def rets_eventos(self):
        """[(ret, ocorrência)] do que cabe em cada dia; e {dia: quantos não couberam}."""
        p0, n = self.grade()
        ocs = self.ocs()
        out, mais = [], {}
        for k in range(n * 7):
            d = p0 + timedelta(days=k)
            r = self.ret_dia(d)
            cabe = max(0, int((r.height() - 28) // self.ALT_LINHA))
            itens = self.itens_do_dia(d, ocs)
            if len(itens) > cabe:
                mais[d] = len(itens) - max(0, cabe - 1)
                itens = itens[:max(0, cabe - 1)]
            for i, o in enumerate(itens):
                out.append((QRectF(r.left() + 3, r.top() + 26 + i * self.ALT_LINHA, r.width() - 6,
                                   self.ALT_LINHA - 2), o))
        return out, mais

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        c = self.cores
        p.fillRect(self.rect(), c.fundo)
        w = self.width() / 7
        p.setFont(fonte(12))
        for i, n in enumerate(SEMANA_CURTA):
            p.setPen(c.sub)
            p.drawText(QRectF(i * w, 0, w - 8, self.ALT_CAB), Qt.AlignRight | Qt.AlignVCenter, n)
        p0, n = self.grade()
        hoje = self.dia_hoje()
        for k in range(n * 7):
            d = p0 + timedelta(days=k)
            r = self.ret_dia(d)
            if k % 7 in (0, 6):
                p.fillRect(r, c.fim_semana)
            p.setPen(QPen(c.linha, 1))
            p.drawLine(QPointF(r.left(), r.top()), QPointF(r.right(), r.top()))
            if k % 7:
                p.drawLine(QPointF(r.left(), r.top()), QPointF(r.left(), r.bottom()))
            num = str(d.day) if d.day != 1 else f'{d.day} de {D.MESES[d.month - 1][:3]}.'
            fr = QRectF(r.right() - 90, r.top() + 3, 84, 20)
            if d == hoje:
                p.setFont(fonte(12, QFont.DemiBold))
                larg = QFontMetricsF(p.font()).horizontalAdvance(num) + 12
                b = QRectF(r.right() - 6 - larg, r.top() + 3, larg, 20)
                p.setPen(Qt.NoPen)
                p.setBrush(VERMELHO)
                p.drawRoundedRect(b, 10, 10)
                p.setPen(QColor('white'))
                p.drawText(b, Qt.AlignCenter, num)
            else:
                p.setFont(fonte(12))
                p.setPen(c.texto if d.month == self.data.month else c.fora)
                p.drawText(fr.adjusted(0, 0, -4, 0), Qt.AlignRight | Qt.AlignVCenter, num)
        ev, mais = self.rets_eventos()
        for r, o in ev:
            if o['dia_todo'] and (D.dia_de(o['fim']) - D.dia_de(o['inicio'])).days > 1:
                # vários dias: uma faixa contínua na semana, com o título só no começo (como no Mac)
                d = self.dia_em(r.center())
                cel = self.ret_dia(d)
                col = (d - p0).days % 7
                antes = D.dia_de(o['inicio']) < d and col > 0
                depois = d + timedelta(days=1) < D.dia_de(o['fim']) and col < 6
                q = QRectF(cel.left() if antes else r.left(), r.top(),
                           (cel.right() if depois else r.right()) - (cel.left() if antes else r.left()), r.height())
                desenhar_pilula(p, c, q, o, self.eh_sel(o), texto=' ' if antes else None)
                continue
            desenhar_pilula(p, c, r, o, self.eh_sel(o), hora=not o['dia_todo'])
        p.setFont(fonte(11))
        p.setPen(c.sub)
        for d, q in mais.items():
            r = self.ret_dia(d)
            p.drawText(QRectF(r.left() + 8, r.bottom() - self.ALT_LINHA - 2, r.width() - 12, self.ALT_LINHA),
                       Qt.AlignLeft | Qt.AlignVCenter, f'mais {q}')

    def evento_em(self, pt):
        for r, o in self.rets_eventos()[0]:
            if r.contains(pt):
                return o
        return None

    def mousePressEvent(self, e):
        pt = QPointF(e.pos())
        o = self.evento_em(pt)
        self.selecionar(o)
        self._arrasto = (o, self.dia_em(pt)) if o and not o['calendario'] == 'feriados' else None
        self._alvo = None

    def mouseMoveEvent(self, e):
        if getattr(self, '_arrasto', None):
            self._alvo = self.dia_em(QPointF(e.pos()))
            self.setCursor(Qt.ClosedHandCursor if self._alvo != self._arrasto[1] else Qt.ArrowCursor)

    def mouseReleaseEvent(self, e):
        self.setCursor(Qt.ArrowCursor)
        a, self._arrasto = getattr(self, '_arrasto', None), None
        alvo = getattr(self, '_alvo', None)
        if a and alvo and alvo != a[1]:
            o = a[0]
            dd = timedelta(days=(alvo - a[1]).days)
            self.mover.emit(o, o['inicio'] + dd, o['fim'] + dd)

    def mouseDoubleClickEvent(self, e):
        pt = QPointF(e.pos())
        o = self.evento_em(pt)
        if o:
            self.abrir_evento.emit(o)
            return
        d = self.dia_em(pt)
        if d is None:
            return
        r = self.ret_dia(d)
        if pt.y() < r.top() + 24 and pt.x() > r.right() - 40:
            self.ir_para.emit(d, 'dia')
        else:
            self.criar.emit(d, d + timedelta(days=1), True)

    def wheelEvent(self, e):
        self.ir_para.emit(somar_meses(self.data, -1 if e.angleDelta().y() > 0 else 1), '')


class VistaAno(Vista):
    def ret_mes(self, m):
        col, lin = (m - 1) % 4, (m - 1) // 4
        w, h = self.width() / 4, self.height() / 3
        return QRectF(col * w, lin * h, w, h)

    def ret_dia(self, d):
        r = self.ret_mes(d.month)
        p0, _n = semanas_do_mes(d.year, d.month)
        i = (d - p0).days
        lin, col = divmod(i, 7)
        cw = min((r.width() - 24) / 7, (r.height() - 48) / 6)
        x0 = r.left() + (r.width() - cw * 7) / 2
        return QRectF(x0 + col * cw, r.top() + 46 + lin * cw * 0.92, cw, cw * 0.92)

    def dias_com_evento(self):
        ano = self.data.year
        s = set()
        for o in self.loja.ocorrencias(date(ano, 1, 1), date(ano + 1, 1, 1)):
            d = D.dia_de(o['inicio'])
            f = D.dia_de(o['fim']) if o['dia_todo'] else D.dia_de(o['fim']) + timedelta(days=1)
            while d < max(f, D.dia_de(o['inicio']) + timedelta(days=1)):
                s.add((d, o['calendario'] == 'feriados'))
                d += timedelta(days=1)
        return s

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        c = self.cores
        p.fillRect(self.rect(), c.fundo)
        ano = self.data.year
        hoje = self.dia_hoje()
        marcados = self.dias_com_evento()
        com_ev = {d for d, f in marcados if not f}
        feriado = {d for d, f in marcados if f}
        for m in range(1, 13):
            r = self.ret_mes(m)
            dr = self.ret_dia(date(ano, m, 1))
            cw = dr.width()
            x0 = dr.left() - (date(ano, m, 1).weekday() + 1) % 7 * cw          # coluna do domingo
            p.setPen(VERMELHO if (ano, m) == (hoje.year, hoje.month) else c.texto)
            p.setFont(fonte(17, QFont.DemiBold))
            p.drawText(QRectF(x0 + 4, r.top() + 6, r.width(), 22), Qt.AlignLeft | Qt.AlignVCenter,
                       D.MESES[m - 1].capitalize())
            p.setFont(fonte(10))
            p.setPen(c.sub)
            for i, l in enumerate(SEMANA_LETRA):
                p.drawText(QRectF(x0 + i * cw, r.top() + 28, cw, 16), Qt.AlignCenter, l)
            d = date(ano, m, 1)
            while d.month == m:
                q = self.ret_dia(d)
                if d == hoje:
                    p.setPen(Qt.NoPen)
                    p.setBrush(VERMELHO)
                    p.drawEllipse(q.center(), cw * 0.42, cw * 0.42)
                    p.setPen(QColor('white'))
                    p.setFont(fonte(max(9, cw * 0.42), QFont.DemiBold))
                else:
                    p.setPen(c.sub if d.weekday() in (5, 6) else c.texto)
                    if d in feriado:
                        p.setPen(QColor('#34c759'))
                    p.setFont(fonte(max(9, cw * 0.42)))
                p.drawText(q, Qt.AlignCenter, str(d.day))
                if d in com_ev and d != hoje:
                    p.setPen(Qt.NoPen)
                    p.setBrush(c.sub)
                    p.drawEllipse(QPointF(q.center().x(), q.bottom() - 2), 1.6, 1.6)
                d += timedelta(days=1)

    def dia_em(self, pt):
        ano = self.data.year
        for m in range(1, 13):
            if self.ret_mes(m).contains(pt):
                d = date(ano, m, 1)
                while d.month == m:
                    if self.ret_dia(d).contains(pt):
                        return d
                    d += timedelta(days=1)
                return None
        return None

    def mousePressEvent(self, e):
        d = self.dia_em(QPointF(e.pos()))
        if d:
            self.data = d

    def mouseDoubleClickEvent(self, e):
        d = self.dia_em(QPointF(e.pos()))
        if d:
            self.ir_para.emit(d, 'dia')
        else:
            for m in range(1, 13):
                if self.ret_mes(m).contains(QPointF(e.pos())):
                    self.ir_para.emit(date(self.data.year, m, 1), 'mes')

    def wheelEvent(self, e):
        self.ir_para.emit(somar_meses(self.data, -12 if e.angleDelta().y() > 0 else 12), '')


class CabecalhoGrade(QWidget):
    """Os dias (nome e número) e a faixa de 'dia inteiro' em cima da grade de horas."""

    def __init__(self, grade, pai=None):
        super().__init__(pai)
        self.g = grade

    def altura(self):
        n = max([len(self.g.dia_todo_do(d)) for d in self.g.dias()] + [0])
        return 52 + max(1, n) * 20 + 6

    def rets_dia_todo(self):
        out = []
        for i, d in enumerate(self.g.dias()):
            x, w = self.g.x_col(i), self.g.larg_col()
            for k, o in enumerate(self.g.dia_todo_do(d)):
                out.append((QRectF(x + 2, 52 + k * 20, w - 4, 18), o))
        return out

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        c = self.g.cores
        p.fillRect(self.rect(), c.fundo)
        hoje = self.g.dia_hoje()
        for i, d in enumerate(self.g.dias()):
            x, w = self.g.x_col(i), self.g.larg_col()
            r = QRectF(x, 0, w, 46)
            nome = SEMANA_CURTA[(d.weekday() + 1) % 7]
            if len(self.g.dias()) == 1:
                al = Qt.AlignLeft | Qt.AlignVCenter
                r = r.adjusted(8, 0, 0, 0)
            else:
                al = Qt.AlignCenter
            p.setFont(fonte(13))
            fm = QFontMetricsF(p.font())
            num = str(d.day)
            if d == hoje:
                p.setFont(fonte(13, QFont.DemiBold))
                fm = QFontMetricsF(p.font())
                larg_nome = fm.horizontalAdvance(nome + ' ')
                larg_num = fm.horizontalAdvance(num) + 12
                total = larg_nome + larg_num
                x0 = r.left() if al & Qt.AlignLeft else r.center().x() - total / 2
                p.setPen(VERMELHO)
                p.drawText(QRectF(x0, r.top(), larg_nome, r.height()), Qt.AlignLeft | Qt.AlignVCenter, nome)
                b = QRectF(x0 + larg_nome, r.center().y() - 11, max(22, larg_num), 22)
                p.setPen(Qt.NoPen)
                p.setBrush(VERMELHO)
                p.drawRoundedRect(b, 11, 11)
                p.setPen(QColor('white'))
                p.drawText(b, Qt.AlignCenter, num)
            else:
                p.setPen(c.sub if d.weekday() in (5, 6) else c.texto)
                p.drawText(r, al, f'{nome} {num}')
            p.setPen(QPen(c.linha, 1))
            p.drawLine(QPointF(x, 34), QPointF(x, self.height()))
        p.setPen(c.sub)
        p.setFont(fonte(10))
        p.drawText(QRectF(0, 52, CALHA - 6, 18), Qt.AlignRight | Qt.AlignVCenter, 'dia inteiro')
        for r, o in self.rets_dia_todo():
            desenhar_pilula(p, c, r, o, self.g.eh_sel(o))
        p.setPen(QPen(c.linha_forte, 1))
        p.drawLine(QPointF(0, self.height() - 1), QPointF(self.width(), self.height() - 1))

    def mousePressEvent(self, e):
        pt = QPointF(e.pos())
        for r, o in self.rets_dia_todo():
            if r.contains(pt):
                self.g.selecionar(o)
                return
        self.g.selecionar(None)

    def mouseDoubleClickEvent(self, e):
        pt = QPointF(e.pos())
        for r, o in self.rets_dia_todo():
            if r.contains(pt):
                self.g.abrir_evento.emit(o)
                return
        i = self.g.col_em(pt.x())
        if i is not None and pt.y() > 46:
            d = self.g.dias()[i]
            self.g.criar.emit(d, d + timedelta(days=1), True)
        elif i is not None:
            self.g.ir_para.emit(self.g.dias()[i], 'dia')


class CorpoGrade(QWidget):
    """As 24 horas com os eventos; arrastar cria, move e muda a duração."""

    def __init__(self, grade, pai=None):
        super().__init__(pai)
        self.g = grade
        self.setFixedHeight(int(24 * ALT_HORA) + 1)
        self.setMouseTracking(True)
        self.acao = None           # ('criar'|'mover'|'duracao', ...)

    def paintEvent(self, ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        g, c = self.g, self.g.cores
        p.fillRect(self.rect(), c.fundo)
        for i, d in enumerate(g.dias()):
            if d.weekday() in (5, 6) and len(g.dias()) > 1:
                p.fillRect(QRectF(g.x_col(i), 0, g.larg_col(), self.height()), c.fim_semana)
        p.setFont(fonte(10))
        agora = g.agora()
        for h in range(25):
            y = y_de_hora(h)
            p.setPen(QPen(c.linha, 1))
            p.drawLine(QPointF(CALHA, y), QPointF(self.width(), y))
            if 0 < h < 24 and not (g.dia_hoje() in g.dias() and abs(y - y_de_hora(agora.hour, agora.minute)) < 10):
                p.setPen(c.sub)
                p.drawText(QRectF(0, y - 8, CALHA - 8, 16), Qt.AlignRight | Qt.AlignVCenter, f'{h:02d}:00')
        for i in range(len(g.dias())):
            p.setPen(QPen(c.linha, 1))
            p.drawLine(QPointF(g.x_col(i), 0), QPointF(g.x_col(i), self.height()))
        for r, o in self.rets_eventos():
            self._evento(p, r, o, g.eh_sel(o))
        # fantasma do arrasto
        if self.acao and self.acao[0] in ('criar', 'mover', 'duracao') and self.acao[-1] is not None:
            fant = self.acao[-1]
            r = self.ret_de(fant['inicio'], fant['fim'], fant['col'])
            if r is not None:
                cor = QColor(fant.get('cor') or g.loja.cor('casa'))
                p.setPen(QPen(cor, 1))
                q = QColor(cor)
                q.setAlpha(90)
                p.setBrush(q)
                p.drawRoundedRect(r, 4, 4)
                p.setPen(c.tinta(cor))
                p.setFont(fonte(11, QFont.DemiBold))
                p.drawText(r.adjusted(6, 2, -4, 0), Qt.AlignLeft | Qt.AlignTop,
                           f"{D.texto_hora(fant['inicio'])} – {D.texto_hora(fant['fim'])}")
        # agora: linha vermelha
        if g.dia_hoje() in g.dias():
            y = y_de_hora(agora.hour, agora.minute)
            i = g.dias().index(g.dia_hoje())
            p.setPen(QPen(VERMELHO, 1))
            p.drawLine(QPointF(CALHA, y), QPointF(self.width(), y))
            p.setPen(QPen(VERMELHO, 2))
            p.drawLine(QPointF(g.x_col(i), y), QPointF(g.x_col(i) + g.larg_col(), y))
            p.setBrush(VERMELHO)
            p.setPen(Qt.NoPen)
            p.drawEllipse(QPointF(g.x_col(i), y), 4, 4)
            p.setPen(VERMELHO)
            p.setFont(fonte(10, QFont.DemiBold))
            p.drawText(QRectF(0, y - 8, CALHA - 8, 16), Qt.AlignRight | Qt.AlignVCenter,
                       f'{agora.hour:02d}:{agora.minute:02d}')

    def _evento(self, p, r, o, sel):
        c = self.g.cores
        cor = QColor(o['cor'])
        p.setPen(Qt.NoPen)
        p.setBrush(c.preenchimento(cor, sel))
        p.drawRoundedRect(r, 4, 4)
        p.setBrush(cor)
        cam = QPainterPath()
        cam.addRoundedRect(QRectF(r.left(), r.top(), 3.5, r.height()), 1.5, 1.5)
        p.drawPath(cam)
        p.setPen(QColor('white') if sel else c.tinta(cor))
        p.setFont(fonte(11, QFont.DemiBold))
        fm = QFontMetricsF(p.font())
        txt = r.adjusted(7, 2, -3, -2)
        if r.height() < 30:
            p.drawText(txt, Qt.AlignLeft | Qt.AlignVCenter,
                       fm.elidedText(f"{o['titulo']}  {D.texto_hora(o['inicio'])}", Qt.ElideRight, txt.width()))
            return
        p.drawText(QRectF(txt.left(), txt.top(), txt.width(), 15), Qt.AlignLeft | Qt.AlignVCenter,
                   fm.elidedText(o['titulo'], Qt.ElideRight, txt.width()))
        p.setFont(fonte(11))
        linhas = [D.texto_hora(o['inicio'])]
        if o.get('local'):
            linhas.insert(0, o['local'])
        fm = QFontMetricsF(p.font())
        y = txt.top() + 15
        for l in linhas:
            if y + 14 > txt.bottom() + 2:
                break
            p.drawText(QRectF(txt.left(), y, txt.width(), 14), Qt.AlignLeft | Qt.AlignVCenter,
                       fm.elidedText(l, Qt.ElideRight, txt.width()))
            y += 14

    def ret_de(self, ini, fim, col):
        if col is None:
            return None
        x, w = self.g.x_col(col), self.g.larg_col()
        y0 = y_de_hora(ini.hour, ini.minute)
        dia = self.g.dias()[col]
        if fim.date() > dia:
            y1 = 24 * ALT_HORA
        else:
            y1 = y_de_hora(fim.hour, fim.minute)
        return QRectF(x + 1, y0 + 1, w - 6, max(18, y1 - y0 - 2))

    def rets_eventos(self):
        out = []
        for i, d in enumerate(self.g.dias()):
            x, w = self.g.x_col(i), self.g.larg_col() - 6
            for o, col, n in colunas_sobrepostas(self.g.com_hora_do(d)):
                ini = max(o['inicio'], datetime.combine(d, time(0)))
                fim = min(o['fim'], datetime.combine(d + timedelta(days=1), time(0)))
                y0 = y_de_hora(ini.hour, ini.minute)
                y1 = 24 * ALT_HORA if fim.date() > d else y_de_hora(fim.hour, fim.minute)
                cw = w / n
                out.append((QRectF(x + 1 + col * cw, y0 + 1, cw - 2, max(18.0, y1 - y0 - 2)), o))
        return out

    def evento_em(self, pt):
        for r, o in reversed(self.rets_eventos()):
            if r.contains(pt):
                return r, o
        return None, None

    def momento_em(self, pt):
        i = self.g.col_em(pt.x())
        if i is None:
            return None, None
        m = minutos_de_y(pt.y())
        return i, datetime.combine(self.g.dias()[i], time(0)) + timedelta(minutes=m)

    def mousePressEvent(self, e):
        if e.button() != Qt.LeftButton:
            return
        pt = QPointF(e.pos())
        r, o = self.evento_em(pt)
        self.g.selecionar(o)
        col, t = self.momento_em(pt)
        if o is not None:
            if o['calendario'] == 'feriados':
                self.acao = None
                return
            modo = 'duracao' if pt.y() > r.bottom() - 6 else 'mover'
            self.acao = (modo, o, col, t, pt, None)
        elif col is not None:
            self.acao = ('criar', col, t, pt, None)
        else:
            self.acao = None

    def mouseMoveEvent(self, e):
        pt = QPointF(e.pos())
        if not self.acao:
            r, o = self.evento_em(pt)
            self.setCursor(Qt.SizeVerCursor if o is not None and pt.y() > r.bottom() - 6 else Qt.ArrowCursor)
            return
        col, t = self.momento_em(pt)
        if col is None:
            return
        if self.acao[0] == 'criar':
            _k, col0, t0, pt0, _f = self.acao
            if abs(pt.y() - pt0.y()) < 4:
                return
            a, b = sorted([t0, t])
            if b == a:
                b = a + timedelta(minutes=PASSO_MIN)
            self.acao = ('criar', col0, t0, pt0, {'inicio': a, 'fim': b, 'col': col0})
        else:
            modo, o, col0, t0, pt0, _f = self.acao
            if (pt - pt0).manhattanLength() < 4:
                return
            if modo == 'mover':
                dd = timedelta(days=col - col0) + (t - t0)
                ini, fim = o['inicio'] + dd, o['fim'] + dd
                c = self.g.dias().index(ini.date()) if ini.date() in self.g.dias() else None
            else:
                ini, fim = o['inicio'], max(o['inicio'] + timedelta(minutes=PASSO_MIN),
                                            datetime.combine(self.g.dias()[col], time(0)) +
                                            timedelta(minutes=minutos_de_y(pt.y())))
                c = self.g.dias().index(ini.date()) if ini.date() in self.g.dias() else None
            self.acao = (modo, o, col0, t0, pt0, {'inicio': ini, 'fim': fim, 'col': c, 'cor': o['cor']})
        self.update()

    def mouseReleaseEvent(self, e):
        a, self.acao = self.acao, None
        if not a:
            return
        fant = a[-1]
        if a[0] == 'criar' and fant:
            self.g.criar.emit(fant['inicio'], fant['fim'], False)
        elif a[0] in ('mover', 'duracao') and fant and (fant['inicio'], fant['fim']) != (a[1]['inicio'], a[1]['fim']):
            self.g.mover.emit(a[1], fant['inicio'], fant['fim'])
        self.update()

    def mouseDoubleClickEvent(self, e):
        pt = QPointF(e.pos())
        _r, o = self.evento_em(pt)
        if o is not None:
            self.acao = None
            self.g.abrir_evento.emit(o)
            return
        col, t = self.momento_em(pt)
        if col is not None:
            t = t.replace(minute=0) if t.minute < 30 else t.replace(minute=30)
            self.acao = None
            self.g.criar.emit(t, t + timedelta(hours=1), False)


class VistaGrade(Vista):
    """Dia (1 coluna) ou Semana (7 colunas)."""

    def __init__(self, loja, n=7, pai=None):
        super().__init__(loja, pai)
        self.n = n
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(0)
        self.cab = CabecalhoGrade(self)
        v.addWidget(self.cab)
        self.rol = QScrollArea()
        self.rol.setFrameShape(QScrollArea.NoFrame)
        self.rol.setWidgetResizable(True)
        self.rol.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.corpo = CorpoGrade(self)
        self.rol.setWidget(self.corpo)
        v.addWidget(self.rol, 1)
        self._ocs = None
        QTimer.singleShot(0, lambda: self.rolar_para(6.75))

    def rolar_para(self, hora):
        self.rol.verticalScrollBar().setValue(int(y_de_hora(hora)))

    def dias(self):
        if self.n == 1:
            return [self.data]
        s = inicio_semana(self.data)
        return [s + timedelta(days=i) for i in range(7)]

    def larg_col(self):
        return (self.corpo.width() - CALHA) / self.n

    def x_col(self, i):
        return CALHA + i * self.larg_col()

    def col_em(self, x):
        if x < CALHA:
            return None
        i = int((x - CALHA) // self.larg_col())
        return i if 0 <= i < self.n else None

    def ocs(self):
        ds = self.dias()
        return self.loja.ocorrencias(ds[0], ds[-1] + timedelta(days=1))

    def dia_todo_do(self, d):
        return [o for o in self.ocs() if o['dia_todo'] and D.dia_de(o['inicio']) <= d < D.dia_de(o['fim'])]

    def com_hora_do(self, d):
        ini, fim = datetime.combine(d, time(0)), datetime.combine(d + timedelta(days=1), time(0))
        return [o for o in self.ocs() if not o['dia_todo'] and o['inicio'] < fim and
                (o['fim'] > ini or o['inicio'] >= ini)]

    def update(self):
        self.cab.setFixedHeight(self.cab.altura())
        self.cab.update()
        self.corpo.update()
        super().update()


class MiniMes(QWidget):
    escolhido = pyqtSignal(object)

    def __init__(self, pai=None):
        super().__init__(pai)
        self.mes = date.today().replace(day=1)
        self.marcado = (date.today(), date.today())
        self.hoje = None
        self.cores = Cores(True)
        self.setFixedHeight(200)

    def ret_dia(self, d):
        p0, _n = semanas_do_mes(self.mes.year, self.mes.month)
        i = (d - p0).days
        lin, col = divmod(i, 7)
        w = (self.width() - 16) / 7
        return QRectF(8 + col * w, 50 + lin * 24, w, 24)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        c = self.cores
        p.setFont(fonte(12, QFont.DemiBold))
        p.setPen(c.texto)
        p.drawText(QRectF(12, 4, self.width(), 22), Qt.AlignLeft | Qt.AlignVCenter,
                   f'{D.MESES[self.mes.month - 1].capitalize()} de {self.mes.year}')
        p.setPen(c.sub)
        p.setFont(fonte(13))
        p.drawText(self.ret_seta(-1), Qt.AlignCenter, '‹')
        p.drawText(self.ret_seta(1), Qt.AlignCenter, '›')
        w = (self.width() - 16) / 7
        p.setFont(fonte(10))
        for i, l in enumerate(SEMANA_LETRA):
            p.drawText(QRectF(8 + i * w, 28, w, 18), Qt.AlignCenter, l)
        p0, n = semanas_do_mes(self.mes.year, self.mes.month)
        hoje = self.hoje or date.today()
        a, b = self.marcado
        for k in range(n * 7):
            d = p0 + timedelta(days=k)
            r = self.ret_dia(d)
            if a <= d <= b:
                p.setPen(Qt.NoPen)
                p.setBrush(c.sel)
                p.drawRect(r.adjusted(0, 2, 0, -2))
            if d == hoje:
                p.setPen(Qt.NoPen)
                p.setBrush(VERMELHO)
                p.drawEllipse(r.center(), 10, 10)
                p.setPen(QColor('white'))
            else:
                p.setPen(c.texto if d.month == self.mes.month else c.fora)
            p.setFont(fonte(11))
            p.drawText(r, Qt.AlignCenter, str(d.day))

    def ret_seta(self, k):
        return QRectF(self.width() - (52 if k < 0 else 28), 4, 22, 22)

    def mousePressEvent(self, e):
        pt = QPointF(e.pos())
        for k in (-1, 1):
            if self.ret_seta(k).contains(pt):
                self.mes = somar_meses(self.mes, k)
                self.update()
                return
        p0, n = semanas_do_mes(self.mes.year, self.mes.month)
        for k in range(n * 7):
            d = p0 + timedelta(days=k)
            if self.ret_dia(d).contains(pt):
                self.escolhido.emit(d)
                return


class ListaCalendarios(QWidget):
    alternado = pyqtSignal(str, bool)
    menu = pyqtSignal(str, object)
    ALT = 26

    def __init__(self, loja, pai=None):
        super().__init__(pai)
        self.loja = loja
        self.cores = Cores(True)

    def grupos(self):
        return [('No Meu Computador', self.loja.editaveis()),
                ('Outros', [c for c in self.loja.calendarios if c.get('leitura')])]

    def linhas(self):
        out, y = [], 10
        for nome, cals in self.grupos():
            if not cals:
                continue
            out.append((QRectF(0, y, self.width(), 22), nome, None))
            y += 24
            for c in cals:
                out.append((QRectF(0, y, self.width(), self.ALT), c['nome'], c))
                y += self.ALT
            y += 8
        return out

    def sizeHint(self):
        ls = self.linhas()
        return QSize(220, int(ls[-1][0].bottom() + 10) if ls else 40)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        c = self.cores
        for r, nome, cal in self.linhas():
            if cal is None:
                p.setPen(c.sub)
                p.setFont(fonte(11, QFont.DemiBold))
                p.drawText(r.adjusted(14, 0, 0, 0), Qt.AlignLeft | Qt.AlignVCenter, nome)
                continue
            cor = QColor(cal['cor'])
            caixa = QRectF(r.left() + 16, r.center().y() - 7, 14, 14)
            p.setPen(QPen(cor, 1.6))
            p.setBrush(cor if cal.get('visivel', True) else Qt.NoBrush)
            p.drawRoundedRect(caixa, 3.5, 3.5)
            if cal.get('visivel', True):
                p.setPen(QPen(QColor('white'), 1.8, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
                cam = QPainterPath()
                cam.moveTo(caixa.left() + 3.2, caixa.center().y())
                cam.lineTo(caixa.left() + 6, caixa.bottom() - 3.4)
                cam.lineTo(caixa.right() - 3, caixa.top() + 3.4)
                p.setBrush(Qt.NoBrush)
                p.drawPath(cam)
            p.setPen(c.texto)
            p.setFont(fonte(13))
            p.drawText(r.adjusted(38, 0, -6, 0), Qt.AlignLeft | Qt.AlignVCenter,
                       QFontMetricsF(p.font()).elidedText(nome, Qt.ElideRight, r.width() - 44))

    def mousePressEvent(self, e):
        pt = QPointF(e.pos())
        for r, _n, cal in self.linhas():
            if cal is not None and r.contains(pt):
                if e.button() == Qt.RightButton:
                    self.menu.emit(cal['id'], e.globalPos())
                else:
                    self.alternado.emit(cal['id'], not cal.get('visivel', True))
                return


class Segmentos(QWidget):
    escolhido = pyqtSignal(str)

    def __init__(self, pai=None):
        super().__init__(pai)
        self.atual = 'mes'
        self.cores = Cores(True)
        self.setFixedSize(280, 26)

    def rets(self):
        w = self.width() / len(VISTAS)
        return [QRectF(i * w, 0, w, self.height()) for i in range(len(VISTAS))]

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        c = self.cores
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(255, 255, 255, 18) if c.escuro else QColor(0, 0, 0, 14))
        p.drawRoundedRect(QRectF(self.rect()), 7, 7)
        for (k, n, _a), r in zip(VISTAS, self.rets()):
            if k == self.atual:
                p.setPen(Qt.NoPen)
                p.setBrush(QColor('#636366') if c.escuro else QColor('#ffffff'))
                p.drawRoundedRect(r.adjusted(2, 2, -2, -2), 5, 5)
            p.setPen(c.texto)
            p.setFont(fonte(12, QFont.Medium if k == self.atual else QFont.Normal))
            p.drawText(r, Qt.AlignCenter, n)

    def mousePressEvent(self, e):
        for (k, _n, _a), r in zip(VISTAS, self.rets()):
            if r.contains(QPointF(e.pos())):
                self.escolhido.emit(k)


class BotaoTexto(QPushButton):
    """Botão sem moldura da barra (‹, Hoje, ›, +, lateral) desenhado aqui."""

    def __init__(self, texto, dica='', pai=None, largura=30):
        super().__init__(pai)
        self.texto = texto
        self.cores = Cores(True)
        self.setFixedSize(largura, 26)
        self.setToolTip(dica)
        self.setFocusPolicy(Qt.NoFocus)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        c = self.cores
        r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        if self.texto == 'Hoje':
            p.setPen(QPen(c.linha_forte, 1))
            p.setBrush(QColor(255, 255, 255, 20) if c.escuro else QColor('#ffffff'))
            p.drawRoundedRect(r, 6, 6)
        elif self.underMouse() or self.isDown():
            p.setPen(Qt.NoPen)
            p.setBrush(c.sel)
            p.drawRoundedRect(r, 6, 6)
        pen = QPen(c.texto, 1.6, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
        p.setPen(pen)
        cx, cy = r.center().x(), r.center().y()
        if self.texto in ('‹', '›'):
            s = -1 if self.texto == '‹' else 1
            p.drawPolyline(QPointF(cx - 2.5 * s, cy - 5), QPointF(cx + 2.5 * s, cy), QPointF(cx - 2.5 * s, cy + 5))
        elif self.texto == '+':
            p.drawLine(QPointF(cx - 6, cy), QPointF(cx + 6, cy))
            p.drawLine(QPointF(cx, cy - 6), QPointF(cx, cy + 6))
        elif self.texto == 'lateral':
            q = QRectF(cx - 9, cy - 7, 18, 14)
            p.setBrush(Qt.NoBrush)
            p.drawRoundedRect(q, 3, 3)
            p.drawLine(QPointF(q.left() + 6, q.top()), QPointF(q.left() + 6, q.bottom()))
        else:
            p.setFont(fonte(12))
            p.drawText(r, Qt.AlignCenter, self.texto)


# ---------------------------------------------------------------- janela
class Calendario(QMainWindow):
    def __init__(self, loja=None):
        super().__init__()
        self.setWindowTitle(NOME)
        self.loja = loja or D.Loja()
        self.escuro = None
        self.vista = 'mes'
        self.data = date.today()
        self.cfg = self._ler_cfg()
        central = QWidget()
        central.setObjectName('central')
        self.setCentralWidget(central)
        fora = QHBoxLayout(central)
        fora.setContentsMargins(0, 0, 0, 0)
        fora.setSpacing(0)
        # lateral
        self.lateral = QWidget()
        self.lateral.setObjectName('lateral')
        self.lateral.setAttribute(Qt.WA_StyledBackground, True)
        self.lateral.setFixedWidth(220)
        lv = QVBoxLayout(self.lateral)
        lv.setContentsMargins(0, 8, 0, 8)
        self.lista_cal = ListaCalendarios(self.loja)
        self.lista_cal.alternado.connect(self._mostrar_cal)
        self.lista_cal.menu.connect(self._menu_cal)
        lv.addWidget(self.lista_cal)
        lv.addStretch(1)
        self.mini = MiniMes()
        self.mini.escolhido.connect(lambda d: self.ir(d))
        lv.addWidget(self.mini)
        fora.addWidget(self.lateral)
        # principal
        corpo = QWidget()
        cv = QVBoxLayout(corpo)
        cv.setContentsMargins(0, 0, 0, 0)
        cv.setSpacing(0)
        barra = QWidget()
        barra.setObjectName('barra')
        barra.setAttribute(Qt.WA_StyledBackground, True)
        barra.setFixedHeight(46)
        bh = QHBoxLayout(barra)
        bh.setContentsMargins(10, 0, 10, 0)
        self.b_lateral = BotaoTexto('lateral', 'Mostrar ou ocultar a lista de calendários')
        self.b_lateral.clicked.connect(self.alternar_lateral)
        bh.addWidget(self.b_lateral)
        self.b_novo = BotaoTexto('+', 'Novo evento (⌘N)')
        self.b_novo.clicked.connect(self.novo_evento)
        bh.addWidget(self.b_novo)
        bh.addStretch(1)
        self.seg = Segmentos()
        self.seg.escolhido.connect(self.definir_vista)
        bh.addWidget(self.seg)
        bh.addStretch(1)
        self.busca = QLineEdit()
        self.busca.setPlaceholderText('Buscar')
        self.busca.setClearButtonEnabled(True)
        self.busca.setFixedWidth(200)
        self.busca.textChanged.connect(self.buscar)
        self.busca.returnPressed.connect(self._abrir_primeiro)
        bh.addWidget(self.busca)
        cv.addWidget(barra)
        cab = QWidget()
        cab.setObjectName('cab')
        ch = QHBoxLayout(cab)
        ch.setContentsMargins(18, 10, 14, 6)
        self.titulo = QLabel()
        self.titulo.setObjectName('titulo')
        self.subtitulo = QLabel()
        self.subtitulo.setObjectName('subtitulo')
        ch.addWidget(self.titulo)
        ch.addWidget(self.subtitulo)
        ch.addStretch(1)
        self.b_ant = BotaoTexto('‹', 'Anterior (⌘←)')
        self.b_hoje = BotaoTexto('Hoje', 'Ir para hoje (⌘T)', largura=54)
        self.b_prox = BotaoTexto('›', 'Próximo (⌘→)')
        self.b_ant.clicked.connect(lambda: self.passo(-1))
        self.b_hoje.clicked.connect(self.ir_hoje)
        self.b_prox.clicked.connect(lambda: self.passo(1))
        for b in (self.b_ant, self.b_hoje, self.b_prox):
            ch.addWidget(b)
        cv.addWidget(cab)
        meio = QHBoxLayout()
        meio.setSpacing(0)
        self.pilha = QStackedWidget()
        self.v_dia = VistaGrade(self.loja, 1)
        self.v_semana = VistaGrade(self.loja, 7)
        self.v_mes = VistaMes(self.loja)
        self.v_ano = VistaAno(self.loja)
        self.vistas = {'dia': self.v_dia, 'semana': self.v_semana, 'mes': self.v_mes, 'ano': self.v_ano}
        for v in self.vistas.values():
            self.pilha.addWidget(v)
            v.abrir_evento.connect(self.editar)
            v.criar.connect(self.criar)
            v.mover.connect(self.mover)
            v.ir_para.connect(lambda d, vista: self.ir(d, vista or None))
            v.selecionado.connect(self._selecionou)
        meio.addWidget(self.pilha, 1)
        self.resultados = QListWidget()
        self.resultados.setObjectName('resultados')
        self.resultados.setFixedWidth(280)
        self.resultados.setVisible(False)
        self.resultados.itemActivated.connect(self._resultado)
        self.resultados.itemClicked.connect(self._resultado)
        meio.addWidget(self.resultados)
        cv.addLayout(meio, 1)
        fora.addWidget(corpo, 1)
        self.selecao = None
        self._menus()
        self.resize(1100, 720)
        self.setMinimumSize(760, 520)
        self.lateral.setVisible(self.cfg.get('lateral', True))
        self._aparencia()
        self.definir_vista(self.cfg.get('vista', 'mes'))
        self.vigia = QFileSystemWatcher(self)
        self._vigiar()
        self.vigia.fileChanged.connect(lambda *_: (self._vigiar(), QTimer.singleShot(150, self._aparencia)))
        self.vigia.directoryChanged.connect(lambda *_: (self._vigiar(), QTimer.singleShot(150, self._aparencia)))
        self.vigia_dados = QFileSystemWatcher([self.loja.pasta], self)
        self.vigia_dados.directoryChanged.connect(lambda *_: QTimer.singleShot(400, self._recarregar))
        self.minuto = QTimer(self, interval=60000)
        self.minuto.timeout.connect(self.atualizar)
        self.minuto.start()

    # ---------- configuração
    def _ler_cfg(self):
        try:
            with open(CONFIG, encoding='utf-8') as f:
                d = json.load(f)
            return d if isinstance(d, dict) else {}
        except (OSError, ValueError):
            return {}

    def salvar_cfg(self):
        self.cfg.update(vista=self.vista, lateral=self.lateral.isVisibleTo(self))
        try:
            os.makedirs(os.path.dirname(CONFIG), exist_ok=True)
            with open(CONFIG + '.tmp', 'w', encoding='utf-8') as f:
                json.dump(self.cfg, f)
            os.replace(CONFIG + '.tmp', CONFIG)
        except OSError:
            pass

    def _recarregar(self):
        if self.loja.recarregar_se_mudou():
            self.atualizar()

    def _vigiar(self):
        for p in (APARENCIA, os.path.dirname(APARENCIA)):
            if os.path.exists(p) and p not in self.vigia.files() + self.vigia.directories():
                self.vigia.addPath(p)

    # ---------- aparência
    def _pintaveis(self):
        return [self.v_dia, self.v_semana, self.v_mes, self.v_ano, self.mini, self.lista_cal, self.seg,
                self.b_lateral, self.b_novo, self.b_ant, self.b_hoje, self.b_prox]

    def _aparencia(self):
        escuro = tema_escuro()
        if escuro == self.escuro:
            return
        self.escuro = escuro
        c = Cores(escuro)
        QApplication.instance().setPalette(paleta(escuro))
        for w in self._pintaveis():
            w.cores = c
        hx = lambda q: q.name()       # noqa: E731
        borda = '#000000' if escuro else '#d4d4d8'
        self.setStyleSheet(f"""
            QMainWindow, QWidget#central, QWidget#cab {{ background: {hx(c.fundo)}; }}
            QWidget#lateral {{ background: {hx(c.lateral)}; border-right: 1px solid {borda}; }}
            QWidget#barra {{ background: {hx(c.barra)}; border-bottom: 1px solid {borda}; }}
            QLabel#titulo {{ color: {hx(c.texto)}; font-size: 26px; font-weight: 700; }}
            QLabel#subtitulo {{ color: {hx(c.sub)}; font-size: 20px; padding-left: 6px; padding-top: 4px; }}
            QLineEdit {{ background: {'#3a3a3c' if escuro else '#ffffff'}; color: {hx(c.texto)};
                         border: 1px solid {c.linha.name(QColor.HexArgb)}; border-radius: 6px; padding: 3px 8px; }}
            QListWidget#resultados {{ background: {hx(c.lateral)}; color: {hx(c.texto)}; border: none;
                                      border-left: 1px solid {borda}; outline: none; }}
            QListWidget#resultados::item {{ padding: 6px 10px; border-bottom: 1px solid
                                            {c.linha.name(QColor.HexArgb)}; }}
            QListWidget#resultados::item:selected {{ background: #0a84ff; color: white; }}
            QScrollArea {{ background: {hx(c.fundo)}; border: none; }}
            QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
            QScrollBar::handle:vertical {{ background: {'rgba(255,255,255,70)' if escuro else 'rgba(0,0,0,60)'};
                                           border-radius: 3px; min-height: 30px; }}
            QScrollBar::add-line, QScrollBar::sub-line, QScrollBar::add-page, QScrollBar::sub-page
                {{ background: none; height: 0; width: 0; }}
        """ + css_formularios(escuro) + f"""
            QLineEdit#tituloEvento {{ background: transparent; border: none; font-size: 19px; font-weight: 700;
                                      padding: 2px 2px; }}
        """)
        self.atualizar()

    def changeEvent(self, e):
        if e.type() == QEvent.ApplicationPaletteChange and not getattr(self, '_pintando', False):
            self._pintando = True
            esc, self.escuro = self.escuro, None
            self._aparencia() if tema_escuro() != esc else setattr(self, 'escuro', esc)
            self._pintando = False
        super().changeEvent(e)

    # ---------- navegação
    def definir_vista(self, k):
        if k not in self.vistas:
            k = 'mes'
        self.vista = k
        self.seg.atual = k
        self.pilha.setCurrentWidget(self.vistas[k])
        for kk, a in self.a_vistas.items():
            a.setChecked(kk == k)
        self.atualizar()

    def ir(self, d, vista=None):
        self.data = d
        if vista:
            self.definir_vista(vista)
        else:
            self.atualizar()

    def ir_hoje(self):
        self.ir(date.today())
        if self.vista in ('dia', 'semana'):
            n = datetime.now()
            self.vistas[self.vista].rolar_para(max(0, n.hour - 2))

    def passo(self, n):
        self.ir(avancar(self.vista, self.data, n))

    def atualizar(self):
        v = self.vistas[self.vista]
        v.data = self.data
        v.update()
        t, s = titulo_periodo(self.vista, self.data)
        if self.vista in ('mes', 'semana'):
            partes = t.split(' de ')
            self.titulo.setText(partes[0].capitalize() if len(partes) == 2 else t)
            self.subtitulo.setText(partes[1] if len(partes) == 2 else '')
        else:
            self.titulo.setText(t)
            self.subtitulo.setText(s)
        self.mini.mes = self.data.replace(day=1)
        if self.vista == 'semana':
            s0 = inicio_semana(self.data)
            self.mini.marcado = (s0, s0 + timedelta(days=6))
        elif self.vista == 'dia':
            self.mini.marcado = (self.data, self.data)
        else:
            self.mini.marcado = (date.min, date.min)
        self.mini.update()
        self.lista_cal.setMinimumHeight(self.lista_cal.sizeHint().height())
        self.lista_cal.update()
        nome = dict((k, n) for k, n, _ in VISTAS)[self.vista]
        self.setWindowTitle(f'{NOME} — {nome}')

    def alternar_lateral(self):
        self.lateral.setVisible(not self.lateral.isVisible())
        self.salvar_cfg()

    # ---------- calendários
    def _mostrar_cal(self, cid, v):
        self.loja.mostrar(cid, v)
        self.atualizar()

    def _menu_cal(self, cid, pos):
        c = self.loja.calendario(cid)
        m = macmenu.Menu('', self) if macmenu else QMenu(self)
        if not c.get('leitura'):
            m.addAction('Renomear…', lambda: self.renomear_cal(cid))
        cores = m.addMenu('Cor')
        for n, h in D.CORES:
            cores.addAction(bolinha(h), n.capitalize(), lambda h=h: (self.loja.renomear(cid, cor=h), self.atualizar()))
        m.addAction('Exportar…', lambda: self.exportar(cid))
        if not c.get('leitura'):
            m.addSeparator()
            m.addAction('Apagar', lambda: self.apagar_cal(cid))
        m.exec_(pos)

    def novo_calendario(self, nome=None):
        if nome is None:
            nome, ok = QInputDialog.getText(self, 'Novo Calendário', 'Nome:')
            if not ok or not nome.strip():
                return None
        cid = self.loja.novo_calendario(nome.strip())
        self.atualizar()
        return cid

    def renomear_cal(self, cid):
        c = self.loja.calendario(cid)
        nome, ok = QInputDialog.getText(self, 'Renomear', 'Nome:', QLineEdit.Normal, c['nome'])
        if ok and nome.strip():
            self.loja.renomear(cid, nome.strip())
            self.atualizar()

    def apagar_cal(self, cid):
        c = self.loja.calendario(cid)
        r = QMessageBox.question(self, 'Apagar calendário', f'Apagar o calendário "{c["nome"]}" e os eventos dele?')
        if r == QMessageBox.Yes:
            self.loja.apagar_calendario(cid)
            self.atualizar()

    # ---------- eventos
    def _selecionou(self, o):
        self.selecao = o

    def cal_padrao(self):
        vis = [c for c in self.loja.editaveis() if c.get('visivel', True)]
        return (vis or self.loja.editaveis())[0]['id']

    def novo_evento(self):
        if self.vista in ('dia', 'semana'):
            agora = datetime.now()
            ini = datetime.combine(self.data, time((agora.hour + 1) % 24))
            self.criar(ini, ini + timedelta(hours=1), False)
        else:
            self.criar(self.data, self.data + timedelta(days=1), True)

    def criar(self, ini, fim, dia_todo, dialogo=True):
        e = D.novo_evento(ini, fim, dia_todo=dia_todo, calendario=self.cal_padrao())
        if dialogo:
            d = EditorEvento(self.loja, e, True, self)
            if d.exec_() != QDialog.Accepted:
                return None
            e = d.resultado()
        self.loja.gravar_evento(e)
        self.atualizar()
        return e

    def perguntar_repeticao(self, verbo='alterar'):
        """'este', 'todos' ou None (cancelar)."""
        if os.environ.get('POMAR_CALENDARIO_RESPOSTA'):          # testes
            return os.environ['POMAR_CALENDARIO_RESPOSTA'] or None
        m = QMessageBox(self)
        m.setWindowTitle('Evento que se repete')
        m.setText(f'Você quer {verbo} só este evento ou todos os eventos da série?')
        este = m.addButton('Só Este Evento', QMessageBox.AcceptRole)
        todos = m.addButton('Todos os Eventos', QMessageBox.AcceptRole)
        m.addButton('Cancelar', QMessageBox.RejectRole)
        m.exec_()
        return 'este' if m.clickedButton() is este else 'todos' if m.clickedButton() is todos else None

    def editar(self, o, dialogo=True):
        if o['calendario'] == 'feriados':
            QMessageBox.information(self, o['titulo'], D.texto_quando(o) + '\nFeriados do Brasil')
            return
        base = self.loja.evento(o['uid'], o.get('recorrencia')) or self.loja.evento(o['uid'])
        if base is None:
            return
        ver = dict(base)
        if o['repete'] and base.get('rrule'):
            ver.update(inicio=o['inicio'], fim=o['fim'])
        d = EditorEvento(self.loja, ver, False, self)
        if not dialogo or d.exec_() != QDialog.Accepted:
            return
        if d.apagar:
            self.apagar(o)
            return
        novo = d.resultado()
        if o['repete'] and base.get('rrule'):
            r = self.perguntar_repeticao()
            if r is None:
                return
            if r == 'este':
                ex = self.loja.separar_ocorrencia(o)
                novo.update(uid=ex['uid'], recorrencia=ex['recorrencia'], rrule=None, exdatas=[])
            else:
                dd = D.como_datetime(novo['inicio']) - D.como_datetime(o['inicio'])
                dur = D.como_datetime(novo['fim']) - D.como_datetime(novo['inicio'])
                b0 = base['inicio']
                if isinstance(b0, datetime) != isinstance(novo['inicio'], datetime):   # trocou "dia inteiro"
                    b0 = datetime.combine(b0, novo['inicio'].time()) if isinstance(novo['inicio'], datetime) \
                        else b0.date()
                    dd = timedelta(days=dd.days)
                novo['inicio'] = b0 + (dd if isinstance(b0, datetime) else timedelta(days=dd.days))
                if dd:
                    self.loja.deslocar_serie(base['uid'], dd)
                    novo['exdatas'] = base.get('exdatas', [])
                novo['fim'] = novo['inicio'] + (dur if isinstance(novo['inicio'], datetime)
                                                else timedelta(days=dur.days))
        self.loja.gravar_evento(novo)
        self.atualizar()

    def mover(self, o, ini, fim):
        base = self.loja.evento(o['uid'], o.get('recorrencia')) or self.loja.evento(o['uid'])
        if base is None:
            return
        if o['repete'] and base.get('rrule'):
            r = self.perguntar_repeticao('mover')
            if r is None:
                self.atualizar()
                return
            if r == 'este':
                e = self.loja.separar_ocorrencia(o)
                e.update(inicio=ini, fim=fim)
                self.loja.gravar_evento(e)
            else:
                dd_i = D.como_datetime(ini) - D.como_datetime(o['inicio'])
                dd_f = D.como_datetime(fim) - D.como_datetime(o['fim'])
                if not isinstance(base['inicio'], datetime):
                    dd_i, dd_f = timedelta(days=dd_i.days), timedelta(days=dd_f.days)
                self.loja.deslocar_serie(base['uid'], D.como_datetime(ini) - D.como_datetime(o['inicio']))
                base.update(inicio=base['inicio'] + dd_i, fim=base['fim'] + dd_f)
                self.loja.gravar_evento(base)
        else:
            base.update(inicio=ini, fim=fim)
            self.loja.gravar_evento(base)
        self.atualizar()

    def apagar(self, o=None):
        o = o or self.selecao
        if not o or o['calendario'] == 'feriados':
            return
        base = self.loja.evento(o['uid'])
        if o['repete'] and base and base.get('rrule'):
            r = self.perguntar_repeticao('apagar')
            if r is None:
                return
            if r == 'este':
                self.loja.apagar_ocorrencia(o['uid'], o['original'])
            else:
                self.loja.apagar_evento(o['uid'])
        else:
            self.loja.apagar_evento(o['uid'], o.get('recorrencia'))
        self.selecao = None
        for v in self.vistas.values():
            v.sel = None
        self.atualizar()

    # ---------- busca
    def focar_busca(self):
        self.busca.setFocus()
        self.busca.selectAll()

    def buscar(self, t):
        self.resultados.clear()
        r = self.loja.buscar(t) if t.strip() else []
        self.resultados.setVisible(bool(t.strip()))
        for o in r:
            d = D.dia_de(o['inicio'])
            it = QListWidgetItem(bolinha(o['cor']), f"{o['titulo']}\n{d.day:02d}/{d.month:02d}/{d.year}  ·  "
                                                    + ('dia inteiro' if o['dia_todo'] else D.texto_hora(o['inicio'])))
            it.setData(Qt.UserRole, o)
            self.resultados.addItem(it)
        if t.strip() and not r:
            it = QListWidgetItem('Nenhum resultado')
            it.setFlags(Qt.NoItemFlags)
            self.resultados.addItem(it)
        return r

    def _resultado(self, it):
        o = it.data(Qt.UserRole)
        if not o:
            return
        self.ir(D.dia_de(o['inicio']), 'dia' if self.vista == 'ano' else None)
        v = self.vistas[self.vista]
        v.sel = (o['uid'], o['original'])
        self.selecao = o
        if self.vista in ('dia', 'semana') and not o['dia_todo']:
            v.rolar_para(max(0, o['inicio'].hour - 1))
        v.update()

    def _abrir_primeiro(self):
        if self.resultados.count() and self.resultados.item(0).data(Qt.UserRole):
            self._resultado(self.resultados.item(0))

    # ---------- importar / exportar
    def importar(self, caminho=None):
        if caminho is None:
            caminho, _f = QFileDialog.getOpenFileName(self, 'Importar', os.path.expanduser('~'),
                                                      'iCalendar (*.ics *.ical *.ifb);;Todos (*)')
            if not caminho:
                return None
        try:
            with open(caminho, encoding='utf-8', errors='replace') as f:
                cid, n = self.loja.importar(f.read())
        except OSError as e:
            QMessageBox.warning(self, 'Importar', f'Não foi possível ler o arquivo:\n{e}')
            return None
        self.atualizar()
        if not os.environ.get('POMAR_CALENDARIO_RESPOSTA'):
            QMessageBox.information(self, 'Importar', f'{n} evento(s) importado(s) em "{self.loja.calendario(cid)["nome"]}".')
        return cid, n

    def exportar(self, cid, caminho=None):
        c = self.loja.calendario(cid)
        if caminho is None:
            caminho, _f = QFileDialog.getSaveFileName(self, 'Exportar', os.path.expanduser(f'~/{c["nome"]}.ics'),
                                                      'iCalendar (*.ics)')
            if not caminho:
                return None
        with open(caminho, 'w', encoding='utf-8', newline='') as f:
            f.write(self.loja.exportar(cid))
        return caminho

    # ---------- menus
    def _menus(self):
        def acao(menu, nome, atalhos, f, marcavel=False):
            a = QAction(nome, self)
            if atalhos:
                a.setShortcuts([QKeySequence(x) for x in (atalhos if isinstance(atalhos, (list, tuple)) else [atalhos])])
            a.setCheckable(marcavel)
            a.triggered.connect(lambda *_: f())
            menu.addAction(a)
            self.addAction(a)
            return a
        b = self.menuBar()
        m = b.addMenu('Arquivo')
        acao(m, 'Novo Evento', 'Ctrl+N', self.novo_evento)
        acao(m, 'Novo Calendário…', 'Ctrl+Alt+N', self.novo_calendario)
        m.addSeparator()
        acao(m, 'Importar…', 'Ctrl+Shift+I', self.importar)
        exp = m.addMenu('Exportar')
        exp.aboutToShow.connect(lambda: self._menu_exportar(exp))
        m.addSeparator()
        acao(m, 'Fechar', 'Ctrl+W', self.close)
        acao(m, 'Sair do Calendário', 'Ctrl+Q', self.close)
        m = b.addMenu('Editar')
        acao(m, 'Apagar', ['Del', 'Backspace'], self._apagar_tecla)
        m.addSeparator()
        acao(m, 'Buscar', 'Ctrl+F', self.focar_busca)
        m = b.addMenu('Visualizar')
        g = QActionGroup(self)
        self.a_vistas = {}
        for k, n, at in VISTAS:
            a = acao(m, 'Por ' + n if k != 'mes' else 'Por Mês', at, lambda k=k: self.definir_vista(k), True)
            g.addAction(a)
            self.a_vistas[k] = a
        m.addSeparator()
        acao(m, 'Ir para Hoje', 'Ctrl+T', self.ir_hoje)
        acao(m, 'Ir para Data…', 'Ctrl+Shift+T', self.pedir_data)
        acao(m, 'Anterior', ['Ctrl+Left', 'Home'], lambda: self.passo(-1))
        acao(m, 'Próximo', ['Ctrl+Right', 'End'], lambda: self.passo(1))
        m.addSeparator()
        acao(m, 'Mostrar/Ocultar Lista de Calendários', None, self.alternar_lateral)
        acao(m, 'Atualizar Calendários', 'Ctrl+R', lambda: (self.loja.carregar(), self.atualizar()))
        m = b.addMenu('Janela')
        acao(m, 'Minimizar', 'Ctrl+M', self.showMinimized)

    def _menu_exportar(self, menu):
        menu.clear()
        for c in self.loja.calendarios:
            menu.addAction(bolinha(c['cor']), c['nome'] + '…', lambda cid=c['id']: self.exportar(cid))

    def _apagar_tecla(self):
        if self.busca.hasFocus():
            self.busca.backspace()
            return
        self.apagar()

    def pedir_data(self):
        d = QDialog(self)
        d.setWindowTitle('Ir para Data')
        v = QVBoxLayout(d)
        e = QDateEdit(QDate(self.data))
        e.setCalendarPopup(True)
        e.setDisplayFormat('dd/MM/yyyy')
        v.addWidget(e)
        b = QPushButton('Mostrar')
        b.setDefault(True)
        b.clicked.connect(d.accept)
        v.addWidget(b)
        if d.exec_() == QDialog.Accepted:
            self.ir(e.date().toPyDate())

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape and self.busca.text():
            self.busca.clear()
            return
        super().keyPressEvent(e)

    def closeEvent(self, e):
        self.salvar_cfg()
        super().closeEvent(e)


def main():
    if '--version' in sys.argv:
        print(f'macbook-calendario {__version__}')
        return
    for k, v in (('XDG_CURRENT_DESKTOP', 'KDE'), ('KDE_FULL_SESSION', 'true'), ('KDE_SESSION_VERSION', '5')):
        os.environ.setdefault(k, v)
    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
    app = QApplication(sys.argv)
    if macmenu:
        macmenu.instalar(app)
    app.setApplicationName(NOME)
    app.setDesktopFileName('macbook-calendario')
    app.setWindowIcon(QIcon.fromTheme('macbook-calendario', QIcon.fromTheme('view-calendar')))
    j = Calendario()
    args = sys.argv[1:]
    for i, a in enumerate(args):
        if a.lstrip('-') in ('dia', 'semana', 'mes', 'ano'):
            j.definir_vista(a.lstrip('-'))
        elif a == '--data' and i + 1 < len(args):
            try:
                j.ir(date.fromisoformat(args[i + 1]))
            except ValueError:
                pass
        elif a == '--novo':
            QTimer.singleShot(400, j.novo_evento)
        elif a.endswith(('.ics', '.ical')) and os.path.isfile(a):
            QTimer.singleShot(300, lambda a=a: j.importar(a))
    j.show()
    j.vistas[j.vista].setFocus()
    if shutil.which('wmctrl'):
        QTimer.singleShot(250, lambda: subprocess.call(['wmctrl', '-ia', hex(int(j.winId()))],
                                                       stderr=subprocess.DEVNULL))
    sys.exit(app.exec_())


if __name__ == '__main__':
    main()
