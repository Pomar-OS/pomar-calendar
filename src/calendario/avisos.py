#!/usr/bin/env python3
"""Alertas do Calendário: serviço pequeno da sessão (systemd --user, macbook-calendario-avisos.service).

Dorme até o próximo alerta (no máximo 60 s) e acorda também quando os .ics mudam. Na hora, manda uma
notificação pelo org.freedesktop.Notifications (a Central de Notificações a guarda) com "Adiar 5 min" e
"Fechar"; clicar abre o Calendário no dia do evento. Só QtCore e QtDBus: sem janelas, quase nada de CPU.
Uso: macbook-calendario-avisos [--uma-vez]
"""
import os
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
for _p in (AQUI, '/usr/local/share/pomar/calendario'):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import calendario_dados as D          # noqa: E402
try:
    import som                        # comum/som.py: sons do sistema (Ajustes ▸ Som)
except ImportError:
    som = None

from PyQt5.QtCore import QCoreApplication, QFileSystemWatcher, QMetaType, QObject, QProcess, QTimer, pyqtSlot  # noqa
from PyQt5.QtDBus import QDBusArgument, QDBusConnection, QDBusInterface, QDBusMessage  # noqa: E402

__version__ = '1.0.0'


def lista_texto(itens):
    """Lista de textos como 'as' no D-Bus (uma lista Python simples vira 'av' e o Notify recusa)."""
    arg = QDBusArgument()
    arg.add(list(itens), QMetaType.QStringList)
    return arg


SERVICO = 'org.freedesktop.Notifications'
CAMINHO = '/org/freedesktop/Notifications'
ACOES = ['default', 'Abrir', 'adiar', 'Adiar 5 min', 'fechar', 'Fechar']


class Avisos(QObject):
    def __init__(self, loja=None, barramento=None):
        super().__init__()
        self.loja = loja or D.Loja()
        self.bus = barramento or QDBusConnection.sessionBus()
        self.abertas = {}
        self.ag = D.Agendador(self.loja, self.notificar)
        self.timer = QTimer(self, singleShot=True)
        self.timer.timeout.connect(self.verificar)
        self.vigia = QFileSystemWatcher([self.loja.pasta], self)
        self.vigia.directoryChanged.connect(lambda *_: self.timer.start(500))
        self.bus.connect(SERVICO, CAMINHO, SERVICO, 'ActionInvoked', self.acao)
        self.bus.connect(SERVICO, CAMINHO, SERVICO, 'NotificationClosed', self.fechou)

    def verificar(self):
        try:
            seg = self.ag.verificar()
        except Exception as e:
            print('calendario-avisos:', e, file=sys.stderr)
            seg = 30
        self.timer.start(seg * 1000)
        return seg

    def notificar(self, o, quando):
        titulo, corpo = D.texto_alerta(o)
        if som is not None:     # o som do alerta do evento (respeita o Não Perturbe)
            som.tocar('reminder-due', notificacao=True)
        rid = QDBusArgument()
        rid.add(0, QMetaType.UInt)
        dicas = {'desktop-entry': 'macbook-calendario', 'category': 'x-calendar'}
        i = QDBusInterface(SERVICO, CAMINHO, SERVICO, self.bus)
        r = i.call('Notify', 'Calendário', rid, 'view-calendar', titulo, corpo, lista_texto(ACOES), dicas, 0)
        if r.type() == QDBusMessage.ReplyMessage and r.arguments():
            self.abertas[int(r.arguments()[0])] = o
        else:
            print('calendario-avisos: Notify falhou:', r.errorMessage(), file=sys.stderr)

    @pyqtSlot(QDBusMessage)
    def acao(self, msg):
        a = msg.arguments()
        if len(a) < 2:
            return
        nid, acao = int(a[0]), str(a[1])
        o = self.abertas.pop(nid, None)
        if o is None:
            return
        if acao == 'adiar':
            self.ag.adiar(o, 5)
        elif acao == 'default':
            QProcess.startDetached('macbook-calendario', ['--data', D.dia_de(o['inicio']).isoformat()])
        i = QDBusInterface(SERVICO, CAMINHO, SERVICO, self.bus)
        arg = QDBusArgument()
        arg.add(nid, QMetaType.UInt)
        i.call('CloseNotification', arg)
        self.timer.start(300)

    @pyqtSlot(QDBusMessage)
    def fechou(self, msg):
        a = msg.arguments()
        if a:
            self.abertas.pop(int(a[0]), None)


def main():
    if '--version' in sys.argv:
        print(f'macbook-calendario-avisos {__version__}')
        return
    app = QCoreApplication(sys.argv)
    av = Avisos()
    if '--uma-vez' in sys.argv:
        av.ag.verificar()
        return
    QTimer.singleShot(0, av.verificar)
    sys.exit(app.exec_())


if __name__ == '__main__':
    main()
