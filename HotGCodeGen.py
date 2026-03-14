#!/usr/bin/env python3

from PyQt6.QtWidgets import (
    QApplication, QWidget, QLabel, QLineEdit, QDoubleSpinBox, QSpinBox,
    QComboBox, QPushButton, QMessageBox, QTextEdit, QScrollArea,
    QHBoxLayout, QVBoxLayout, QCheckBox, QFileDialog
)
from PyQt6.QtCore import Qt, QSettings
from PyQt6.QtGui import QPixmap
import os
import sys
import shutil
import ast
import Gen_inp


class DXFDropLabel(QLabel):
    def __init__(self, filename, target_folder="./dxfs", parent=None):
        super().__init__(parent)
        self.setText("Drag and drop your DXF file here\nor click to select")
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setStyleSheet("border: 2px dashed gray; padding: 10px;")
        self.setAcceptDrops(True)
        self.filename = filename
        self.target_folder = os.path.abspath(target_folder)
        os.makedirs(self.target_folder, exist_ok=True)
        self.file_path = None

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            urls = event.mimeData().urls()
            if all(url.toLocalFile().lower().endswith(".dxf") for url in urls):
                event.acceptProposedAction()

    def dropEvent(self, event):
        urls = event.mimeData().urls()
        if urls:
            self._copy_file(urls[0].toLocalFile())

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            file_path, _ = QFileDialog.getOpenFileName(
                self,
                "Select DXF file",
                "",
                "DXF files (*.dxf)"
            )
            if file_path:
                self._copy_file(file_path)

    def _copy_file(self, src_path):
        dst_path = os.path.join(self.target_folder, self.filename)
        try:
            shutil.copyfile(src_path, dst_path)
            self.file_path = dst_path
            original_name = os.path.basename(src_path)
            self.setText(f"{original_name} → {self.filename}")
        except Exception as e:
            self.setText(f"Error: {e}")


class HotwireUI(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("4-Axis Hotwire G-code Generator")
        self.image_zoom_factors = [1.0, 1.0, 1.0]
        self.settings = QSettings("Mark", "HotwireGcodeGenerator")
        self.init_ui()
        self.load_settings()

    def init_ui(self):
        main_layout = QHBoxLayout(self)
        left_widget = QWidget()
        left_layout = QVBoxLayout(left_widget)

        def add_row(label_text="", widget=None, Title=False):
            if widget is None:
                widget = QLabel("")
            label = QLabel(label_text)
            if Title:
                font = label.font()
                font.setBold(True)
                font.setPointSize(font.pointSize() + 2)
                label.setFont(font)

            row_layout = QHBoxLayout()
            row_layout.addWidget(label)
            row_layout.addWidget(widget)
            left_layout.addLayout(row_layout)
            return widget, label

        add_row("File settings:", Title=True)
        self.path_edit = os.getcwd()

        dxfs_folder = os.path.abspath(os.path.join(self.path_edit, "dxfs"))
        self.front_drop = DXFDropLabel("Front.dxf", target_folder=dxfs_folder)
        self.back_drop = DXFDropLabel("Back.dxf", target_folder=dxfs_folder)
        add_row("Front DXF:", self.front_drop)
        add_row("Back DXF:", self.back_drop)

        def dbl(minv, maxv, step, val):
            box = QDoubleSpinBox()
            box.setRange(minv, maxv)
            box.setDecimals(2)
            box.setSingleStep(step)
            box.setValue(val)
            return box

        def intb(minv, maxv, step, val):
            box = QSpinBox()
            box.setRange(minv, maxv)
            box.setSingleStep(step)
            box.setValue(val)
            return box

        def chk(checked: bool = False):
            box = QCheckBox()
            box.setChecked(checked)
            return box

        # Parameters
        self.bed_thickness = dbl(0, 5000, 0.1, 586)
        self.bed_width = dbl(0, 5000, 0.1, 300)
        self.bed_height = dbl(0, 5000, 0.1, 185)
        self.thickness = dbl(0, int(self.bed_thickness.value()), 1, 300)

        self.center_f = QComboBox()
        self.center_f.addItems(["center", "left", "right", "top", "bottom", "custom"])
        self.center_customf = QLineEdit("(0,0)")
        self.center_b = QComboBox()
        self.center_b.addItems(["center", "left", "right", "top", "bottom", "custom"])
        self.center_customb = QLineEdit("(0,0)")
        self.transxf = dbl(-1000, 1000, 0.1, 20)
        self.transyf = dbl(-1000, 1000, 0.1, 50)
        self.transxb = dbl(-1000, 1000, 0.1, 20)
        self.transyb = dbl(-1000, 1000, 0.1, 50)

        self.fRot_point = QComboBox()
        self.fRot_point.addItems(["center", "left", "right", "top", "bottom", "custom"])
        self.bRot_point = QComboBox()
        self.bRot_point.addItems(["center", "left", "right", "top", "bottom", "custom"])
        self.fRot_custom = QLineEdit("(0,0)")
        self.bRot_custom = QLineEdit("(0,0)")

        self.front_rot = dbl(-180, 180, 1, 0)
        self.back_rot = dbl(-180, 180, 1, 0)
        self.feed = dbl(0, 200, 1, 50)
        self.num_points = intb(1, 5000, 100, 1000)
        self.power = dbl(0, 100, 1, 50)
        self.wire_thick = dbl(0, 10, 0.01, 0.1)

        self.nosync = chk(False)
        self.autosync = chk(True)
        self.anglethresh = dbl(0, 179, 1, 30)
        self.distthresh = dbl(0, 200, 0.1, 4)
        self.manualsync = QLineEdit("(0,0),(1,1)")

        self.generate_stl = chk(False)
        self.show3d = chk(False)
        self.enter_combo = QComboBox()
        self.enter_combo.addItems(["left", "right", "top"])
        self.pRotF = dbl(-360, 360, 0.1, 0)
        self.pRotB = dbl(-360, 360, 0.1, 0)
        self.invertPF = chk(False)
        self.invertPB = chk(False)
        
        self.grounding = chk(False)
        
        self.check_bounds = chk(True)

        # Layout
        add_row()
        add_row("Material settings:", Title=True)
        add_row("Thickness (mm):", self.thickness)
        add_row()
        add_row("Profile transformations:", Title=True)
        add_row("Front origin point:", self.center_f)
        self.center_customf, self.center_labelf = add_row("Manual Origin Point (x,y):", self.center_customf)
        add_row("Back origin point:", self.center_b)
        self.center_customb, self.center_labelb = add_row("Manual Origin Point (x,y):", self.center_customb)
        add_row("Front X position (mm):", self.transxf)
        add_row("Front Y position (mm):", self.transyf)
        add_row("Back X position (mm):", self.transxb)
        add_row("Back Y position (mm):", self.transyb)
        add_row()
        add_row("Front rotation axis:", self.fRot_point)
        self.fRot_custom, self.fRot_label = add_row("Custom point (x,y):", self.fRot_custom)
        add_row("Front rotation (°):", self.front_rot)
        add_row("Back rotation axis:", self.bRot_point)
        self.bRot_custom, self.bRot_label = add_row("Custom point (x,y):", self.bRot_custom)
        add_row("Back rotation (°):", self.back_rot)
        add_row("ground part to bottom left:", self.grounding)
        add_row()
        add_row("Computation settings:", Title=True)
        add_row("Number of interpolation points:", self.num_points)
        add_row("Identical Sections:", self.nosync)
        add_row("Sync Point detection angle", self.anglethresh)
        add_row("Automatic sync point pairing:", self.autosync)
        add_row("Max feature size (mm):", self.distthresh)
        self.manualsync, self.manualsync_label = add_row("Manual sync point pairs:", self.manualsync)
        add_row("Entering side:", self.enter_combo)
        add_row("Shift front entry point (°):", self.pRotF)
        add_row("Shift back entry point (°):", self.pRotB)
        add_row("Reverse front profile direction:", self.invertPF)
        add_row("Reverse back profile direction:", self.invertPB)
        add_row("Show 3d Plot:", self.show3d)
        add_row("Generate stl of cut:", self.generate_stl)
        add_row()
        add_row("Machine Settings:", Title=True)
        add_row("Bed thickness (mm):", self.bed_thickness)
        add_row("Bed width (mm):", self.bed_width)
        add_row("Bed height (mm):", self.bed_height)
        add_row("Check if cut exeeds machine bounds:", self.check_bounds)
        add_row("Feedrate (mm/s):", self.feed)
        add_row("Power (%):", self.power)
        add_row("Wire thickness (mm):", self.wire_thick)

        self.fRot_custom.setVisible(False)
        self.fRot_label.setVisible(False)
        self.bRot_custom.setVisible(False)
        self.bRot_label.setVisible(False)
        self.center_customf.setVisible(False)
        self.center_labelf.setVisible(False)
        self.center_customb.setVisible(False)
        self.center_labelb.setVisible(False)

        self.fRot_point.currentTextChanged.connect(
            lambda val: [self.fRot_custom.setVisible(val == "custom"),
                        self.fRot_label.setVisible(val == "custom")]
        )
        self.bRot_point.currentTextChanged.connect(
            lambda val: [self.bRot_custom.setVisible(val == "custom"),
                        self.bRot_label.setVisible(val == "custom")]
        )
        self.center_f.currentTextChanged.connect(
            lambda val: [self.center_customf.setVisible(val == "custom"),
                        self.center_labelf.setVisible(val == "custom")]
        )
        self.center_b.currentTextChanged.connect(
            lambda val: [self.center_customb.setVisible(val == "custom"),
                        self.center_labelb.setVisible(val == "custom")]
        )
        
        self.manualsync.setVisible(False)
        self.manualsync_label.setVisible(False)
        
        self.autosync.stateChanged.connect(
            lambda state: [self.manualsync.setVisible(not state),
                       self.manualsync_label.setVisible(not state)]
        )

        # Text + G-code outputs
        self.text_display = QTextEdit()
        self.text_display.setReadOnly(True)
        self.text_display.setPlaceholderText("Job info will appear here...")
        self.text_display.setMinimumHeight(200)
        left_layout.addWidget(self.text_display)

        self.gcode_display = QTextEdit()
        self.gcode_display.setReadOnly(True)
        self.gcode_display.setPlaceholderText("Generated G-code will appear here...")
        self.gcode_display.setMinimumHeight(400)
        left_layout.addWidget(self.gcode_display)

        self.run_btn = QPushButton("Generate G-code")
        self.run_btn.clicked.connect(self.run_generator)
        left_layout.addWidget(self.run_btn)

        scroll_left = QScrollArea()
        scroll_left.setWidgetResizable(True)
        scroll_left.setWidget(left_widget)

        # Right column: image previews
        right_widget = QWidget()
        right_layout = QVBoxLayout(right_widget)
        info_dir = os.path.join(self.path_edit, "info")
        self.image_paths = [
            os.path.join(info_dir, "3D toolpath.png"),
            os.path.join(info_dir, "Front DXF and Toolpath.png"),
            os.path.join(info_dir, "Back DXF and Toolpath.png")
        ]
        
        self.image_labels = []
        self.image_scrolls = []
        
        for i, path in enumerate(self.image_paths):
            lbl = QLabel()
            lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            if os.path.exists(path):
                pixmap = QPixmap(path)
                if not pixmap.isNull():
                    scaled = pixmap.scaledToWidth(600, Qt.TransformationMode.SmoothTransformation)
                    lbl.setPixmap(scaled)
                    self.image_zoom_factors[i] = 600 / pixmap.width()
            scroll = QScrollArea()
            scroll.setWidgetResizable(True)
            scroll.setWidget(lbl)
            scroll.setMinimumHeight(400)
            right_layout.addWidget(scroll)
            self.image_labels.append(lbl)
            self.image_scrolls.append(scroll)

            zoom_layout = QHBoxLayout()
            zin = QPushButton("Zoom In")
            zout = QPushButton("Zoom Out")
            zin.clicked.connect(lambda _, idx=i: self.zoom_image(idx, 1.25))
            zout.clicked.connect(lambda _, idx=i: self.zoom_image(idx, 0.8))
            zoom_layout.addWidget(zin)
            zoom_layout.addWidget(zout)
            right_layout.addLayout(zoom_layout)

        scroll_right = QScrollArea()
        scroll_right.setWidget(right_widget)
        main_layout.addWidget(scroll_left, 2)
        main_layout.addWidget(scroll_right, 3)
        self.setLayout(main_layout)

    def zoom_image(self, index, factor):
        path = self.image_paths[index]
        if not os.path.exists(path):
            return

        scroll = self.image_scrolls[index]
        label = self.image_labels[index]

        # current scroll center in widget coordinates
        hbar = scroll.horizontalScrollBar()
        vbar = scroll.verticalScrollBar()

        cx = hbar.value() + scroll.viewport().width() / 2
        cy = vbar.value() + scroll.viewport().height() / 2

        # load and scale
        self.image_zoom_factors[index] *= factor
        pixmap = QPixmap(path)
        if pixmap.isNull():
            return

        scale = self.image_zoom_factors[index]
        new_width = max(int(pixmap.width() * scale), 50)
        new_height = max(int(pixmap.height() * scale), 50)

        scaled_pix = pixmap.scaled(
            new_width, new_height,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation
        )

        label.setPixmap(scaled_pix)
        label.adjustSize()

        # restore center after zoom
        hbar.setValue(int(cx * factor - scroll.viewport().width() / 2))
        vbar.setValue(int(cy * factor - scroll.viewport().height() / 2))



    def save_settings(self):
        s = self.settings
        for key, widget in {
            "center_customf": self.center_customf,
            "center_customb": self.center_customb,
            "fRot_custom": self.fRot_custom,
            "bRot_custom": self.bRot_custom,
            "manualsync": self.manualsync
        }.items():
            s.setValue(key, widget.text())

        for key, box in {
            "center_f": self.center_f,
            "center_b": self.center_b,
            "fRot_point": self.fRot_point,
            "bRot_point": self.bRot_point,
            "enter_combo": self.enter_combo
        }.items():
            s.setValue(key, box.currentText())

        for key, box in {
            "thickness": self.thickness,
            "bed_thickness": self.bed_thickness,
            "bed_width": self.bed_width,
            "bed_height": self.bed_height,
            "transxf": self.transxf,
            "transyf": self.transyf,
            "transxb": self.transxb,
            "transyb": self.transyb,
            "front_rot": self.front_rot,
            "back_rot": self.back_rot,
            "feed": self.feed,
            "num_points": self.num_points,
            "power": self.power,
            "wire_thick": self.wire_thick,
            "anglethresh": self.anglethresh,
            "pRotF": self.pRotF,
            "pRotB": self.pRotB,
            "distthresh": self.distthresh
        }.items():
            s.setValue(key, box.value())

        for key, box in {
            "autosync": self.autosync,
            "show3d": self.show3d,
            "generate_stl": self.generate_stl,
            "invertPF": self.invertPF,
            "invertPB": self.invertPB,
            "grounding": self.grounding,
            "check_bounds": self.check_bounds,
            "nosync": self.nosync
        }.items():
            s.setValue(key, box.isChecked())

    def load_settings(self):
        s = self.settings
        text_fields = [
            "center_customf", "center_customb",
            "fRot_custom", "bRot_custom", "manualsync"
        ]
        for key in text_fields:
            val = s.value(key)
            if val is not None:
                getattr(self, key).setText(val)

        combo_fields = [
            "center_f", "center_b", "fRot_point", "bRot_point", "enter_combo"
        ]
        for key in combo_fields:
            val = s.value(key)
            if val is not None:
                getattr(self, key).setCurrentText(val)

        dbl_fields = [
            "thickness", "bed_thickness", "transxf", "transyf", "transxb",
            "transyb", "front_rot", "back_rot", "feed", "power", "wire_thick",
            "anglethresh", "pRotF", "pRotB", "distthresh"
        ]
        for key in dbl_fields:
            val = s.value(key)
            if val is not None:
                getattr(self, key).setValue(float(val))

        int_fields = ["num_points"]
        for key in int_fields:
            val = s.value(key)
            if val is not None:
                getattr(self, key).setValue(int(val))

        check_fields = ["autosync", "show3d", "generate_stl", "invertPF", "invertPB", "grounding", "check_bounds", "nosync"]
        for key in check_fields:
            val = s.value(key, getattr(self, key).isChecked())
            getattr(self, key).setChecked(bool(val))

    def closeEvent(self, event):
        self.save_settings()
        event.accept()

    def run_generator(self):
        def parse_tuple_list(text):
            if text is None or text == "":
                return None
            text = text.replace(" ", "")
            items = text.split("),(")
            result = []
            for i, item in enumerate(items):
                if i == 0:
                    item = item.lstrip("(")
                if i == len(items) - 1:
                    item = item.rstrip(")")
                nums = item.split(",")
                if len(nums) != 2:
                    raise ValueError(f"Invalid tuple: {item}")
                result.append((int(nums[0]), int(nums[1])))
            return result

        try:
            dxfs_folder = os.path.join(self.path_edit, "dxfs")
            if self.fRot_point.currentText() == "custom":
                self.frontRotPoint = ast.literal_eval(self.fRot_custom.text())
            else:
                self.frontRotPoint = self.fRot_point.currentText()
            if self.bRot_point.currentText() == "custom":
                self.backRotPoint = ast.literal_eval(self.bRot_custom.text())
            else:
                self.backRotPoint = self.bRot_point.currentText()
            
            if self.center_f.currentText() == "custom":
                self.centerf = ast.literal_eval(self.center_customf.text())
            else:
                self.centerf = self.center_f.currentText()
                
            if self.center_b.currentText() == "custom":
                self.centerb = ast.literal_eval(self.center_customb.text())
            else:
                self.centerb = self.center_b.currentText()

            Gen_inp.generate_gcode_3d(
                front_dxf="Front.dxf",
                back_dxf="Back.dxf",
                thickness_mm=self.thickness.value(),
                bed_thickness_mm=self.bed_thickness.value(),
                bed_width_mm=self.bed_width.value(),
                bed_height_mm=self.bed_height.value(),
                centering_type_front=self.centerf,
                centering_type_back = self.centerb,
                front_offset=(self.transxf.value(), self.transyf.value()),
                back_offset=(self.transxb.value(), self.transyb.value()),
                front_rotation=self.front_rot.value(),
                back_rotation=self.back_rot.value(),
                rotation_pointf=self.frontRotPoint,
                rotation_pointb=self.backRotPoint,
                feedrate=self.feed.value(),
                num_points=self.num_points.value(),
                entering_side=self.enter_combo.currentText(),
                power=self.power.value(),
                wire_thickness=self.wire_thick.value(),
                auto_syncing=self.autosync.isChecked(),
                manual_sync_p=parse_tuple_list(self.manualsync.text()),
                show_3d=self.show3d.isChecked(),
                anglef = self.pRotF.value(),
                angleb = self.pRotB.value(),
                invertf = self.invertPF.isChecked(),
                invertb = self.invertPB.isChecked(),
                angle_tol = self.anglethresh.value(),
                generate_stl = self.generate_stl.isChecked(),
                dist_thresh = self.distthresh.value(),
                grounding = self.grounding.isChecked(),
                check_bounds = self.check_bounds.isChecked(),
                identical_sections = self.nosync.isChecked()
            )

            # Refresh images
            for i, path in enumerate(self.image_paths):
                if os.path.exists(path):
                    pixmap = QPixmap(path)
                    if not pixmap.isNull():
                        scaled_pix = pixmap.scaledToWidth(600, Qt.TransformationMode.SmoothTransformation)
                        self.image_labels[i].setPixmap(scaled_pix)
                        self.image_labels[i].adjustSize()
                        self.image_zoom_factors[i] = 600 / pixmap.width()
                    else:
                        self.image_labels[i].clear()
                else:
                    self.image_labels[i].clear()

            # Load job info
            txt_path = os.path.join(self.path_edit, "info", "job info.txt")
            if os.path.exists(txt_path):
                with open(txt_path, "r") as f:
                    self.text_display.setText(f.read())
            else:
                self.text_display.clear()

            # Load generated G-code
            gcode_path = os.path.join(self.path_edit, "gcode", "foamcut.gcode")
            if os.path.exists(gcode_path):
                with open(gcode_path, "r") as f:
                    self.gcode_display.setText(f.read())
            else:
                self.gcode_display.setText("(No G-code file found)")

        except Exception as e:
            QMessageBox.critical(self, "Error", str(e))


if __name__ == "__main__":
    app = QApplication(sys.argv)
    win = HotwireUI()
    win.resize(1300, 850)
    win.show()
    sys.exit(app.exec())
