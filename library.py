# SPDX-License-Identifier: GPL-2.0-only
"""Editor for GT7's offline music build. No audio playback here."""

import sys
from pathlib import Path

from PyQt6.QtCore import QLockFile, QProcess, Qt
from PyQt6.QtGui import QColor
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from multi import catalog as lib

STYLE = """
QWidget { background: #101721; color: #edf2fa; font: 14px 'Noto Sans'; }
QLabel#heading { font: bold 27px 'Noto Sans'; }
QLabel#eyebrow { font: bold 12px 'Noto Sans'; color:#78d7e8; letter-spacing:2px; }
QLabel#muted {color:#aebfd2;}
QFrame#policy {border:1px solid #324458;background:#182535;border-radius:7px;}
QFrame#policy QLabel {background:transparent;font-weight:600;}
QComboBox {background:#25364a;border:1px solid #40516a;padding:6px 10px;border-radius:4px;}
QComboBox QAbstractItemView {background:#1a2534;selection-background-color:#284565;}
QPushButton {background:#243246;border:1px solid #384962;border-radius:6px;padding:8px 14px;font-weight:600;}
QPushButton:hover {background:#344963;}
QPushButton:disabled {background:#1a2431;color:#697b90;border-color:#202e40;}
QPushButton#primary {background:#9ae7ee;color:#0a2333;border-color:#9ae7ee;}
QPushButton#primary:hover {background:#bff5ff;}
QPushButton#primary:disabled {background:#435f71;color:#c5ccda;border-color:#435f71;}
QTableWidget {background:#151e2b;alternate-background-color:#192433;border:1px solid #29394e;
    border-radius:6px;selection-background-color:#284565;selection-color:white;outline:0;}
QHeaderView::section {color:#bcd0e7;background:#202e40;border:0;padding:10px;font-weight:600;}
QTableWidget::item {padding:6px;}
QCheckBox {background:transparent;}
QCheckBox::indicator {width:19px;height:19px;border:1px solid #63839f;border-radius:4px;background:#101721;}
QCheckBox::indicator:checked {background:#90e0eb;border-color:#90e0eb;image:url(CHECKMARK);}
QLineEdit {background:#0d1724;border:1px solid #90e0eb;color:#eef7ff;}
QProgressBar {background:#29394e;border:0;} QProgressBar::chunk {background:#90e0eb;}
"""


class Library(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("GT7 Music Library")
        self.resize(1170, 800)
        self.setMinimumSize(930, 675)
        self.setStyleSheet(
            STYLE.replace("CHECKMARK", (lib.BASE / "multi/check.svg").as_posix())
        )
        lib.load_locations()
        self.rows = lib.load()
        self.process = None
        self.buttons = []
        box = QVBoxLayout(self)
        box.setContentsMargins(28, 24, 28, 24)
        box.setSpacing(12)

        def label(text, name):
            w = QLabel(text)
            w.setObjectName(name)
            box.addWidget(w)
            return w

        label("GT7    /    OFFLINE    1.73", "eyebrow")
        label("Music library", "heading")
        label(
            "Choose where each track can play. Double-click a title or artist to edit the in-game notification.",
            "muted",
        )
        bar = QHBoxLayout()
        box.addLayout(bar)

        def button(text, fn):
            b = QPushButton(text)
            b.clicked.connect(fn)
            self.buttons.append(b)
            bar.addWidget(b)
            return b

        button("+  Add songs", self.add)
        self.remove_btn = button("Remove", self.remove)
        self.up = button("Move up", lambda: self.move(-1))
        self.down = button("Move down", lambda: self.move(1))
        bar.addStretch()
        self.pages = QComboBox()
        self.pages.setAccessibleName("Music locations")
        self.pages.addItems(
            [
                "Main & racing",
                "Dealerships & venues",
                "Driving events",
                "More locations",
            ]
        )
        self.groups = [
            lib.SCENES[:7],
            lib.SCENES[7:13],
            lib.SCENES[13:19],
            lib.SCENES[19:24],
        ]
        for i in range(24, len(lib.SCENES), 6):
            self.groups.append(lib.SCENES[i : i + 6])
            self.pages.addItem(f"Custom locations {len(self.groups) - 4}")
        bar.addWidget(self.pages)
        self.buttons.append(self.pages)
        self.all_btn = button("All scenes", lambda: self.mark(True))
        self.off_btn = button("Disable", lambda: self.mark(False))
        t = self.table = QTableWidget(0, 2 + len(lib.SCENES))
        t.setHorizontalHeaderLabels(["Title", "Artist", *lib.LABELS.values()])
        t.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        t.setAlternatingRowColors(True)
        t.setShowGrid(False)
        t.verticalHeader().hide()
        t.verticalHeader().setDefaultSectionSize(44)
        for i in (0, 1):
            t.horizontalHeader().setSectionResizeMode(i, QHeaderView.ResizeMode.Stretch)
        for i in range(2, t.columnCount()):
            t.setColumnWidth(i, 94)
        t.setEditTriggers(
            QAbstractItemView.EditTrigger.DoubleClicked
            | QAbstractItemView.EditTrigger.EditKeyPressed
        )
        t.itemChanged.connect(self.edit)
        t.itemSelectionChanged.connect(self.selection)
        box.addWidget(t)
        self.policies = {}
        prefs = lib.options()
        self.stack = QStackedWidget()
        box.addWidget(self.stack)
        for group in self.groups:
            holder = QWidget()
            scenes = QGridLayout(holder)
            scenes.setContentsMargins(0, 0, 0, 0)
            self.stack.addWidget(holder)
        for index, scene in enumerate(lib.SCENES):
            t.setColumnWidth(
                index + 2,
                max(94, t.fontMetrics().horizontalAdvance(lib.LABELS[scene]) + 32),
            )
            page = next(i for i, group in enumerate(self.groups) if scene in group)
            pos = self.groups[page].index(scene)
            cols = 4 if page == 0 else 3
            scenes = self.stack.widget(page).layout()
            frame = QFrame()
            frame.setObjectName("policy")
            column = QVBoxLayout(frame)
            column.setContentsMargins(13, 12, 13, 12)
            header = QHBoxLayout()
            header.addWidget(QLabel(lib.LABELS[scene]))
            header.addStretch()
            shuffle = QCheckBox("Shuffle")
            shuffle.setToolTip(
                "Reshuffle custom songs on each Apply. Back follows the same order."
            )
            shuffle.setChecked(prefs[scene]["shuffle"])
            header.addWidget(shuffle)
            column.addLayout(header)
            mode = QComboBox()
            mode.addItems(
                [
                    "Mix with GT7 soundtrack",
                    "Custom songs only",
                    "GT7 only",
                ]
            )
            mode.setCurrentIndex(
                2 if prefs[scene]["disabled"] else int(prefs[scene]["only"])
            )
            column.addWidget(mode)
            scenes.addWidget(frame, pos // cols, pos % cols)
            self.policies[scene] = (mode, shuffle)
            shuffle.toggled.connect(self.save_policy)
            mode.currentIndexChanged.connect(self.save_policy)
            self.buttons.extend([mode, shuffle])
        self.totals = label("", "muted")
        self.totals.setWordWrap(True)
        label(
            "Skip with L3 + D-pad ← / →  or  X + ← / →.  Choose GT7 only to disable custom songs without clearing your selections.",
            "muted",
        )
        self.progress = QProgressBar()
        self.progress.setRange(0, 0)
        self.progress.setFixedHeight(3)
        self.progress.hide()
        box.addWidget(self.progress)
        bar = QHBoxLayout()
        box.addLayout(bar)
        self.status = QLabel("Changes save automatically.")
        self.status.setTextFormat(Qt.TextFormat.PlainText)
        self.status.setWordWrap(True)
        bar.addWidget(self.status, 1)
        button("Apply to RyGT", self.build).setObjectName("primary")
        self.pages.currentIndexChanged.connect(self.show_page)
        self.show_page(0)
        self.populate()

    def show_page(self, index):
        self.stack.setCurrentIndex(index)
        for j, scene in enumerate(lib.SCENES, 2):
            self.table.setColumnHidden(j, scene not in self.groups[index])
        self.counts()

    def save_policy(self, *args):
        prefs = {
            s: {
                "only": box.currentIndex() == 1,
                "shuffle": shuffle.isChecked(),
                "disabled": box.currentIndex() == 2,
            }
            for s, (box, shuffle) in self.policies.items()
        }
        try:
            lib.save_options(prefs)
        except OSError as e:
            QMessageBox.warning(self, "Cannot save playback settings", str(e))
            return False
        self.status.setText("Saved. Apply to update playback and reshuffle.")
        self.counts()
        return True

    def selected(self):
        return sorted(i.row() for i in self.table.selectionModel().selectedRows())

    def selection(self):
        rows = self.selected()
        for b in (self.remove_btn, self.all_btn, self.off_btn):
            b.setEnabled(bool(rows))
        self.up.setEnabled(len(rows) == 1 and rows[0] > 0)
        self.down.setEnabled(len(rows) == 1 and rows[0] + 1 < len(self.rows))

    def populate(self):
        t = self.table
        t.blockSignals(True)
        t.clearSelection()
        t.setRowCount(0)
        t.setRowCount(len(self.rows))
        for i, row in enumerate(self.rows):
            for j, key in enumerate(("title", "artist")):
                item = QTableWidgetItem(row[key])
                item.setToolTip(row["path"])
                if not Path(row["path"]).is_file():
                    item.setForeground(QColor("#ff9f88"))
                    item.setToolTip("Missing file • " + row["path"])
                t.setItem(i, j, item)
            for j, scene in enumerate(lib.SCENES, 2):
                c = QCheckBox()
                c.setChecked(scene in row["scenes"])
                c.setAccessibleName(row["title"] + " " + scene)
                c.toggled.connect(
                    lambda checked, r=row, s=scene: self.toggle(r, s, checked)
                )
                w = QWidget()
                w.setStyleSheet("background:transparent")
                layout = QHBoxLayout(w)
                layout.setContentsMargins(0, 0, 0, 0)
                layout.addWidget(c, 0, Qt.AlignmentFlag.AlignCenter)
                t.setCellWidget(i, j, w)
        t.blockSignals(False)
        self.selection()
        self.counts()

    def counts(self):
        self.totals.setText(
            f"{len(self.rows)} track"
            + ("" if len(self.rows) == 1 else "s")
            + "     •     "
            + "     /     ".join(
                f"{lib.LABELS[s]}  {sum(s in r['scenes'] for r in self.rows) if self.policies[s][0].currentIndex() != 2 else 'Off'}"
                for s in self.groups[self.pages.currentIndex()]
            )
        )

    def save(self):
        self.counts()
        try:
            lib.save(self.rows)
        except OSError as e:
            QMessageBox.warning(self, "Cannot save library", str(e))
            return False
        self.status.setText("Saved. Apply to use changes next time GT7 starts.")
        return True

    def toggle(self, row, scene, enabled):
        row["scenes"] = [
            s
            for s in lib.SCENES
            if enabled and s == scene or s != scene and s in row["scenes"]
        ]
        self.save()

    def edit(self, item):
        row = self.rows[item.row()]
        value = item.text().strip()
        if item.column() == 0 and not value:
            value = Path(row["path"]).stem
        row[("title", "artist")[item.column()]] = value
        if item.text() != value:
            item.setText(value)
        self.save()

    def add(self):
        paths, _ = QFileDialog.getOpenFileNames(
            self,
            "Import music",
            str(Path.home() / "Music"),
            "Audio (*.mp3 *.flac *.wav *.ogg *.opus *.m4a *.aac *.aiff);;All files (*)",
        )
        if paths:
            self.import_files(paths)

    def import_files(self, paths):
        known = {row["path"] for row in self.rows}
        errors = []
        n = len(self.rows)
        for path in paths:
            if str(Path(path).resolve()) in known:
                continue
            try:
                row = lib.inspect_song(path)
                self.rows.append(row)
                known.add(row["path"])
            except (OSError, ValueError, TypeError) as e:
                errors.append(str(e))
        if len(self.rows) > n:
            self.populate()
            self.save()
            self.table.selectRow(n)
        else:
            self.status.setText("No new songs added.")
        if errors:
            QMessageBox.warning(self, "Some songs were skipped", "\n".join(errors))

    def mark(self, enabled):
        for i in self.selected():
            self.rows[i]["scenes"] = list(lib.SCENES) if enabled else []
        self.populate()
        self.save()

    def remove(self):
        for i in reversed(self.selected()):
            self.rows.pop(i)
        self.populate()
        self.save()

    def move(self, delta):
        i = self.selected()[0]
        j = i + delta
        self.rows[i], self.rows[j] = self.rows[j], self.rows[i]
        self.populate()
        self.table.selectRow(j)
        self.save()

    def build(self):
        if self.process or not self.save() or not self.save_policy():
            return
        self.log = ""
        self.progress.show()
        self.status.setText("Preparing library…")
        for b in self.buttons + [self.table]:
            b.setEnabled(False)
        p = self.process = QProcess(self)
        p.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        p.readyReadStandardOutput.connect(self.output)
        p.finished.connect(self.finished)
        p.setWorkingDirectory(str(lib.BASE))
        p.start(sys.executable, ["-u", "install.py"])
        if not p.waitForStarted(2000):
            self.log = p.errorString()
            self.finished(1)

    def output(self):
        if not self.process:
            return
        self.log += bytes(self.process.readAllStandardOutput()).decode(errors="replace")
        if self.log.strip():
            self.status.setText(self.log.strip().splitlines()[-1][:65])

    def finished(self, code, *_):
        if not self.process:
            return
        self.output()
        self.process.deleteLater()
        self.process = None
        self.progress.hide()
        for b in self.buttons + [self.table]:
            b.setEnabled(True)
        self.selection()
        if code:
            self.status.setText("Could not apply changes.")
            QMessageBox.warning(self, "GT7 music build failed", self.log[-1500:])
            return
        self.status.setText("Applied. Choose GT7Music on Play in RyGT.")

    def closeEvent(self, event):
        if self.process:
            event.ignore()
        else:
            event.accept()


if __name__ == "__main__":
    app = QApplication(sys.argv)
    lock = QLockFile(str(lib.BASE / ".library.lock"))
    if not lock.tryLock():
        QMessageBox.information(None, "GT7", "Music library is already open.")
        sys.exit(0)
    try:
        window = Library()
    except (OSError, ValueError, TypeError) as e:
        QMessageBox.warning(None, "Cannot read music library", str(e))
        sys.exit(1)
    window.show()
    sys.exit(app.exec())
