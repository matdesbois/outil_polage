from qgis.PyQt.QtWidgets import QAction
from qgis.PyQt.QtGui import QIcon


class OutilPolagePlugin:
    def __init__(self, iface):
        self.iface = iface
        self.action = None
        self.dialog = None

    def initGui(self):
        self.action = QAction(QIcon(), "Outil de pôlage", self.iface.mainWindow())
        self.action.triggered.connect(self.ouvrir)
        self.iface.addToolBarIcon(self.action)
        self.iface.addPluginToMenu("&Outil de pôlage", self.action)

    def unload(self):
        if self.action:
            self.iface.removeToolBarIcon(self.action)
            self.iface.removePluginMenu("&Outil de pôlage", self.action)
        if self.dialog:
            self.dialog.close()
            self.dialog = None

    def ouvrir(self):
        from .dialog import DialoguePolage

        if self.dialog is None:
            self.dialog = DialoguePolage(self.iface, self.iface.mainWindow())
        self.dialog.show()
        self.dialog.raise_()
        self.dialog.activateWindow()
