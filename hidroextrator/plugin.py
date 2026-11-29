from pathlib import Path
import tempfile

from qgis.PyQt.QtCore import pyqtSignal
from qgis.PyQt.QtGui import QIcon
from qgis.PyQt.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QFileDialog, QFormLayout, QHBoxLayout, QLabel,
    QLineEdit, QProgressBar, QPushButton, QSpinBox, QVBoxLayout,
)
try:
    from qgis.PyQt.QtGui import QAction
except ImportError:
    from qgis.PyQt.QtWidgets import QAction
from qgis.core import (
    QgsApplication, QgsFillSymbol, QgsLineSymbol, QgsMarkerSymbol, QgsProject,
    QgsRasterLayer, QgsTask, QgsVectorLayer,
)


class Extraction(QgsTask):
    done = pyqtSignal(bool)

    def __init__(self, src, folder, limit, smooth=True, preview=False):
        super().__init__("Extrair drenagem e bacias")
        self.src, self.folder, self.limit = src, folder, limit
        self.preview = preview
        self.bounds = None
        self.smooth = smooth
        self.path = None
        self.error = ""
        self.counts = ()

    def set_range(self, automatic, upper, resolution, reason):
        self.bounds = automatic, upper, resolution, reason

    def update_progress(self, value):
        if self.isCanceled():
            raise InterruptedError("Processamento cancelado.")
        self.setProgress(float(value))

    def run(self):
        import shutil
        directory = None
        try:
            from .engine import extract, inspect_thresholds
            if self.preview:
                self.bounds = inspect_thresholds(self.src, self.update_progress)
                self.update_progress(100)
                return True
            directory = Path(tempfile.mkdtemp(prefix="hidroextrator_", dir=self.folder or None))
            self.path = directory / "hidrografia.gpkg"
            self.counts = extract(self.src, str(self.path), self.limit, self.update_progress, self.smooth, self.set_range)
            self.update_progress(100)
            return True
        except Exception as exc:
            self.error = "Processamento cancelado." if self.isCanceled() else str(exc) or type(exc).__name__
            if directory:
                shutil.rmtree(directory, ignore_errors=True)
            return False

    def finished(self, result):
        self.done.emit(result)


class Window(QDialog):
    def __init__(self, iface):
        super().__init__(iface.mainWindow())
        self.setWindowTitle("HidroExtrator")
        self.setWindowIcon(QIcon(str(Path(__file__).with_name("icon.png"))))
        self.resize(560, 300)
        self.task = None
        outer = QVBoxLayout(self)
        form = QFormLayout()
        outer.addLayout(form)
        self.src = QComboBox()
        self.src.setEditable(True)
        self.src.setToolTip("Selecione uma camada ou informe o caminho de um raster. A primeira banda contém a elevação.")
        active = iface.activeLayer()
        for layer in QgsProject.instance().mapLayers().values():
            if isinstance(layer, QgsRasterLayer) and layer.providerType() == "gdal":
                self.src.addItem(layer.name(), layer.source())
                if active and active.id() == layer.id():
                    self.src.setCurrentIndex(self.src.count()-1)
        self.folder = QLineEdit()
        self.folder.setPlaceholderText("Pasta temporária do sistema")
        self.row(form, "Modelo de elevação", self.src, self.browse)
        self.row(form, "Pasta dos resultados", self.folder, self.destination)
        self.limit = QSpinBox()
        self.limit.setRange(0, 2147483647)
        self.limit.setSpecialValueText("Automático")
        self.limit.setSuffix(" células")
        form.addRow("Acumulação mínima", self.limit)
        self.smooth = QCheckBox("Suavizar divisas e canais preservando a topologia")
        self.smooth.setChecked(True)
        form.addRow(self.smooth)
        self.note = QLabel()
        self.note.setWordWrap(True)
        outer.addWidget(self.note)
        self.inspect = QPushButton("Calcular limiares deste MDE")
        outer.addWidget(self.inspect)
        self.inspect.clicked.connect(lambda: self.start(preview=True))
        self.src.currentTextChanged.connect(self.reset_range)
        self.src.currentIndexChanged.connect(self.reset_range)
        self.reset_range()
        self.bar = QProgressBar()
        outer.addWidget(self.bar)
        self.status = QLabel()
        self.status.setWordWrap(True)
        outer.addWidget(self.status)
        buttons = QHBoxLayout()
        outer.addLayout(buttons)
        self.go = QPushButton("Extrair rede, bacias e nascentes")
        self.stop = QPushButton("Cancelar")
        self.close_btn = QPushButton("Fechar")
        for button in (self.go, self.stop, self.close_btn):
            buttons.addWidget(button)
        self.stop.setEnabled(False)
        self.go.clicked.connect(self.start)
        self.stop.clicked.connect(self.cancel)
        self.close_btn.clicked.connect(self.close)

    def row(self, form, name, widget, callback):
        layout = QHBoxLayout()
        layout.addWidget(widget)
        btn = QPushButton("Procurar…")
        btn.clicked.connect(callback)
        layout.addWidget(btn)
        form.addRow(name, layout)

    def browse(self):
        path, _ = QFileDialog.getOpenFileName(self, "Selecionar MDE", "", "Rasters (*.tif *.tiff *.vrt *.img *.asc *.srtm *.hgt);;Todos (*)")
        if path:
            self.src.addItem(path, path)
            self.src.setCurrentIndex(self.src.count()-1)

    def destination(self):
        folder = QFileDialog.getExistingDirectory(self, "Pasta dos resultados")
        if folder:
            self.folder.setText(folder)

    def cancel(self):
        if self.task:
            self.task.cancel()
            self.status.setText("Cancelando…")

    def reset_range(self, *_):
        self.limit.setMaximum(2147483647)
        self.note.setText("Mínimo: 1 célula (rede mais detalhada). "
                          "Clique em “Calcular limiares deste MDE” para ver o automático "
                          "e o máximo que ainda gera um trecho.")

    def source(self):
        idx = self.src.currentIndex()
        src = self.src.currentText().strip()
        if idx >= 0 and self.src.itemText(idx) == src:
            src = self.src.itemData(idx)
        return src

    def start(self, checked=False, preview=False):
        src = self.source()
        if not src:
            self.status.setText("Selecione o modelo digital de elevação.")
            return
        self.task = Extraction(src, self.folder.text().strip(), self.limit.value(), self.smooth.isChecked(), preview)
        self.inspect.setEnabled(False)
        self.go.setEnabled(False)
        self.stop.setEnabled(True)
        self.bar.setValue(0)
        self.status.setText("Processando o MDE…")
        self.task.progressChanged.connect(self.progress)
        self.task.done.connect(self.completed)
        QgsApplication.taskManager().addTask(self.task)

    def progress(self, value):
        self.bar.setValue(int(value))

    def completed(self, result):
        task, self.task = self.task, None
        self.inspect.setEnabled(True)
        self.go.setEnabled(True)
        if task.bounds and self.source() == task.src:
            automatic, upper, (width, height, unit), reason = task.bounds
            self.limit.setMaximum(min(upper, 2147483647))
            def cells(value):
                number = f"{value:,}".replace(",", ".")
                return number + (" célula" if value == 1 else " células")
            x = f"{width:.9g}".replace(".", ",")
            y = f"{height:.9g}".replace(".", ",")
            self.note.setText(
                f"Resolução do MDE: {x} × {y} {unit}\n"
                "Limiar mínimo: 1 célula — rede mais detalhada.\n"
                f"Limiar automático: {cells(automatic)} — {reason}.\n"
                f"Limiar máximo: {cells(upper)} — maior valor que ainda gera um trecho."
            )
        self.stop.setEnabled(False)
        if not result:
            self.status.setText(task.error or "Processamento interrompido.")
            return
        if task.preview:
            self.status.setText("")
            return
        basins = QgsVectorLayer(f"{task.path}|layername=bacias", "Bacias hidrográficas", "ogr")
        lines = QgsVectorLayer(f"{task.path}|layername=rede_drenagem", "Rede de drenagem", "ogr")
        heads = QgsVectorLayer(f"{task.path}|layername=nascentes", "Nascentes", "ogr")
        if not all(layer.isValid() for layer in (lines, basins, heads)):
            self.status.setText(f"Arquivo gerado, mas houve falha ao abrir as camadas: {task.path}")
            return
        basins.renderer().setSymbol(QgsFillSymbol.createSimple({
            "color":"196,224,204,90", "outline_color":"76,112,87,255", "outline_width":"0.25"}))
        lines.renderer().setSymbol(QgsLineSymbol.createSimple({"line_color":"36,103,171,255", "line_width":"0.35"}))
        heads.renderer().setSymbol(QgsMarkerSymbol.createSimple({
            "name":"circle", "color":"28,148,133,255", "outline_color":"255,255,255,255",
            "outline_width":"0.2", "size":"2.0"}))
        project = QgsProject.instance()
        project.addMapLayer(basins)
        project.addMapLayer(lines)
        project.addMapLayer(heads)
        mode = "automático" if task.limit == 0 else "manual"
        reaches, count, limit = task.counts
        self.status.setText(f"{reaches} trechos, {count} bacias e {heads.featureCount()} nascentes. Limiar {mode}: {limit} células.\n{task.path}")


class HidroExtrator:
    def __init__(self, iface):
        self.iface = iface
        self.dialog = None

    def initGui(self):
        icon = QIcon(str(Path(__file__).with_name("icon.png")))
        self.action = QAction(icon, "HidroExtrator", self.iface.mainWindow())
        self.action.triggered.connect(self.show)
        self.iface.addPluginToMenu("HidroExtrator", self.action)
        self.iface.addToolBarIcon(self.action)

    def show(self):
        if not self.dialog or not (self.dialog.isVisible() or self.dialog.task):
            if self.dialog:
                self.dialog.deleteLater()
            self.dialog = Window(self.iface)
        self.dialog.show()
        self.dialog.raise_()

    def unload(self):
        if self.dialog:
            if self.dialog.task:
                self.dialog.task.done.disconnect(self.dialog.completed)
                self.dialog.cancel()
            self.dialog.close()
            self.dialog.deleteLater()
        self.iface.removePluginMenu("HidroExtrator", self.action)
        self.iface.removeToolBarIcon(self.action)
        self.action.deleteLater()
