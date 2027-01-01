from qgis.PyQt.QtCore import pyqtSignal
from qgis.gui import QgsMapToolEmitPoint
from qgis.core import QgsCoordinateReferenceSystem, QgsCoordinateTransform, QgsProject


class OutilCorrectionPoint(QgsMapToolEmitPoint):
    point_choisi = pyqtSignal(float, float)

    def __init__(self, canvas):
        super().__init__(canvas)
        self.canvas = canvas

    def canvasReleaseEvent(self, event):
        point = self.toMapCoordinates(event.pos())
        source = self.canvas.mapSettings().destinationCrs()
        cible = QgsCoordinateReferenceSystem("EPSG:4326")
        if source != cible:
            transform = QgsCoordinateTransform(source, cible, QgsProject.instance())
            point = transform.transform(point)
        self.point_choisi.emit(point.x(), point.y())
