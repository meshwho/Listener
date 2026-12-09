
import sys
import json
from math import log10

from datetime import datetime

from PySide6.QtCore import (
    Qt,
    QSettings,
    QTimer,
    QEvent,
    QPropertyAnimation,
    QEasingCurve,
    QAbstractAnimation,
    QRectF
)

from PySide6.QtGui import QColor, QPainter

from PySide6.QtWidgets import (
    QApplication,
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QFrame,
    QDialog,
    QFormLayout,
    QComboBox,
    QSpinBox,
    QProgressBar,
    QDoubleSpinBox,
    QDialogButtonBox,
    QMessageBox,
    QSizePolicy,
    QLayout
)

from transcriber import Transcriber
from chatgpt_worker import ChatGPTWorker
from audio_queue import adaptive_preview_interval


STYLE = """
QWidget {
    background-color: #191919;
    color: #ededed;
    font-family: "Segoe UI";
    font-size: 13px;
}

QLabel {
    background: transparent;
}

QPushButton {
    background-color: #292929;
    border: 1px solid #3a3a3a;
    border-radius: 7px;
    padding: 8px 12px;
    color: #ededed;
}

QPushButton:hover {
    background-color: #343434;
    border-color: #505050;
}

QPushButton:pressed {
    background-color: #242424;
}

QPushButton:focus {
    border-color: #729bc0;
}

QPushButton:disabled {
    background-color: #222222;
    border-color: #2c2c2c;
    color: #777777;
}

QPushButton#start,
QPushButton#sendSelected {
    background-color: #22754e;
    border-color: #368861;
    font-weight: 600;
}

QPushButton#start:hover,
QPushButton#sendSelected:hover {
    background-color: #2a895d;
    border-color: #469c72;
}

QPushButton#stop {
    background-color: #893a40;
    border-color: #a24a50;
}

QPushButton#stop:hover {
    background-color: #a1444b;
}

QPushButton#split {
    background-color: #293f55;
    border-color: #3f5871;
}

QPushButton#split:hover {
    background-color: #354f69;
}

QPushButton#start:disabled,
QPushButton#stop:disabled,
QPushButton#split:disabled,
QPushButton#sendSelected:disabled {
    background-color: #222222;
    border-color: #303030;
    color: #737373;
}

QPushButton#selectionMode {
    min-width: 66px;
}

QPushButton#selectionMode:checked {
    background-color: #294359;
    border-color: #527b9e;
    color: #e5f1ff;
}

QPushButton#selectionMode:checked:hover {
    background-color: #35546e;
}

QPushButton#copyMessage,
QPushButton#chatgptButton {
    font-size: 12px;
    padding: 4px 9px;
    border-radius: 6px;
    background-color: #303030;
    border-color: #404040;
}

QPushButton#copyMessage:hover {
    background-color: #3b3b3b;
}

QPushButton#chatgptButton {
    color: #b6e6c9;
    background-color: #253b31;
    border-color: #355b46;
}

QPushButton#chatgptButton:hover {
    background-color: #30513d;
    border-color: #538766;
}

QPushButton#latest {
    font-size: 12px;
    padding: 5px 9px;
}

QPushButton#autoSendToggle {
    min-width: 68px;
    padding: 6px 10px;
    border-radius: 12px;
}

QPushButton#autoSendToggle:checked {
    background-color: #22754e;
    border-color: #4d9b71;
}

QFrame#headerPanel {
    background-color: #1d1d1d;
    border: 1px solid #303030;
    border-radius: 10px;
}

QFrame#footerPanel,
QFrame#audioLevelPanel,
QFrame#startupPanel,
QFrame#selectionPanel {
    background-color: #202020;
    border: 1px solid #343434;
    border-radius: 10px;
}

QFrame#selectionPanel {
    border-color: #405a70;
    background-color: #222c35;
}

QFrame#message,
QFrame#liveFrame,
QFrame#selectedMessage,
QFrame#selectedLiveFrame {
    border: 1px solid #353535;
    border-radius: 10px;
    background-color: #252525;
}

QFrame#message:hover {
    background-color: #2b2b2b;
    border-color: #494949;
}

QFrame#liveFrame {
    background-color: #202c25;
    border-color: #42684e;
}

QFrame#liveFrame:hover {
    background-color: #26372c;
    border-color: #639372;
}

QFrame#selectedMessage,
QFrame#selectedLiveFrame {
    background-color: #293b4a;
    border-color: #648fb2;
}

QFrame#selectedMessage:hover,
QFrame#selectedLiveFrame:hover {
    background-color: #304657;
    border-color: #88afd1;
}

QFrame#selectedLiveFrame {
    border-color: #78ae8b;
}

QPushButton#selectMessage {
    background-color: #1b1b1b;
    border: 2px solid #9ba4ac;
    border-radius: 12px;
    padding: 0px;
    color: #ffffff;
    font-family: "Segoe UI Symbol";
    font-size: 15px;
    font-weight: 600;
}

QPushButton#selectMessage:hover {
    background-color: #36495a;
    border-color: #b8d1e8;
}

QPushButton#selectMessage:checked {
    background-color: #6ba1cd;
    border-color: #92c1e6;
    color: #101b25;
}

QPushButton#selectMessage:focus {
    border-color: #d1e7fa;
}

QScrollArea {
    border: none;
    background-color: #191919;
}

QScrollBar:vertical {
    background: transparent;
    width: 9px;
    margin: 2px 0px;
}

QScrollBar::handle:vertical {
    background: #515151;
    border-radius: 4px;
    min-height: 28px;
}

QScrollBar::handle:vertical:hover {
    background: #727272;
}

QScrollBar::add-line:vertical,
QScrollBar::sub-line:vertical {
    height: 0px;
}

QScrollBar::add-page:vertical,
QScrollBar::sub-page:vertical {
    background: transparent;
}

QComboBox, QSpinBox, QDoubleSpinBox {
    background-color: #252525;
    border: 1px solid #434343;
    padding: 7px 9px;
    border-radius: 6px;
    color: #ededed;
}

QComboBox:hover, QSpinBox:hover, QDoubleSpinBox:hover {
    border-color: #666666;
}

QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus {
    border-color: #729bc0;
}

QComboBox QAbstractItemView {
    background-color: #282828;
    border: 1px solid #494949;
    selection-background-color: #304657;
    selection-color: #ffffff;
}

QProgressBar#startupProgress {
    background-color: #191919;
    border: 1px solid #3c3c3c;
    border-radius: 5px;
    min-height: 10px;
    max-height: 10px;
}

QProgressBar#startupProgress::chunk {
    background-color: #6ba1cd;
    border-radius: 4px;
}

QDialog {
    background-color: #1d1d1d;
}

QDialogButtonBox QPushButton {
    min-width: 80px;
}
"""


# ==================================================
# НАСТРОЙКИ
# ==================================================

class SettingsDialog(QDialog):

    def __init__(self, settings, parent=None):
        super().__init__(parent)

        self.setWindowTitle("Настройки")
        self.setMinimumWidth(430)

        layout = QFormLayout(self)

        self.source = QComboBox()

        self.source.addItem(
            "Системный звук", "system"
        )

        self.source.addItem(
            "Микрофон", "microphone"
        )

        self.source.setCurrentIndex(
            max(0, self.source.findData(
                settings.value("source", "system")
            ))
        )

        self.language = QComboBox()

        for name, code in [
            ("Українська", "uk"),
            ("Русский", "ru"),
            ("English", "en"),
            ("Автоматически", "auto")
        ]:

            self.language.addItem(name, code)

        self.language.setCurrentIndex(
            max(0, self.language.findData(
                settings.value("language", "uk")
            ))
        )

        self.history = QSpinBox()

        self.history.setRange(1, 1000)

        self.history.setValue(
            int(settings.value("history_limit", 100))
        )

        self.pause = QDoubleSpinBox()

        self.pause.setRange(0.3, 3.0)
        self.pause.setDecimals(1)
        self.pause.setSingleStep(0.1)
        self.pause.setSuffix(" сек.")

        self.pause.setValue(
            float(settings.value("pause", 0.8))
        )

        self.threshold = QDoubleSpinBox()

        self.threshold.setRange(0.001, 0.1)
        self.threshold.setDecimals(3)
        self.threshold.setSingleStep(0.001)

        self.threshold.setValue(
            float(settings.value("threshold", 0.008))
        )

        self.mode = QComboBox()

        self.mode.addItem(
            "В реальном времени",
            "realtime"
        )

        self.mode.addItem(
            "После окончания фразы",
            "phrase"
        )

        self.mode.setCurrentIndex(
            max(0, self.mode.findData(
                settings.value("mode", "realtime")
            ))
        )

        self.interval = QDoubleSpinBox()

        self.interval.setRange(0.5, 3.0)
        self.interval.setDecimals(1)
        self.interval.setSingleStep(0.1)
        self.interval.setSuffix(" сек.")

        self.interval.setValue(
            float(
                settings.value(
                    "preview_interval", 0.8
                )
            )
        )

        self.interval.setEnabled(
            self.mode.currentData() == "realtime"
        )

        self.mode.currentIndexChanged.connect(
            lambda _: self.interval.setEnabled(
                self.mode.currentData() == "realtime"
            )
        )

        layout.addRow(
            "Источник звука", self.source
        )

        layout.addRow(
            "Язык", self.language
        )

        layout.addRow(
            "Размер истории", self.history
        )

        layout.addRow(
            "Пауза между фразами", self.pause
        )

        layout.addRow(
            "Порог громкости", self.threshold
        )

        layout.addRow(
            "Режим распознавания", self.mode
        )

        layout.addRow(
            "Интервал обновления", self.interval
        )

        self.chatgpt_auto_send = QPushButton()
        self.chatgpt_auto_send.setObjectName("autoSendToggle")
        self.chatgpt_auto_send.setCheckable(True)
        self.chatgpt_auto_send.setChecked(
            settings.value("chatgpt_auto_send", False, type=bool)
        )
        self.chatgpt_auto_send.setText(
            "Вкл" if self.chatgpt_auto_send.isChecked() else "Выкл"
        )
        self.chatgpt_auto_send.toggled.connect(
            lambda checked: self.chatgpt_auto_send.setText(
                "Вкл" if checked else "Выкл"
            )
        )
        self.chatgpt_auto_send.setToolTip(
            "При нажатии В ChatGPT сразу отправить выбранный текст. "
            "Если выключено, только вставить текст."
        )
        layout.addRow(
            "ChatGPT: сразу отправлять сообщение",
            self.chatgpt_auto_send
        )

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save |
            QDialogButtonBox.StandardButton.Cancel
        )

        buttons.button(
            QDialogButtonBox.StandardButton.Save
        ).setText("Сохранить")

        buttons.button(
            QDialogButtonBox.StandardButton.Cancel
        ).setText("Отмена")

        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)

        layout.addRow(buttons)

    def save(self, settings):

        settings.setValue(
            "source", self.source.currentData()
        )

        settings.setValue(
            "language", self.language.currentData()
        )

        settings.setValue(
            "history_limit", self.history.value()
        )

        settings.setValue(
            "pause", self.pause.value()
        )

        settings.setValue(
            "threshold", self.threshold.value()
        )

        settings.setValue(
            "mode", self.mode.currentData()
        )

        settings.setValue(
            "preview_interval", self.interval.value()
        )

        settings.setValue(
            "chatgpt_auto_send", self.chatgpt_auto_send.isChecked()
        )

        settings.sync()


# ==================================================
# КАРТОЧКА СООБЩЕНИЯ
# ==================================================

class MessageCard(QFrame):

    def __init__(
        self,
        text="",
        timestamp="",
        live=False
    ):

        super().__init__()

        self.live = live

        self.setObjectName(
            "liveFrame" if live else "message"
        )

        self.setSizePolicy(
            QSizePolicy.Policy.Ignored,
            QSizePolicy.Policy.Fixed
        )

        self.card_layout = QVBoxLayout(self)

        self.card_layout.setContentsMargins(
            14, 12, 14, 13
        )

        self.card_layout.setSpacing(8)

        self.header = QHBoxLayout()

        self.header.setContentsMargins(
            0, 0, 0, 0
        )

        self.title_label = QLabel()
        self.title_label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        # A checkable button draws an explicit checkmark independently of
        # the platform's checkbox indicator theme.
        self.selection_mode = False
        self.selection_box = QPushButton("")
        self.selection_box.setCheckable(True)
        self.selection_box.setFixedSize(24, 24)
        self.selection_box.setCursor(Qt.CursorShape.PointingHandCursor)
        self.selection_box.setObjectName("selectMessage")
        self.selection_box.toggled.connect(self.update_selection_visual)
        self.selection_box.setToolTip("Выбрать сообщение")
        self.selection_box.setAccessibleName("Выбрать сообщение")
        self.selection_box.hide()

        self.copy_button = QPushButton(
            "Копировать"
        )

        self.copy_button.setObjectName(
            "copyMessage"
        )

        self.copy_button.clicked.connect(
            self.copy_text
        )

        self.chatgpt_button = QPushButton("В ChatGPT")
        self.chatgpt_button.setObjectName("chatgptButton")
        self.chatgpt_button.setToolTip(
            "Передать текст в открытую беседу ChatGPT. "
            "Автоотправка зависит от настроек."
        )
        self.chatgpt_button.clicked.connect(self.send_to_chatgpt)

        self.header.setSpacing(8)
        self.header.addWidget(self.selection_box)
        self.header.addWidget(self.title_label)
        self.header.addStretch()
        self.header.addWidget(self.copy_button)
        self.header.addWidget(self.chatgpt_button)

        self.body = QLabel()

        self.body.setWordWrap(True)

        self.body.setTextFormat(
            Qt.TextFormat.PlainText
        )

        self.body.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
        )

        self.body.setSizePolicy(
            QSizePolicy.Policy.Ignored,
            QSizePolicy.Policy.Preferred
        )

        self.body.setStyleSheet(
            "font-size: 14px; color: #eeeeee;"
        )

        self.card_layout.addLayout(self.header)
        self.card_layout.addWidget(self.body)

        self.set_text(text)

        if live:
            self.set_live()
        else:
            self.finalize(text, timestamp)

    def set_text(self, text):

        self.body.setText(text)

        self.body.updateGeometry()

        self.card_layout.invalidate()

    def set_live(self):

        self.live = True

        self.setObjectName("liveFrame")

        self.title_label.setText(
            "● Live transcription"
        )

        self.title_label.setStyleSheet(
            "color: #9bd5af; font-size: 12px; font-weight: 600;"
        )

        self.refresh_style()

    def finalize(self, text, timestamp):

        self.live = False

        self.setObjectName("message")

        self.title_label.setText(timestamp)

        self.title_label.setStyleSheet(
            "color: #aaaaaa; font-size: 12px;"
        )

        self.set_text(text)

        self.refresh_style()

    def refresh_style(self):
        selected = self.selection_mode and self.selection_box.isChecked()
        if selected:
            name = "selectedLiveFrame" if self.live else "selectedMessage"
        else:
            name = "liveFrame" if self.live else "message"
        self.setObjectName(name)
        self.style().unpolish(self)
        self.style().polish(self)
        self.updateGeometry()
        self.update()

    def update_selection_visual(self, *_):
        self.selection_box.setText(
            "✓" if self.selection_box.isChecked() else ""
        )
        self.refresh_style()

    def mousePressEvent(self, event):
        if (self.selection_mode and self.selection_box.isEnabled()
                and event.button() == Qt.MouseButton.LeftButton):
            self.selection_box.toggle()
            event.accept()
            return
        super().mousePressEvent(event)

    def copy_text(self):

        QApplication.clipboard().setText(
            self.body.text()
        )

    def send_to_chatgpt(self):
        self.window().send_text_to_chatgpt(self.body.text())

    def set_selection_mode(self, enabled):
        self.selection_mode = enabled
        self.selection_box.setVisible(enabled)
        self.copy_button.setVisible(not enabled)
        self.chatgpt_button.setVisible(not enabled)
        # Let clicks on the text reach the card in selection mode.
        # Restore ordinary text selection when leaving the mode.
        self.body.setTextInteractionFlags(
            Qt.TextInteractionFlag.NoTextInteraction if enabled
            else Qt.TextInteractionFlag.TextSelectableByMouse
        )
        self.body.setAttribute(
            Qt.WidgetAttribute.WA_TransparentForMouseEvents, enabled
        )
        self.setCursor(
            Qt.CursorShape.PointingHandCursor if enabled
            else Qt.CursorShape.ArrowCursor
        )
        if not enabled:
            self.selection_box.setChecked(False)
        self.update_selection_visual()
        self.card_layout.invalidate()

    def fit_height(self, width):

        margins = self.card_layout.contentsMargins()

        frame_margins = self.contentsMargins()

        text_width = max(

            1,

            width

            - margins.left()

            - margins.right()

            - frame_margins.left()

            - frame_margins.right()
        )

        text_height = max(

            self.body.fontMetrics().height(),

            self.body.heightForWidth(text_width)
        )

        header_height = (
            self.header.sizeHint().height()
        )

        height = (

            margins.top()

            + header_height

            + self.card_layout.spacing()

            + text_height

            + margins.bottom()

            + frame_margins.top()

            + frame_margins.bottom()
        )

        height = max(60, height)

        if (
            self.minimumHeight() != height
            or self.maximumHeight() != height
        ):

            self.setFixedHeight(height)

        return height


# ==================================================
# ГЛАВНОЕ ОКНО
# ==================================================

class AudioLevelMeter(QWidget):
    """Segmented RMS meter on a -80 to 0 dBFS scale."""

    MIN_DB = -80.0
    SEGMENTS = 40

    def __init__(self, parent=None):
        super().__init__(parent)
        self.level = 0.0
        self.threshold = 0.008
        self.setMinimumWidth(100)
        self.setFixedHeight(24)
        self.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed
        )
        self.setAccessibleName("Уровень входного звука")
        self.setToolTip(
            "Уровень RMS в dBFS. Белая метка — порог распознавания. "
            "Зелёный — обычный уровень, жёлтый — высокий, "
            "красный — близкий к полной шкале."
        )

    @classmethod
    def to_db(cls, rms):
        return max(cls.MIN_DB, min(0.0, 20.0 * log10(max(rms, 1e-8))))

    def set_level(self, rms):
        rms = max(0.0, min(1.0, float(rms)))
        if rms != self.level:
            self.level = rms
            self.update()

    def set_threshold(self, threshold):
        self.threshold = max(0.0, min(1.0, float(threshold)))
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)

        left = 1.0
        width = max(1.0, self.width() - 2.0)
        step = width / self.SEGMENTS
        gap = min(2.5, step * 0.32)
        level_db = self.to_db(self.level)
        for i in range(self.SEGMENTS):
            segment_db = self.MIN_DB + (i + 1) * (-self.MIN_DB) / self.SEGMENTS
            if level_db < segment_db:
                color = "#383838"
            elif segment_db > -4.0:
                color = "#d95d63"
            elif segment_db > -14.0:
                color = "#d7a83f"
            else:
                color = "#38a579"
            painter.setBrush(QColor(color))
            painter.drawRoundedRect(
                QRectF(left + i * step, 5.0, max(0.5, step - gap), 14.0),
                1.5, 1.5
            )

        # Draw threshold independently from the active segments.
        fraction = (self.to_db(self.threshold) - self.MIN_DB) / (-self.MIN_DB)
        x = max(left, min(left + width - 1.0, left + fraction * width))
        painter.fillRect(QRectF(x - 0.75, 1.0, 1.5, 22.0), QColor("#f2f2f2"))
        painter.end()


class MainWindow(QWidget):

    def __init__(self):
        super().__init__()

        self.setWindowTitle("Whisper Live")

        self.resize(760, 800)

        self.setMinimumSize(570, 400)

        self.settings = QSettings(
            "WhisperLive",
            "WhisperLive"
        )

        self.history = []

        self.cards = []

        self.live_card = None
        self.selection_mode = False

        self.follow_bottom = True

        self.closing = False
        self.chatgpt_busy = False
        self.chatgpt_job = None

        self.removed_height = 0

        self.anchor_value = None

        self.build_ui()

        self.setup_scrolling()

        self.worker = Transcriber()
        self.worker.startup_progress.connect(self.update_startup_progress)
        self.startup_hide_timer = QTimer(self)
        self.startup_hide_timer.setSingleShot(True)
        self.startup_hide_timer.timeout.connect(self.startup_panel.hide)
        self.chatgpt_worker = ChatGPTWorker(self)
        self.chatgpt_worker.completed.connect(self.on_chatgpt_completed)
        self.chatgpt_worker.finished.connect(self.on_chatgpt_thread_finished)
        self.chatgpt_worker.start()

        # Poll only the latest capture level, without queuing UI events
        # for every audio block while the GUI is busy.
        self.audio_level_timer = QTimer(self)
        self.audio_level_timer.setInterval(80)
        self.audio_level_timer.timeout.connect(self.update_audio_level)
        self.audio_level_timer.start()

        self.worker.message.connect(
            self.add_message
        )

        self.worker.preview.connect(
            self.update_preview
        )

        self.worker.status.connect(
            self.update_status
        )

        self.worker.error.connect(
            self.show_error
        )

        self.worker.finished.connect(
            self.on_finished
        )

        self.load_history()

        self.schedule_layout()

    # ==================================================
    # ИНТЕРФЕЙС
    # ==================================================

    def build_ui(self):

        root = QVBoxLayout(self)

        root.setContentsMargins(
            14, 14, 14, 14
        )

        root.setSpacing(10)

        # Верхняя панель

        header_panel = QFrame()
        header_panel.setObjectName("headerPanel")
        header = QHBoxLayout(header_panel)
        header.setContentsMargins(12, 10, 12, 10)
        header.setSpacing(8)

        title_group = QVBoxLayout()
        title_group.setSpacing(4)
        title = QLabel("Whisper Live")

        title.setStyleSheet(
            "font-size: 23px; font-weight: 600;"
        )

        self.settings_button = QPushButton(
            "Настройки"
        )

        self.settings_button.clicked.connect(
            self.open_settings
        )

        self.selection_button = QPushButton("Выбрать")
        self.selection_button.setObjectName("selectionMode")
        self.selection_button.setCheckable(True)
        self.selection_button.toggled.connect(self.set_selection_mode)

        model_label = QLabel("Large V3 Turbo  ·  CUDA  ·  Local")
        model_label.setStyleSheet("color: #a5a5a5; font-size: 12px;")
        title_group.addWidget(title)
        title_group.addWidget(model_label)
        header.addLayout(title_group)
        header.addStretch()
        header.addWidget(self.selection_button)
        header.addWidget(self.settings_button)
        root.addWidget(header_panel)

        # Область чата

        self.scroll = QScrollArea()

        self.scroll.setWidgetResizable(False)

        self.scroll.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )

        self.scroll.setVerticalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAsNeeded
        )

        self.scroll.setAlignment(
            Qt.AlignmentFlag.AlignLeft |
            Qt.AlignmentFlag.AlignBottom
        )

        self.chat = QWidget()

        self.chat_layout = QVBoxLayout(
            self.chat
        )

        self.chat_layout.setContentsMargins(
            0, 2, 5, 2
        )

        self.chat_layout.setSpacing(8)

        self.chat_layout.setAlignment(
            Qt.AlignmentFlag.AlignTop
        )

        self.chat_layout.setSizeConstraint(
            QLayout.SizeConstraint.SetNoConstraint
        )

        self.chat.setFixedSize(1, 1)

        self.scroll.setWidget(self.chat)

        root.addWidget(self.scroll, 1)

        self.selection_panel = QFrame()
        self.selection_panel.setObjectName("selectionPanel")
        selection_row = QHBoxLayout(self.selection_panel)
        selection_row.setContentsMargins(12, 9, 12, 9)
        selection_row.setSpacing(8)
        self.selection_count = QLabel("Выбрано: 0")
        self.selection_count.setStyleSheet("color: #d7e7f5; font-weight: 600;")
        self.reset_selection_button = QPushButton("Снять выбор")
        self.reset_selection_button.clicked.connect(self.clear_selection)
        self.send_selected_button = QPushButton("В ChatGPT (0)")
        self.send_selected_button.setObjectName("sendSelected")
        self.send_selected_button.setEnabled(False)
        self.send_selected_button.clicked.connect(self.send_selected)
        selection_row.addWidget(self.selection_count)
        selection_row.addStretch()
        selection_row.addWidget(self.reset_selection_button)
        selection_row.addWidget(self.send_selected_button)
        self.reset_selection_button.setEnabled(False)
        root.addWidget(self.selection_panel)
        self.selection_panel.hide()

        self.chatgpt_status_label = QLabel("ChatGPT: передача текста…")
        self.chatgpt_status_label.setStyleSheet(
            "color: #a9cbe5; font-size: 12px; padding: 3px 5px;"
        )
        self.chatgpt_status_label.hide()
        root.addWidget(self.chatgpt_status_label)

        self.startup_panel = QFrame()
        self.startup_panel.setObjectName("startupPanel")
        startup_layout = QVBoxLayout(self.startup_panel)
        startup_layout.setContentsMargins(12, 9, 12, 9)
        startup_layout.setSpacing(5)
        startup_row = QHBoxLayout()
        self.startup_title = QLabel("Подготовка к запуску")
        self.startup_title.setStyleSheet("font-weight: 600; color: #d7e7f5;")
        self.startup_counter = QLabel("Этап 1 / 8")
        self.startup_counter.setStyleSheet("color: #a5a5a5; font-size: 12px;")
        self.startup_percent = QLabel("—")
        self.startup_percent.setFixedWidth(48)
        self.startup_percent.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        startup_row.addWidget(self.startup_title, 1)
        startup_row.addWidget(self.startup_counter)
        startup_row.addWidget(self.startup_percent)
        self.startup_bar = QProgressBar()
        self.startup_bar.setObjectName("startupProgress")
        self.startup_bar.setTextVisible(False)
        self.startup_detail = QLabel("")
        self.startup_detail.setWordWrap(True)
        self.startup_detail.setStyleSheet("color: #aaaaaa; font-size: 12px;")
        startup_layout.addLayout(startup_row)
        startup_layout.addWidget(self.startup_bar)
        startup_layout.addWidget(self.startup_detail)
        root.addWidget(self.startup_panel)
        self.startup_panel.hide()

        # Индикатор входного звука
        audio_panel = QFrame()
        audio_panel.setObjectName("audioLevelPanel")
        audio_layout = QVBoxLayout(audio_panel)
        audio_layout.setContentsMargins(12, 7, 12, 7)
        audio_layout.setSpacing(3)
        audio_row = QHBoxLayout()
        audio_row.setSpacing(10)
        audio_layout.addLayout(audio_row)
        audio_label = QLabel("Уровень звука")
        audio_label.setStyleSheet("color: #c3c3c3; font-size: 12px;")
        self.audio_meter = AudioLevelMeter()
        self.audio_meter.set_threshold(
            float(self.settings.value("threshold", 0.008))
        )
        self.audio_level_label = QLabel("−∞ dBFS")
        self.audio_level_label.setFixedWidth(76)
        self.audio_level_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.audio_level_label.setStyleSheet("color: #a5a5a5; font-size: 12px;")
        self.audio_threshold_label = QLabel()
        self.audio_threshold_label.setStyleSheet("color: #a5a5a5; font-size: 12px;")
        self.audio_threshold_label.setToolTip("Белая отметка на шкале — текущий порог RMS.")
        self.update_audio_threshold()
        audio_row.addWidget(audio_label)
        audio_row.addWidget(self.audio_meter, 1)
        audio_row.addWidget(self.audio_level_label)
        audio_row.addWidget(self.audio_threshold_label)
        queue_row = QHBoxLayout()
        queue_row.setSpacing(8)
        self.audio_lag_label = QLabel("Очередь: 0.0 с")
        self.audio_lag_label.setStyleSheet("color: #a5a5a5; font-size: 12px;")
        self.audio_lag_label.setToolTip(
            "Длительность ожидающего аудио без текущей фразы и распознавания."
        )
        self.audio_preview_label = QLabel("Live: —")
        self.audio_preview_label.setStyleSheet("color: #a5a5a5; font-size: 12px;")
        self.audio_dropped_label = QLabel("")
        self.audio_dropped_label.setStyleSheet("color: #e27676; font-size: 12px;")
        self.audio_dropped_label.setToolTip(
            "Пропуск звука при переполнении. Счётчик сбрасывается при новом запуске."
        )
        queue_row.addWidget(self.audio_lag_label)
        queue_row.addWidget(self.audio_preview_label)
        queue_row.addStretch()
        queue_row.addWidget(self.audio_dropped_label)
        audio_layout.addLayout(queue_row)
        root.addWidget(audio_panel)

        # Строка статуса

        status_row = QHBoxLayout()
        status_row.setContentsMargins(3, 0, 3, 0)
        status_row.setSpacing(8)

        self.status_label = QLabel(
            "Готово к запуску"
        )

        self.status_label.setStyleSheet(
            "color: #aaaaaa;"
        )

        self.count_label = QLabel("")

        self.count_label.setStyleSheet(
            "color: #888888;"
        )

        self.latest_button = QPushButton(
            "↓ К последнему"
        )

        self.latest_button.setObjectName(
            "latest"
        )

        self.latest_button.clicked.connect(
            self.jump_to_latest
        )

        policy = self.latest_button.sizePolicy()

        policy.setRetainSizeWhenHidden(True)

        self.latest_button.setSizePolicy(policy)

        self.latest_button.hide()

        status_row.addWidget(self.status_label)
        status_row.addStretch()
        status_row.addWidget(self.latest_button)
        status_row.addWidget(self.count_label)

        root.addLayout(status_row)

        # Нижняя панель управления

        footer_panel = QFrame()
        footer_panel.setObjectName("footerPanel")
        controls = QHBoxLayout(footer_panel)
        controls.setContentsMargins(9, 8, 9, 8)
        controls.setSpacing(6)

        self.start_button = QPushButton(
            "Начать"
        )

        self.start_button.setObjectName("start")

        self.start_button.clicked.connect(
            self.start_listening
        )

        self.stop_button = QPushButton(
            "Остановить"
        )

        self.stop_button.setObjectName("stop")

        self.stop_button.clicked.connect(
            self.stop_listening
        )

        self.stop_button.setEnabled(False)

        # НОВАЯ КНОПКА

        self.split_button = QPushButton(
            "Новая фраза"
        )

        self.split_button.setObjectName("split")

        self.split_button.setToolTip(
            "Завершить текущую фразу "
            "и продолжить распознавание"
        )

        self.split_button.clicked.connect(
            self.finish_current_phrase
        )

        self.split_button.setEnabled(False)

        self.copy_all_button = QPushButton(
            "Копировать всё"
        )

        self.copy_all_button.clicked.connect(
            self.copy_all
        )

        self.clear_button = QPushButton(
            "Очистить"
        )

        self.clear_button.clicked.connect(
            self.clear_history
        )

        controls.addWidget(self.start_button)

        controls.addWidget(self.stop_button)

        controls.addWidget(self.split_button)

        controls.addStretch()

        controls.addWidget(self.copy_all_button)

        controls.addWidget(self.clear_button)

        root.addWidget(footer_panel)

    # ==================================================
    # ПРОКРУТКА
    # ==================================================

    def all_cards(self):
        cards = list(self.cards)
        if self.live_card is not None:
            cards.append(self.live_card)
        return cards

    def register_selection(self, card):
        card.set_selection_mode(self.selection_mode)
        card.selection_box.toggled.connect(self.update_selection)
        self.update_card_transfer_controls(card)

    def update_card_transfer_controls(self, card):
        enabled = not self.chatgpt_busy and not self.closing
        card.chatgpt_button.setEnabled(enabled)
        card.copy_button.setEnabled(enabled)
        card.selection_box.setEnabled(enabled)

    def selected_cards(self):
        return [
            card for card in self.all_cards()
            if card.selection_box.isChecked() and card.body.text().strip()
        ]

    def update_selection(self, *_):
        count = len(self.selected_cards()) if self.selection_mode else 0
        self.selection_count.setText(f"Выбрано: {count}")
        self.send_selected_button.setText(f"В ChatGPT ({count})")
        enabled = count > 0 and not self.chatgpt_busy and not self.closing
        self.send_selected_button.setEnabled(enabled)
        self.reset_selection_button.setEnabled(enabled)

    def clear_selection(self):
        for card in self.all_cards():
            checkbox = card.selection_box
            previous = checkbox.blockSignals(True)
            checkbox.setChecked(False)
            checkbox.blockSignals(previous)
            card.update_selection_visual()
        self.update_selection()

    def set_selection_mode(self, enabled):
        self.selection_mode = enabled
        self.selection_button.setText("Отмена" if enabled else "Выбрать")
        self.selection_panel.setVisible(enabled)
        if not enabled:
            self.clear_selection()
        for card in self.all_cards():
            card.set_selection_mode(enabled)
        self.update_selection()
        self.schedule_layout()

    def set_chatgpt_busy(self, busy):
        self.chatgpt_busy = busy
        self.chatgpt_status_label.setVisible(busy)
        enabled = not busy and not self.closing
        self.selection_button.setEnabled(enabled)
        self.copy_all_button.setEnabled(enabled)
        self.clear_button.setEnabled(enabled)
        for card in self.all_cards():
            self.update_card_transfer_controls(card)
        self.update_selection()
        self.schedule_layout()

    def send_text_to_chatgpt(self, text, selected=False):
        text = text.strip()
        if not text or self.chatgpt_busy or self.closing:
            return False

        # Read settings and native window handle only in the GUI thread.
        # The background job owns an immutable snapshot of the selected text.
        auto_send = self.settings.value(
            "chatgpt_auto_send", False, type=bool
        )
        owner_hwnd = int(self.winId())
        self.chatgpt_job = (text, selected)
        self.set_chatgpt_busy(True)
        self.chatgpt_worker.submit(text, owner_hwnd, auto_send)
        return True

    def on_chatgpt_completed(self, error):
        # Queued Qt signal: all widgets and Qt clipboard access stay here.
        job = self.chatgpt_job
        self.chatgpt_job = None
        if job is None:
            self.set_chatgpt_busy(False)
            return

        text, selected = job
        if not error and selected:
            self.clear_selection()
        self.set_chatgpt_busy(False)

        if error:
            QApplication.clipboard().setText(text)
            if not self.closing:
                QMessageBox.warning(
                    self,
                    "ChatGPT",
                    f"{error}\n\nТекст сохранён в буфере обмена. "
                    "Его можно вставить вручную."
                )

    def on_chatgpt_thread_finished(self):
        if self.closing:
            QTimer.singleShot(0, self.close)

    def send_selected(self):
        # Keep chronological order, snapshot live text at the click.
        text = "\n\n".join(
            card.body.text().strip()
            for card in self.selected_cards()
        )
        self.send_text_to_chatgpt(text, selected=True)

    def setup_scrolling(self):

        self.bar = self.scroll.verticalScrollBar()

        self.layout_timer = QTimer(self)

        self.layout_timer.setSingleShot(True)

        self.layout_timer.timeout.connect(
            self.update_chat_geometry
        )

        self.scroll_timer = QTimer(self)

        self.scroll_timer.setSingleShot(True)

        self.scroll_timer.timeout.connect(
            self.scroll_to_bottom
        )

        self.scroll_animation = QPropertyAnimation(
            self.bar,
            b"value",
            self
        )

        self.scroll_animation.setDuration(220)

        self.scroll_animation.setEasingCurve(
            QEasingCurve.Type.OutCubic
        )

        self.bar.rangeChanged.connect(
            self.on_range_changed
        )

        self.bar.sliderPressed.connect(
            self.pause_following
        )

        self.bar.sliderReleased.connect(
            self.check_scroll_position
        )

        self.bar.actionTriggered.connect(
            self.on_manual_scroll
        )

        QApplication.instance().installEventFilter(
            self
        )

    def eventFilter(self, obj, event):

        if not hasattr(self, "layout_timer"):

            return super().eventFilter(
                obj, event
            )

        if (

            obj is self.scroll.viewport()

            and event.type() == QEvent.Type.Resize

        ):

            self.schedule_layout()

        if isinstance(obj, QWidget):

            viewport = self.scroll.viewport()

            inside_chat = (

                obj is self.scroll

                or obj is self.bar

                or obj is viewport

                or viewport.isAncestorOf(obj)
            )

            if inside_chat:

                if event.type() == QEvent.Type.Wheel:

                    self.pause_following()

                    QTimer.singleShot(
                        0,
                        self.check_scroll_position
                    )

                elif event.type() == QEvent.Type.KeyPress:

                    if event.key() in (

                        Qt.Key.Key_Up,

                        Qt.Key.Key_Down,

                        Qt.Key.Key_PageUp,

                        Qt.Key.Key_PageDown,

                        Qt.Key.Key_Home,

                        Qt.Key.Key_End
                    ):

                        self.pause_following()

                        QTimer.singleShot(
                            0,
                            self.check_scroll_position
                        )

        return super().eventFilter(
            obj, event
        )

    def schedule_layout(self):

        if not self.layout_timer.isActive():

            self.layout_timer.start(0)

    def update_chat_geometry(self):

        viewport_width = max(
            1,
            self.scroll.viewport().width()
        )

        margins = self.chat_layout.contentsMargins()

        card_width = max(

            1,

            viewport_width

            - margins.left()

            - margins.right()
        )

        visible_cards = list(self.cards)

        if self.live_card is not None:

            visible_cards.append(
                self.live_card
            )

        total_height = (

            margins.top()

            + margins.bottom()
        )

        for card in visible_cards:

            total_height += card.fit_height(
                card_width
            )

        if len(visible_cards) > 1:

            total_height += (

                len(visible_cards) - 1

            ) * self.chat_layout.spacing()

        total_height = max(
            1,
            total_height
        )

        if (

            self.chat.width() != viewport_width

            or self.chat.height() != total_height

        ):

            self.chat.setFixedSize(
                viewport_width,
                total_height
            )

        self.chat_layout.invalidate()

        self.chat_layout.activate()

        # Сохраняем положение пользователя,
        # если старые сообщения были удалены.

        if self.removed_height:

            if (

                not self.follow_bottom

                and self.anchor_value is not None

            ):

                self.bar.setValue(
                    max(

                        self.bar.minimum(),

                        self.anchor_value
                        - self.removed_height
                    )
                )

            self.removed_height = 0

            self.anchor_value = None

        if self.follow_bottom:

            self.scroll_timer.start(0)

    def on_range_changed(
        self,
        minimum,
        maximum
    ):

        if self.follow_bottom:

            self.scroll_timer.start(0)

    def is_at_bottom(self):

        return (

            self.bar.maximum()

            - self.bar.value()

            <= 12
        )

    def pause_following(self):

        self.follow_bottom = False

        self.scroll_timer.stop()

        self.scroll_animation.stop()

        self.latest_button.show()

    def check_scroll_position(self):

        if self.bar.isSliderDown():
            return

        self.follow_bottom = self.is_at_bottom()

        self.latest_button.setVisible(
            not self.follow_bottom
        )

        if self.follow_bottom:

            self.scroll_timer.start(0)

    def on_manual_scroll(self, action):

        self.pause_following()

        QTimer.singleShot(
            0,
            self.check_scroll_position
        )

    def scroll_to_bottom(self):

        if not self.follow_bottom:
            return

        if self.bar.isSliderDown():
            return

        target = self.bar.maximum()

        if (

            self.scroll_animation.state()

            == QAbstractAnimation.State.Running

            and self.scroll_animation.endValue()

            == target

        ):

            return

        self.scroll_animation.stop()

        current = self.bar.value()

        if current == target:
            return

        self.scroll_animation.setStartValue(
            current
        )

        self.scroll_animation.setEndValue(
            target
        )

        self.scroll_animation.start()

        self.latest_button.hide()

    def jump_to_latest(self):

        self.follow_bottom = True

        self.latest_button.hide()

        self.schedule_layout()

        self.scroll_timer.start(0)

    # ==================================================
    # ИСТОРИЯ
    # ==================================================

    def history_limit(self):

        return max(

            1,

            min(

                1000,

                int(
                    self.settings.value(
                        "history_limit", 100
                    )
                )
            )
        )

    def load_history(self):

        try:

            data = json.loads(
                self.settings.value(
                    "messages", "[]"
                )
            )

            if isinstance(data, list):

                self.history = [

                    item

                    for item in data

                    if isinstance(item, dict)

                    and isinstance(
                        item.get("text"), str
                    )

                    and isinstance(
                        item.get("time"), str
                    )
                ]

        except (ValueError, TypeError):

            self.history = []

        self.history = self.history[
            -self.history_limit():
        ]

        for item in self.history:

            card = MessageCard(

                text=item["text"],

                timestamp=item["time"]
            )

            self.cards.append(card)
            self.register_selection(card)

            self.chat_layout.addWidget(card)

        self.save_history()

        self.update_count()

    def save_history(self):

        self.settings.setValue(

            "messages",

            json.dumps(

                self.history,

                ensure_ascii=False
            )
        )

        self.settings.sync()

    def remove_oldest(self):

        if not self.cards:
            return

        card = self.cards.pop(0)
        self.update_selection()

        if not self.follow_bottom:

            if self.anchor_value is None:

                self.anchor_value = (
                    self.bar.value()
                )

            self.removed_height += (

                card.height()

                + self.chat_layout.spacing()
            )

        self.chat_layout.removeWidget(card)

        card.hide()

        card.deleteLater()

    def trim_history(self):

        while len(self.history) > self.history_limit():

            self.history.pop(0)

            self.remove_oldest()

    def update_count(self):

        self.count_label.setText(

            f"{len(self.history)} / "

            f"{self.history_limit()}"
        )

    # ==================================================
    # LIVE-ТРАНСКРИПЦИЯ
    # ==================================================

    def update_preview(self, text):

        text = text.strip()

        if not text:

            self.remove_live_card()

            return

        if self.live_card is None:

            self.live_card = MessageCard(

                text=text,

                live=True
            )

            self.register_selection(self.live_card)
            self.chat_layout.addWidget(
                self.live_card
            )

        elif self.live_card.body.text() != text:

            self.live_card.set_text(text)

        else:

            return

        self.schedule_layout()

    def add_message(self, text):

        text = text.strip()

        if not text:
            return

        timestamp = datetime.now().strftime(
            "%H:%M:%S"
        )

        item = {

            "time": timestamp,

            "text": text
        }

        # Текущая зеленая карточка
        # превращается в обычное сообщение.

        if self.live_card is not None:

            card = self.live_card

            card.finalize(
                text,
                timestamp
            )

            self.live_card = None

        else:

            card = MessageCard(

                text=text,

                timestamp=timestamp
            )

            self.register_selection(card)
            self.chat_layout.addWidget(card)

        self.cards.append(card)

        self.history.append(item)
        self.update_selection()

        self.trim_history()

        self.save_history()

        self.update_count()

        self.schedule_layout()

    def remove_live_card(self):

        if self.live_card is None:
            return

        card = self.live_card

        self.live_card = None
        self.update_selection()

        self.chat_layout.removeWidget(card)

        card.hide()

        card.deleteLater()

        self.schedule_layout()

    # ==================================================
    # ПРИНУДИТЕЛЬНОЕ ЗАВЕРШЕНИЕ ФРАЗЫ
    # ==================================================

    def finish_current_phrase(self):

        if not self.worker.isRunning():
            return

        self.worker.finish_phrase()

    # ==================================================
    # КОПИРОВАНИЕ И ОЧИСТКА
    # ==================================================

    def copy_all(self):

        text = "\n".join(

            item["text"]

            for item in self.history
        )

        QApplication.clipboard().setText(text)

    def clear_history(self):

        result = QMessageBox.question(

            self,

            "Очистка истории",

            "Удалить все сохранённые сообщения?"
        )

        if result != QMessageBox.StandardButton.Yes:

            return

        self.follow_bottom = True

        self.history.clear()

        for card in self.cards:

            self.chat_layout.removeWidget(card)

            card.hide()

            card.deleteLater()

        self.cards.clear()
        self.clear_selection()

        self.removed_height = 0

        self.anchor_value = None

        self.save_history()

        self.update_count()

        self.jump_to_latest()

    # ==================================================
    # НАСТРОЙКИ
    # ==================================================

    def open_settings(self):

        dialog = SettingsDialog(

            self.settings,

            self
        )

        if dialog.exec() != QDialog.DialogCode.Accepted:

            return

        if len(self.history) > dialog.history.value():

            result = QMessageBox.question(

                self,

                "Размер истории",

                "Старые сообщения сверх нового лимита "

                "будут удалены. Продолжить?"
            )

            if result != QMessageBox.StandardButton.Yes:

                return

        dialog.save(self.settings)
        self.update_audio_threshold()

        self.trim_history()

        self.save_history()

        self.update_count()

        self.schedule_layout()

    # ==================================================
    # УПРАВЛЕНИЕ РАСПОЗНАВАНИЕМ
    # ==================================================

    def update_audio_threshold(self):
        threshold = float(self.settings.value("threshold", 0.008))
        self.audio_meter.set_threshold(threshold)
        self.audio_threshold_label.setText(f"Порог: {threshold:.4f}")

    def update_audio_level(self):
        level = self.worker.get_audio_level() if self.worker.isRunning() else 0.0
        self.audio_meter.set_level(level)
        text = f"{20.0 * log10(level):.0f} dBFS" if level > 0.0 else "−∞ dBFS"
        if self.audio_level_label.text() != text:
            self.audio_level_label.setText(text)
        self.update_queue_status()

    def update_queue_status(self):
        pending, dropped = self.worker.get_queue_stats()
        active = self.worker.isRunning()
        lag = f"Очередь: {pending:.1f} с"
        color = "#e27676" if pending >= 2.0 - 1e-9 else (
            "#d7a83f" if pending > 0.3 + 1e-9 else "#a5a5a5"
        )
        if self.audio_lag_label.text() != lag:
            self.audio_lag_label.setText(lag)
        style = f"color: {color}; font-size: 12px;"
        if self.audio_lag_label.styleSheet() != style:
            self.audio_lag_label.setStyleSheet(style)
        if not active:
            preview = "Live: —"
        elif self.worker.stop_event.is_set():
            preview = "Live: остановка"
        elif not self.worker.realtime:
            preview = "Live: выкл."
        else:
            interval = adaptive_preview_interval(
                self.worker.preview_interval, pending
            )
            preview = "Live: пауза" if interval is None else f"Live: {interval:.1f} с"
        if self.audio_preview_label.text() != preview:
            self.audio_preview_label.setText(preview)
        warning = f"⚠ Пропущено: {dropped:.1f} с" if dropped > 0 else ""
        if self.audio_dropped_label.text() != warning:
            self.audio_dropped_label.setText(warning)

    def update_startup_progress(self, step, title, percent, detail):
        if self.worker.stop_event.is_set() or self.closing:
            return
        self.startup_panel.show()
        self.startup_title.setText(title)
        self.startup_counter.setText(f"Этап {step} / 8")
        self.startup_detail.setText(detail)
        if percent < 0:
            self.startup_bar.setRange(0, 0)
            self.startup_percent.setText("—")
        else:
            self.startup_bar.setRange(0, 100)
            self.startup_bar.setValue(percent)
            self.startup_percent.setText(f"{percent}%")
        if step == 8 and percent == 100:
            self.startup_hide_timer.start(1000)

    def start_listening(self):

        if self.worker.isRunning():
            return

        language = self.settings.value(
            "language", "uk"
        )

        if language == "auto":

            language = None

        self.remove_live_card()

        self.worker.configure(

            source=self.settings.value(
                "source", "system"
            ),

            language=language,

            pause=float(
                self.settings.value(
                    "pause", 0.8
                )
            ),

            threshold=float(
                self.settings.value(
                    "threshold", 0.008
                )
            ),

            realtime=(

                self.settings.value(
                    "mode", "realtime"
                )

                == "realtime"
            ),

            preview_interval=float(
                self.settings.value(
                    "preview_interval", 0.8
                )
            )
        )

        self.start_button.setEnabled(False)

        self.stop_button.setEnabled(True)

        self.split_button.setEnabled(True)

        self.settings_button.setEnabled(False)

        self.startup_hide_timer.stop()
        self.update_startup_progress(1, "Подготовка к запуску", -1, "")
        self.worker.start()
        self.update_queue_status()

    def stop_listening(self):

        self.stop_button.setEnabled(False)

        self.split_button.setEnabled(False)

        self.update_status("Остановка...")
        self.startup_hide_timer.stop()
        if self.startup_panel.isVisible():
            self.startup_title.setText("Остановка…")
            self.startup_detail.setText("Ожидание завершения текущей операции")
            self.startup_bar.setRange(0, 0)
            self.startup_percent.setText("—")

        self.worker.stop()

    def on_finished(self):

        self.startup_hide_timer.stop()
        self.startup_panel.hide()
        self.audio_meter.set_level(0.0)
        self.audio_level_label.setText("−∞ dBFS")
        self.update_queue_status()
        self.remove_live_card()

        self.start_button.setEnabled(not self.closing)

        self.stop_button.setEnabled(False)

        self.split_button.setEnabled(False)

        self.settings_button.setEnabled(not self.closing)

        if self.closing:

            QTimer.singleShot(
                0,
                self.close
            )

    def update_status(self, text):

        self.status_label.setText(text)

        color = (

            "#5cdb95"

            if text == "Прослушивание..."

            else "#aaaaaa"
        )

        self.status_label.setStyleSheet(
            f"color: {color};"
        )

    def show_error(self, text):

        QMessageBox.critical(

            self,

            "Ошибка распознавания",

            text
        )

    def closeEvent(self, event):
        # Do not destroy a running QThread, or its native window handle,
        # while the ChatGPT worker is using it. Both finished signals
        # re-enter close() after their respective workers have stopped.
        if not self.closing:
            self.closing = True
            self.start_button.setEnabled(False)
            self.settings_button.setEnabled(False)
            self.set_chatgpt_busy(self.chatgpt_busy)
            self.chatgpt_worker.shutdown()

        if self.worker.isRunning():
            if not self.worker.stop_event.is_set():
                self.stop_listening()
            event.ignore()
            return

        if self.chatgpt_worker.isRunning():
            event.ignore()
            return

        self.save_history()
        QApplication.instance().removeEventFilter(self)
        event.accept()


# ==================================================
# ЗАПУСК ПРИЛОЖЕНИЯ
# ==================================================

if __name__ == "__main__":

    app = QApplication(sys.argv)

    app.setStyle("Fusion")

    app.setStyleSheet(STYLE)

    window = MainWindow()

    window.show()

    sys.exit(app.exec())
