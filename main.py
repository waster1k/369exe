import sys, os, json
from datetime import datetime
import requests
from PIL import Image
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QImage, QPixmap, QIntValidator
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QLineEdit, QPushButton, QFrame, QScrollArea, QFileDialog,
    QMessageBox, QDialog, QFormLayout, QComboBox
)

try:
    from ui_client import ui_register
except Exception:
    ui_register = None

WINDOW_W, WINDOW_H = 1200, 850

def resource_path(rel):
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, rel)

if getattr(sys, "frozen", False):
    APP_DIR = os.path.dirname(sys.executable)
else:
    APP_DIR = os.path.dirname(os.path.abspath(__file__))

DATA_FILE = os.path.join(APP_DIR, "data.json")
CONFIG_FILE = os.path.join(APP_DIR, "config.json")

def load_json(path, default):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default

def save_json(path, data):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

def make_logo_transparent(path):
    if not os.path.exists(path):
        return None
    img = Image.open(path).convert("RGBA")
    px = img.load(); w, h = img.size
    for y in range(h):
        for x in range(w):
            r, g, b, a = px[x, y]
            if r > 230 and g > 230 and b > 230:
                px[x, y] = (r, g, b, 0)
    return img

def pil_to_qpixmap(img):
    img = img.convert("RGBA")
    data = img.tobytes("raw", "RGBA")
    qimg = QImage(data, img.size[0], img.size[1], QImage.Format_RGBA8888)
    return QPixmap.fromImage(qimg)

def send_to_discord_with_file(config, content, file_path=None):
    token = (config.get("token") or "").strip()
    channel_id = (config.get("channel_id") or "").strip()
    if not token or not channel_id:
        return False, "Не заданы Bot Token и Channel ID (⚙ Discord)."
    url = f"https://discord.com/api/v10/channels/{channel_id}/messages"
    headers = {"Authorization": token}
    try:
        if file_path and os.path.isfile(file_path):
            with open(file_path, "rb") as f:
                files = {"file": (os.path.basename(file_path), f)}
                data = {"payload_json": json.dumps({"content": content})}
                r = requests.post(url, headers=headers, data=data, files=files, timeout=30)
        else:
            headers["Content-Type"] = "application/json"
            r = requests.post(url, headers=headers, json={"content": content}, timeout=15)
        return (r.status_code < 300), f"HTTP {r.status_code}: {r.text[:200]}"
    except Exception as e:
        return False, str(e)

class TokenDialog(QDialog):
    def __init__(self, parent, config):
        super().__init__(parent)
        self.setWindowTitle("Discord — настройки токена")
        self.setFixedWidth(480)
        self.setStyleSheet("background:#121212; color:#e6e6e6;")
        lay = QFormLayout(self); lay.setSpacing(10)
        self.token = QLineEdit(config.get("token", "")); self.token.setPlaceholderText("User Token")
        self.channel = QLineEdit(config.get("channel_id", "")); self.channel.setPlaceholderText("Channel ID")
        lay.addRow("User Token:", self.token)
        lay.addRow("Channel ID:", self.channel)
        note = QLabel("Токен пользователя (self-bot). Используй с осторожностью.")
        note.setStyleSheet("color:#888; font-size:12px;")
        lay.addRow(note)
        btns = QHBoxLayout()
        ok = QPushButton("Сохранить"); ok.setObjectName("primary_green")
        cancel = QPushButton("Отмена")
        ok.clicked.connect(self.accept); cancel.clicked.connect(self.reject)
        btns.addStretch(); btns.addWidget(cancel); btns.addWidget(ok)
        lay.addRow(btns)

    def result_config(self):
        return {"token": self.token.text().strip(), "channel_id": self.channel.text().strip()}

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("369 — Team Registration Manager")
        self.setFixedSize(WINDOW_W, WINDOW_H)
        self.config = load_json(CONFIG_FILE, {"token": "", "channel_id": ""})
        self.data = load_json(DATA_FILE, {})
        self.scheduled_datetime = None
        self.scheduler = QTimer(self)
        self.scheduler.setInterval(1000)
        self.scheduler.timeout.connect(self.check_schedule)
        self.digits = QIntValidator(0, 999999999, self)
        self._build_ui()
        self._load_data_into_ui()
        self._on_server_changed()
        self._update_buttons_state()

    def _logo_widget(self):
        w = QWidget(); w.setFixedSize(64, 64)
        lay = QHBoxLayout(w); lay.setContentsMargins(0, 0, 0, 0); lay.setAlignment(Qt.AlignCenter)
        lbl = QLabel(); lbl.setAlignment(Qt.AlignCenter)
        img = make_logo_transparent(resource_path("logo.png"))
        if img is not None:
            pm = pil_to_qpixmap(img).scaledToHeight(56, Qt.SmoothTransformation)
            lbl.setPixmap(pm)
        else:
            lbl.setText("369"); lbl.setStyleSheet("color:#e01b1b; font-size:26px; font-weight:900;")
        lay.addWidget(lbl)
        return w

    def _static_field(self, placeholder):
        e = QLineEdit()
        e.setPlaceholderText(placeholder)
        e.setValidator(self.digits)
        return e

    def _section_label(self, text):
        lbl = QLabel(text)
        lbl.setObjectName("section")
        lbl.setAlignment(Qt.AlignCenter)
        return lbl

    def _build_ui(self):
        root = QWidget(); root.setObjectName("root")
        self.setCentralWidget(root)
        outer = QVBoxLayout(root); outer.setContentsMargins(24, 18, 24, 18); outer.setSpacing(14)

        header = QHBoxLayout(); header.setSpacing(12)
        header.addWidget(self._logo_widget())
        title_col = QVBoxLayout(); title_col.setSpacing(0)
        title_col.addWidget(self._label("369", "title"))
        title_col.addWidget(self._label("TEAM REGISTRATION MANAGER", "subtitle"))
        header.addLayout(title_col)
        header.addStretch()
        settings_btn = QPushButton("⚙ Discord"); settings_btn.setFixedHeight(34)
        settings_btn.clicked.connect(self.open_token_dialog)
        header.addWidget(settings_btn, 0, Qt.AlignTop)
        outer.addLayout(header)

        scroll = QScrollArea(); scroll.setWidgetResizable(True)
        content = QWidget(); content.setObjectName("content")
        col = QVBoxLayout(content); col.setContentsMargins(0, 0, 0, 0); col.setSpacing(14)

        top_row = QHBoxLayout(); top_row.setSpacing(14)

        # РАСПИСАНИЕ
        sch_card = QFrame(); sch_card.setObjectName("card")
        sch_lay = QVBoxLayout(sch_card); sch_lay.setContentsMargins(18, 16, 18, 16); sch_lay.setSpacing(10)
        sch_lay.addWidget(self._section_label("РАСПИСАНИЕ"))

        time_row = QHBoxLayout(); time_row.setSpacing(10)
        self.hh = self._time_field("Часы", "18")
        self.mm = self._time_field("Минуты", "30")
        self.ss = self._time_field("Секунды", "0")
        time_row.addLayout(self.hh[0]); time_row.addLayout(self.mm[0]); time_row.addLayout(self.ss[0])
        sch_lay.addLayout(time_row)

        self.schedule_status = QLabel("Время регистрации: —")
        self.schedule_status.setObjectName("schedule_status")
        self.schedule_status.setAlignment(Qt.AlignCenter)
        sch_lay.addWidget(self.schedule_status)

        hint = self._label("Время по часовому поясу Windows. Отправка сработает, пока приложение открыто.", "hint")
        hint.setAlignment(Qt.AlignCenter)
        sch_lay.addWidget(hint)

        reset_row = QHBoxLayout()
        reset_row.addStretch()
        self.btn_reset_time = QPushButton("Сброс времени")
        self.btn_reset_time.clicked.connect(self.reset_plan)
        reset_row.addWidget(self.btn_reset_time)
        reset_row.addStretch()
        sch_lay.addLayout(reset_row)

        top_row.addWidget(sch_card, 1)

        # ДАННЫЕ КОМАНДЫ
        team_card = QFrame(); team_card.setObjectName("card")
        team_lay = QVBoxLayout(team_card); team_lay.setContentsMargins(18, 16, 18, 16); team_lay.setSpacing(8)
        team_lay.addWidget(self._section_label("ДАННЫЕ КОМАНДЫ"))
        team_lay.addWidget(self._label("Название команды", "field_label"))
        self.team_name = QLineEdit(); self.team_name.setPlaceholderText("Введите название")
        team_lay.addWidget(self.team_name)

        self.shot_label = self._label("Скриншот", "field_label")
        team_lay.addWidget(self.shot_label)
        self.shot_row_widget = QWidget()
        shot_row = QHBoxLayout(self.shot_row_widget); shot_row.setContentsMargins(0, 0, 0, 0)
        self.shot_path = QLineEdit(); self.shot_path.setPlaceholderText("Файл не выбран")
        self.pick_btn = QPushButton("Выбрать…"); self.pick_btn.clicked.connect(self.pick_screenshot)
        shot_row.addWidget(self.shot_path, 1); shot_row.addWidget(self.pick_btn)
        team_lay.addWidget(self.shot_row_widget)

        team_lay.addWidget(self._label("Количество игроков", "field_label"))
        self.players_count = QComboBox()
        self.players_count.addItems(["2", "3", "4"])
        self.players_count.currentIndexChanged.connect(self._update_players_visibility)
        team_lay.addWidget(self.players_count)

        team_lay.addWidget(self._label("Сервер", "field_label"))
        self.server_combo = QComboBox()
        self.server_combo.addItems(["MCL", "Остальные"])
        self.server_combo.currentIndexChanged.connect(self._on_server_changed)
        team_lay.addWidget(self.server_combo)

        top_row.addWidget(team_card, 1)

        col.addLayout(top_row)

        # СОСТАВ
        roster_card = QFrame(); roster_card.setObjectName("card")
        roster_lay = QVBoxLayout(roster_card); roster_lay.setContentsMargins(18, 16, 18, 16); roster_lay.setSpacing(12)
        roster_lay.addWidget(self._section_label("СОСТАВ КОМАНДЫ"))

        p1_frame = QFrame(); p1_frame.setObjectName("player_card")
        p1_lay = QVBoxLayout(p1_frame); p1_lay.setContentsMargins(14, 12, 14, 12); p1_lay.setSpacing(6)
        p1_lay.addWidget(self._label("ИГРОК 1 — РЕГИСТРАТОР", "player_title"))
        p1_lay.addWidget(self._label("Static ID", "field_label"))
        self.p1_static = self._static_field("Введите Static ID")
        p1_lay.addWidget(self.p1_static)
        roster_lay.addWidget(p1_frame)

        self.player_widgets = []
        for i in range(2, 5):
            frame = QFrame(); frame.setObjectName("player_card")
            fl = QVBoxLayout(frame); fl.setContentsMargins(14, 12, 14, 12); fl.setSpacing(6)
            fl.addWidget(self._label(f"ИГРОК {i}", "player_title"))

            fl.addWidget(self._label("Discord Username", "field_label"))
            username_edit = QLineEdit(); username_edit.setPlaceholderText("Введите Discord Username")
            fl.addWidget(username_edit)

            fl.addWidget(self._label("Static ID", "field_label"))
            static_edit = self._static_field("Введите Static ID")
            fl.addWidget(static_edit)

            roster_lay.addWidget(frame)
            self.player_widgets.append((frame, username_edit, static_edit))

        col.addWidget(roster_card)

        links_card = QFrame(); links_card.setObjectName("card")
        links_lay = QVBoxLayout(links_card); links_lay.setContentsMargins(18, 16, 18, 16); links_lay.setSpacing(8)
        links_lay.addWidget(self._section_label("ССЫЛКА НА СООБЩЕНИЕ DISCORD"))
        self.discord_link = QLineEdit(); self.discord_link.setPlaceholderText("https://discord.com/channels/...")
        links_lay.addWidget(self.discord_link)
        col.addWidget(links_card)

        col.addStretch()
        scroll.setWidget(content); outer.addWidget(scroll, 1)

        ctrl_card = QFrame(); ctrl_card.setObjectName("card")
        ctrl_outer = QVBoxLayout(ctrl_card); ctrl_outer.setContentsMargins(18, 12, 18, 12); ctrl_outer.setSpacing(8)
        ctrl_outer.addWidget(self._section_label("УПРАВЛЕНИЕ"))
        ctrl_row = QHBoxLayout()
        ctrl_row.addStretch()
        self.btn_plan = QPushButton("Запланировать"); self.btn_plan.setObjectName("primary_green")
        self.btn_plan.clicked.connect(self.plan_registration)
        self.btn_clear = QPushButton("Очистить форму"); self.btn_clear.setObjectName("danger")
        self.btn_clear.clicked.connect(self.clear_form)
        ctrl_row.addWidget(self.btn_plan)
        ctrl_row.addWidget(self.btn_clear)
        ctrl_row.addStretch()
        ctrl_outer.addLayout(ctrl_row)
        outer.addWidget(ctrl_card)

        required_fields = [self.team_name, self.discord_link, self.p1_static,
                           self.hh[1], self.mm[1], self.ss[1], self.shot_path]
        for _, d, s in self.player_widgets:
            required_fields.append(d); required_fields.append(s)
        for f in required_fields:
            f.textChanged.connect(self._update_buttons_state)

        self._update_players_visibility()

    def _time_field(self, label, default):
        wrap = QVBoxLayout(); wrap.setSpacing(4)
        wrap.addWidget(self._label(label, "field_label"))
        edit = QLineEdit(default); edit.setAlignment(Qt.AlignCenter); edit.setMaxLength(2)
        edit.setValidator(self.digits)
        wrap.addWidget(edit)
        return wrap, edit

    def _label(self, text, kind):
        lbl = QLabel(text)
        if kind == "section": lbl.setObjectName("section")
        elif kind == "subtitle": lbl.setObjectName("subtitle")
        elif kind == "title": lbl.setObjectName("title")
        elif kind == "field_label": lbl.setObjectName("field_label")
        elif kind == "player_title": lbl.setObjectName("player_title")
        elif kind == "hint": lbl.setObjectName("hint")
        elif kind == "schedule_status": lbl.setObjectName("schedule_status")
        return lbl

    def _update_players_visibility(self):
        count = int(self.players_count.currentText())
        for idx, (frame, d, s) in enumerate(self.player_widgets, start=2):
            frame.setVisible(idx <= count)
        self._update_buttons_state()

    def _on_server_changed(self):
        need_shot = self.server_combo.currentText() != "MCL"
        self.shot_label.setVisible(need_shot)
        self.shot_row_widget.setVisible(need_shot)
        self.shot_path.setProperty("invalid", "false")
        self._update_buttons_state()

    def _need_screenshot(self):
        return self.server_combo.currentText() != "MCL"

    def _set_state(self, widget, state):
        widget.setProperty("invalid", "true" if state == "invalid" else "false")
        widget.setProperty("filled", "true" if state == "filled" else "false")
        widget.style().unpolish(widget); widget.style().polish(widget)

    def _time_valid(self):
        try:
            h = int(self.hh[1].text() or 0); m = int(self.mm[1].text() or 0); s = int(self.ss[1].text() or 0)
            return 0 <= h < 24 and 0 <= m < 60 and 0 <= s < 60
        except ValueError:
            return False

    def _required_fields(self):
        fields = [
            (self.team_name, bool(self.team_name.text().strip())),
            (self.discord_link, bool(self.discord_link.text().strip())),
            (self.p1_static, bool(self.p1_static.text().strip())),
            (self.hh[1], self._time_valid()),
            (self.mm[1], self._time_valid()),
            (self.ss[1], self._time_valid()),
        ]
        count = int(self.players_count.currentText())
        for idx, (_, d, s) in enumerate(self.player_widgets, start=2):
            if idx <= count:
                fields.append((d, bool(d.text().strip())))
                fields.append((s, bool(s.text().strip())))
        if self._need_screenshot():
            fields.append((self.shot_path, bool(self.shot_path.text().strip())))
        return fields

    def _is_form_valid(self):
        return all(ok for _, ok in self._required_fields())

    def _update_buttons_state(self):
        for widget, ok in self._required_fields():
            self._set_state(widget, "filled" if ok else "invalid")
        self.btn_plan.setEnabled(self._is_form_valid())

    def _collect(self):
        players = [{"discord_username": "", "static_id": self.p1_static.text().strip()}]
        count = int(self.players_count.currentText())
        for idx, (_, u, s) in enumerate(self.player_widgets, start=2):
            if idx <= count:
                players.append({"discord_username": u.text().strip(), "static_id": s.text().strip()})
        return {
            "team_name": self.team_name.text().strip(),
            "schedule": f"{self.hh[1].text().strip()}:{self.mm[1].text().strip()}:{self.ss[1].text().strip()}",
            "players_count": count,
            "players": players,
            "discord_link": self.discord_link.text().strip(),
            "screenshot": self.shot_path.text().strip(),
            "server": self.server_combo.currentText(),
        }

    def _load_data_into_ui(self):
        d = self.data
        self.team_name.setText(d.get("team_name", ""))
        sch = d.get("schedule", "18:30:0").split(":")
        if len(sch) == 3:
            self.hh[1].setText(sch[0]); self.mm[1].setText(sch[1]); self.ss[1].setText(sch[2])
        self.discord_link.setText(d.get("discord_link", ""))
        self.shot_path.setText(d.get("screenshot", ""))
        count = str(d.get("players_count", 2))
        idx = self.players_count.findText(count)
        if idx >= 0:
            self.players_count.setCurrentIndex(idx)
        srv = d.get("server", "MCL")
        si = self.server_combo.findText(srv)
        if si >= 0:
            self.server_combo.setCurrentIndex(si)
        players = d.get("players", [])
        if players:
            self.p1_static.setText(players[0].get("static_id", ""))
            for i, p in enumerate(players[1:]):
                if i < len(self.player_widgets):
                    _, ue, se = self.player_widgets[i]
                    ue.setText(p.get("discord_username", ""))
                    se.setText(p.get("static_id", ""))
        self.schedule_status.setText("Время регистрации: —")

    def pick_screenshot(self):
        path, _ = QFileDialog.getOpenFileName(self, "Выбрать скриншот", "", "Images (*.png *.jpg *.jpeg *.bmp)")
        if path: self.shot_path.setText(path)

    def clear_form(self):
        for w in [self.team_name, self.discord_link, self.shot_path, self.p1_static]:
            w.clear()
        for _, u, s in self.player_widgets:
            u.clear(); s.clear()
        self._update_buttons_state()

    def _parse_time_today(self):
        try:
            h = int(self.hh[1].text() or 0); m = int(self.mm[1].text() or 0); s = int(self.ss[1].text() or 0)
            now = datetime.now()
            return now.replace(hour=h, minute=m, second=s, microsecond=0)
        except Exception:
            return None

    def plan_registration(self):
        if not self._is_form_valid():
            QMessageBox.warning(self, "369", "Заполните все обязательные поля.")
            return
        target = self._parse_time_today()
        if target is None:
            QMessageBox.warning(self, "369", "Некорректное время.")
            return
        if target <= datetime.now():
            QMessageBox.warning(self, "369", "Указанное время уже прошло. Задайте время на завтра или позже.")
            return
        self.scheduled_datetime = target
        self.schedule_status.setText(f"Время регистрации: {target.strftime('%H:%M:%S')}")
        self.scheduler.start()
        QMessageBox.information(self, "369", f"Отправка запланирована на {target.strftime('%H:%M:%S')}.")

    def reset_plan(self):
        self.scheduler.stop()
        self.scheduled_datetime = None
        self.schedule_status.setText("Время регистрации: —")

    def check_schedule(self):
        if not self.scheduled_datetime:
            return
        if datetime.now() >= self.scheduled_datetime:
            self.scheduler.stop()
            self.scheduled_datetime = None
            self.schedule_status.setText("Время регистрации: —")
            if ui_register is None:
                QMessageBox.warning(self, "369", "UI-кликер недоступен (ui_client.py не найден).")
                return
            ok, msg = ui_register(self._collect())
            if ok:
                QMessageBox.information(self, "369", "Заявка отправлена ✅")
            else:
                QMessageBox.warning(self, "369", f"Ошибка отправки:\n{msg}")

    def open_token_dialog(self):
        dlg = TokenDialog(self, self.config)
        if dlg.exec():
            self.config = dlg.result_config(); save_json(CONFIG_FILE, self.config)
            QMessageBox.information(self, "369", "Токен и канал сохранены.")

def main():
    app = QApplication(sys.argv)
    qss = resource_path("styles.qss")
    if os.path.exists(qss):
        with open(qss, "r", encoding="utf-8") as f:
            app.setStyleSheet(f.read())
    win = MainWindow(); win.show()
    sys.exit(app.exec())

if __name__ == "__main__":
    main()
