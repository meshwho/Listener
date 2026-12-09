
import sys
import json

from datetime import datetime

from PySide6.QtCore import (
    Qt,
    QSettings,
    QTimer,
    QEvent,
    QPropertyAnimation,
    QEasingCurve,
    QAbstractAnimation
)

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
    QCheckBox,
    QSpinBox,
    QDoubleSpinBox,
    QDialogButtonBox,
    QMessageBox,
    QSizePolicy,
    QLayout
)

from transcriber import Transcriber
from chatgpt_bridge import paste_into_chatgpt


STYLE = """
QWidget {
    background-color: #141414;
    color: #eeeeee;
    font-family: "Segoe UI";
    font-size: 14px;
}

QPushButton {
    background-color: #292929;
    border: 1px solid #383838;
    border-radius: 8px;
    padding: 9px 12px;
}

QPushButton:hover {
    background-color: #3a3a3a;
}

QPushButton:disabled {
    background-color: #252525;
    color: #666666;
}

QPushButton#start {
    background-color: #18794e;
    border: none;
    font-weight: bold;
}

QPushButton#start:hover {
    background-color: #21945f;
}

QPushButton#stop {
    background-color: #a83232;
    border: none;
}

QPushButton#stop:hover {
    background-color: #c43c3c;
}

QPushButton#split {
    background-color: #24569b;
    border: none;
}

QPushButton#split:hover {
    background-color: #326dba;
}

QPushButton#split:pressed {
    background-color: #1b437a;
}

QPushButton#start:disabled,
QPushButton#stop:disabled,
QPushButton#split:disabled {
    background-color: #252525;
    color: #666666;
}

QFrame#message {
    background-color: #252525;
    border-radius: 12px;
}

QFrame#liveFrame {
    background-color: #182820;
    border: 1px solid #29754a;
    border-radius: 12px;
}

QFrame#message QLabel,
QFrame#liveFrame QLabel {
    background-color: transparent;
    border: none;
}

QScrollArea {
    border: none;
}

QScrollBar:vertical {
    background: #141414;
    width: 8px;
    margin: 0px;
}

QScrollBar::handle:vertical {
    background: #484848;
    border-radius: 4px;
    min-height: 25px;
}

QScrollBar::handle:vertical:hover {
    background: #666666;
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
    background: #252525;
    border: 1px solid #444444;
    padding: 7px;
    border-radius: 6px;
}

QPushButton#copyMessage {
    font-size: 11px;
    padding: 4px 8px;
}

QPushButton#chatgptButton {
    background-color: #18794e;
    border: none;
    font-size: 11px;
    padding: 4px 8px;
}

QPushButton#chatgptButton:hover {
    background-color: #21945f;
}

QPushButton#sendSelected {
    background-color: #18794e;
    border: none;
}

QPushButton#sendSelected:hover {
    background-color: #21945f;
}

QPushButton#sendSelected:disabled {
    background-color: #252525;
    color: #666666;
}

QPushButton#selectionMode:checked {
    background-color: #24569b;
}

QCheckBox#selectMessage {
    background-color: transparent;
    spacing: 0px;
}

QPushButton#autoSendToggle {
    min-width: 68px;
    padding: 5px 10px;
    border-radius: 12px;
    background-color: #343434;
}

QPushButton#autoSendToggle:checked {
    background-color: #18794e;
    border: 1px solid #21945f;
}

QPushButton#latest {
    font-size: 12px;
    padding: 5px 10px;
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
            14, 10, 14, 12
        )

        self.card_layout.setSpacing(7)

        self.header = QHBoxLayout()

        self.header.setContentsMargins(
            0, 0, 0, 0
        )

        self.title_label = QLabel()
        self.selection_box = QCheckBox()
        self.selection_box.setObjectName("selectMessage")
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
            "font-size: 15px;"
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
            "color: #5cdb95; font-size: 12px;"
        )

        self.refresh_style()

    def finalize(self, text, timestamp):

        self.live = False

        self.setObjectName("message")

        self.title_label.setText(timestamp)

        self.title_label.setStyleSheet(
            "color: #999999; font-size: 12px;"
        )

        self.set_text(text)

        self.refresh_style()

    def refresh_style(self):

        self.style().unpolish(self)

        self.style().polish(self)

        self.updateGeometry()

        self.update()

    def copy_text(self):

        QApplication.clipboard().setText(
            self.body.text()
        )

    def send_to_chatgpt(self):
        self.window().send_text_to_chatgpt(self.body.text())

    def set_selection_mode(self, enabled):
        self.selection_box.setVisible(enabled)
        self.copy_button.setVisible(not enabled)
        self.chatgpt_button.setVisible(not enabled)
        if not enabled:
            self.selection_box.setChecked(False)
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

class MainWindow(QWidget):

    def __init__(self):
        super().__init__()

        self.setWindowTitle("Whisper Live")

        self.resize(720, 780)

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

        self.removed_height = 0

        self.anchor_value = None

        self.build_ui()

        self.setup_scrolling()

        self.worker = Transcriber()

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
            10, 14, 10, 12
        )

        root.setSpacing(12)

        # Верхняя панель

        header = QHBoxLayout()

        title = QLabel("Whisper Live")

        title.setStyleSheet(
            "font-size: 23px; font-weight: bold;"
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

        header.addWidget(title)
        header.addStretch()
        header.addWidget(self.selection_button)
        header.addWidget(self.settings_button)

        root.addLayout(header)

        model_label = QLabel(
            "Large V3 Turbo  •  CUDA  •  Local inference"
        )

        model_label.setStyleSheet(
            "color: #888888;"
        )

        root.addWidget(model_label)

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
            0, 4, 4, 4
        )

        self.chat_layout.setSpacing(10)

        self.chat_layout.setAlignment(
            Qt.AlignmentFlag.AlignTop
        )

        self.chat_layout.setSizeConstraint(
            QLayout.SizeConstraint.SetNoConstraint
        )

        self.chat.setFixedSize(1, 1)

        self.scroll.setWidget(self.chat)

        root.addWidget(self.scroll, 1)

        self.selection_panel = QWidget()
        selection_row = QHBoxLayout(self.selection_panel)
        selection_row.setContentsMargins(0, 0, 0, 0)
        self.selection_count = QLabel("Выбрано: 0")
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

        # Строка статуса

        status_row = QHBoxLayout()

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

        controls = QHBoxLayout()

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

        root.addLayout(controls)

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

    def selected_cards(self):
        return [
            card for card in self.all_cards()
            if card.selection_box.isChecked() and card.body.text().strip()
        ]

    def update_selection(self, *_):
        count = len(self.selected_cards()) if self.selection_mode else 0
        self.selection_count.setText(f"Выбрано: {count}")
        self.send_selected_button.setText(f"В ChatGPT ({count})")
        self.send_selected_button.setEnabled(count > 0)
        self.reset_selection_button.setEnabled(count > 0)

    def clear_selection(self):
        for card in self.all_cards():
            checkbox = card.selection_box
            previous = checkbox.blockSignals(True)
            checkbox.setChecked(False)
            checkbox.blockSignals(previous)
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

    def send_text_to_chatgpt(self, text):
        text = text.strip()
        if not text:
            return False

        QApplication.clipboard().setText(text)
        try:
            auto_send = self.settings.value(
                "chatgpt_auto_send", False, type=bool
            )
            paste_into_chatgpt(
                text, int(self.winId()), auto_send=auto_send
            )
            return True
        except Exception as e:
            QMessageBox.warning(
                self,
                "ChatGPT",
                f"{e}\n\nТекст сохранён в буфере обмена. "
                "Его можно вставить вручную."
            )
            return False

    def send_selected(self):
        # Card list order is chronological, independent of selection order.
        # Take a snapshot of the live text at the time of the click.
        text = "\n\n".join(
            card.body.text().strip()
            for card in self.selected_cards()
        )
        if text and self.send_text_to_chatgpt(text):
            self.clear_selection()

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

        self.trim_history()

        self.save_history()

        self.update_count()

        self.schedule_layout()

    # ==================================================
    # УПРАВЛЕНИЕ РАСПОЗНАВАНИЕМ
    # ==================================================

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

        self.worker.start()

    def stop_listening(self):

        self.stop_button.setEnabled(False)

        self.split_button.setEnabled(False)

        self.update_status("Остановка...")

        self.worker.stop()

    def on_finished(self):

        self.remove_live_card()

        self.start_button.setEnabled(True)

        self.stop_button.setEnabled(False)

        self.split_button.setEnabled(False)

        self.settings_button.setEnabled(True)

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

        if self.worker.isRunning():

            self.closing = True

            self.stop_listening()

            event.ignore()

        else:

            self.save_history()

            QApplication.instance().removeEventFilter(
                self
            )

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
