import sys, os, json, re
import requests
from PIL import Image
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QLineEdit, QPushButton, QFrame, QScrollArea, QFileDialog,
    QMessageBox, QDialog, QFormLayout
)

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
    headers = {"Authorization": f"Bot {token}"}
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
        self.setFixedWidth(520)
        self.setStyleSheet("background:#0b0b0d; color:#e6e6e6;")
        lay = QFormLayout(self); lay.setSpacing(10)
        self.token = QLineEdit(config.get("token", "")); self.token.setPlaceholderText("Bot Token")
        self.channel = QLineEdit(config.get("channel_id", "")); self.channel.setPlaceholderText("Channel ID")
        lay.addRow("Bot Token:", self.token)
        lay.addRow("Channel ID:", self.channel)
        note = QLabel("Бот должен быть на сервере и иметь право писать в этот канал.")
        note.setStyleSheet("color:#888; font-size:12px;")
        lay.addRow(note)
        btns = QHBoxLayout()
        ok = QPushButton("Сохранить"); ok.setObjectName("primary")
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
        self.setFixedSize(1100, 800)
        self.config = load_json(CONFIG_FILE, {"token": "", "channel_id": ""})
        self.data = load_json(DATA_FILE, {})
        self.remaining = 0
        self.running = False
        self.timer = QTimer(self); self.timer.setInterval(1000); self.timer.timeout.connect(self.tick)
        self._build_ui()
        self._load_data_into_ui()
        self._update_buttons_state()

    def _logo_widget(self):
        w = QWidget(); w.setFixedHeight(170)
        lay = QHBoxLayout(w); lay.setContentsMargins(0, 0, 0, 0); lay.setAlignment(Qt.AlignCenter)
        lbl = QLabel(); lbl.setAlignment(Qt.AlignCenter)
        logo_path = resource_path("logo.png")
        img = make_logo_transparent(logo_path)
        if img is not None:
            pm = pil_to_qpixmap(img).scaledToHeight(160, Qt.SmoothTransformation)
            lbl.setPixmap(pm)
        else:
            lbl.setText("3 6 9")
            lbl.setStyleSheet("color:#ff1a1a; font-size:110px; font-weight:900; letter-spacing:14px; background: transparent;")
        lay.addWidget(lbl)
        return w

    def _build_ui(self):
        root = QWidget(); root.setObjectName("root")
        self.setCentralWidget(root)
        outer = QVBoxLayout(root); outer.setContentsMargins(18, 12, 18, 12); outer.setSpacing(12)

        header = QHBoxLayout()
        header.addWidget(self._logo_widget(), 1)
        settings_btn = QPushButton("⚙ Discord"); settings_btn.setFixedHeight(38)
        settings_btn.clicked.connect(self.open_token_dialog)
        header.addWidget(settings_btn, 0, Qt.AlignTop)
        outer.addLayout(header)

        timer_card = QFrame(); timer_card.setObjectName("card")
        tl = QHBoxLayout(timer_card); tl.setContentsMargins(16, 12, 16, 12)

        left = QVBoxLayout(); left.addWidget(self._label("РАСПИСАНИЕ", "section"))
        self.schedule = QLineEdit(self.data.get("schedule", "18:30:00"))
        self.schedule.setFixedWidth(140); left.addWidget(self.schedule); tl.addLayout(left)

        mid = QVBoxLayout(); mid.addWidget(self._label("ТАЙМЕР РЕГИСТРАЦИИ", "section"))
        self.clock = QLabel("00:00:00"); self.clock.setObjectName("clock"); self.clock.setAlignment(Qt.AlignCenter)
        mid.addWidget(self.clock); tl.addLayout(mid, 1)

        right = QVBoxLayout(); right.addWidget(self._label("", "section"))
        row = QHBoxLayout()
        self.btn_start = QPushButton("Старт"); self.btn_start.setObjectName("primary")
        self.btn_pause = QPushButton("Пауза"); self.btn_reset = QPushButton("Сброс")
        self.btn_start.clicked.connect(self.start_timer)
        self.btn_pause.clicked.connect(self.pause_timer)
        self.btn_reset.clicked.connect(self.reset_timer)
        row.addWidget(self.btn_start); row.addWidget(self.btn_pause); row.addWidget(self.btn_reset)
        right.addLayout(row)
        row2 = QHBoxLayout(); self.btn_set = QPushButton("Задать время")
        self.btn_set.clicked.connect(self.set_from_schedule); row2.addWidget(self.btn_set)
        right.addLayout(row2); tl.addLayout(right)
        outer.addWidget(timer_card)

        scroll = QScrollArea(); scroll.setWidgetResizable(True)
        form_wrap = QWidget(); form = QVBoxLayout(form_wrap)
        form.setContentsMargins(0, 0, 0, 0); form.setSpacing(12)

        team_card = QFrame(); team_card.setObjectName("card")
        tcl = QFormLayout(team_card); tcl.setContentsMargins(16, 12, 16, 12); tcl.setSpacing(10)
        tcl.addRow(self._label("ДАННЫЕ КОМАНДЫ", "section"))
        self.team_name = QLineEdit(); self.team_name.setPlaceholderText("Введите название")
        tcl.addRow("Название команды:", self.team_name)
        form.addWidget(team_card)

        roster_card = QFrame(); roster_card.setObjectName("card")
        rcl = QVBoxLayout(roster_card); rcl.setContentsMargins(16, 12, 16, 12); rcl.setSpacing(10)
        rcl.addWidget(self._label("СОСТАВ КОМАНДЫ", "section"))
        rcl.addWidget(self._label("Игрок 1 — Регистратор", "sub"))
        self.p1_discord = QLineEdit(); self.p1_discord.setPlaceholderText("Discord ID")
        rcl.addWidget(self.p1_discord)
        self.p2_name, self.p2_discord = self._player_row(rcl, "Игрок 2")
        self.p3_name, self.p3_discord = self._player_row(rcl, "Игрок 3")
        form.addWidget(roster_card)

        links_card = QFrame(); links_card.setObjectName("card")
        lcl = QFormLayout(links_card); lcl.setContentsMargins(16, 12, 16, 12); lcl.setSpacing(10)
        lcl.addRow(self._label("ССЫЛКА И СКРИНШОТ", "section"))
        self.discord_link = QLineEdit(); self.discord_link.setPlaceholderText("https://discord.com/channels/...")
        lcl.addRow("Ссылка на сообщение Discord:", self.discord_link)
        shot_row = QHBoxLayout()
        self.shot_path = QLineEdit(); self.shot_path.setPlaceholderText("Путь к скриншоту")
        pick = QPushButton("Выбрать…"); pick.clicked.connect(self.pick_screenshot)
        shot_row.addWidget(self.shot_path, 1); shot_row.addWidget(pick)
        lcl.addRow("Скриншот:", shot_row)
        form.addWidget(links_card)

        ctrl_card = QFrame(); ctrl_card.setObjectName("card")
        ccl = QHBoxLayout(ctrl_card); ccl.setContentsMargins(16, 12, 16, 12)
        ccl.addWidget(self._label("УПРАВЛЕНИЕ", "section")); ccl.addStretch()
        self.btn_register = QPushButton("Зарегистрировать"); self.btn_register.setObjectName("primary")
        self.btn_clear = QPushButton("Очистить форму"); self.btn_clear.setObjectName("danger")
        self.btn_register.clicked.connect(self.register)
        self.btn_clear.clicked.connect(self.clear_form)
        ccl.addWidget(self.btn_register); ccl.addWidget(self.btn_clear)
        form.addWidget(ctrl_card)

        form.addStretch(); scroll.setWidget(form_wrap); outer.addWidget(scroll, 1)

        required_fields = [self.team_name, self.schedule, self.p1_discord, self.p2_name, self.p2_discord,
                           self.p3_name, self.p3_discord, self.discord_link]
        for f in required_fields:
            f.textChanged.connect(self._update_buttons_state)

    def _label(self, text, kind):
        lbl = QLabel(text)
        if kind == "section": lbl.setObjectName("section")
        elif kind == "sub": lbl.setObjectName("sub")
        return lbl

    def _player_row(self, parent_layout, title):
        parent_layout.addWidget(self._label(title, "sub"))
        row = QHBoxLayout()
        name = QLineEdit(); name.setPlaceholderText("Username")
        disc = QLineEdit(); disc.setPlaceholderText("Discord ID")
        row.addWidget(name); row.addWidget(disc)
        parent_layout.addLayout(row)
        return name, disc

    def _set_invalid(self, widget, invalid):
        widget.setProperty("invalid", "true" if invalid else "false")
        widget.style().unpolish(widget); widget.style().polish(widget)

    def _required_fields(self):
        return [
            (self.team_name, bool(self.team_name.text().strip())),
            (self.schedule, self._parse_schedule() > 0),
            (self.p1_discord, bool(self.p1_discord.text().strip())),
            (self.p2_name, bool(self.p2_name.text().strip())),
            (self.p2_discord, bool(self.p2_discord.text().strip())),
            (self.p3_name, bool(self.p3_name.text().strip())),
            (self.p3_discord, bool(self.p3_discord.text().strip())),
            (self.discord_link, bool(self.discord_link.text().strip())),
        ]

    def _is_form_valid(self):
        return all(ok for _, ok in self._required_fields())

    def _refresh_invalid_styles(self):
        for widget, ok in self._required_fields():
            self._set_invalid(widget, not ok)

    def _update_buttons_state(self):
        self._refresh_invalid_styles()
        valid = self._is_form_valid()
        self.btn_register.setEnabled(valid)
        self.btn_start.setEnabled(valid)

    def _fmt(self, s):
        s = max(0, int(s)); h, r = divmod(s, 3600); m, sec = divmod(r, 60)
        return f"{h:02d}:{m:02d}:{sec:02d}"

    def _parse_schedule(self):
        txt = self.schedule.text().strip()
        m = re.match(r"^(\d{1,2}):(\d{2})(?::(\d{2}))?$", txt)
        if not m: return 0
        h, mi, se = int(m.group(1)), int(m.group(2)), int(m.group(3) or 0)
        return h * 3600 + mi * 60 + se

    def tick(self):
        if self.remaining > 0:
            self.remaining -= 1; self.clock.setText(self._fmt(self.remaining))
        else:
            self.timer.stop(); self.running = False; self.on_timer_finished()

    def start_timer(self):
        if not self._is_form_valid(): return
        if self.remaining <= 0:
            self.remaining = self._parse_schedule(); self.clock.setText(self._fmt(self.remaining))
        if not self.running and self.remaining > 0:
            self.running = True; self.timer.start()

    def pause_timer(self):
        self.running = False; self.timer.stop()

    def reset_timer(self):
        self.running = False; self.timer.stop()
        self.remaining = self._parse_schedule(); self.clock.setText(self._fmt(self.remaining))

    def set_from_schedule(self):
        self.remaining = self._parse_schedule(); self.clock.setText(self._fmt(self.remaining))

    def on_timer_finished(self):
        self.data = self._collect(); save_json(DATA_FILE, self.data)
        ok, msg = self._send_registration(auto=True)
        if ok:
            QMessageBox.information(self, "369", "Время вышло. Регистрация автоматически отправлена в Discord ✅")
        else:
            QMessageBox.warning(self, "369", f"Время вышло, но отправка не удалась:\n{msg}")

    def _collect(self):
        return {
            "team_name": self.team_name.text().strip(),
            "schedule": self.schedule.text().strip(),
            "player1_discord": self.p1_discord.text().strip(),
            "player2_name": self.p2_name.text().strip(),
            "player2_discord": self.p2_discord.text().strip(),
            "player3_name": self.p3_name.text().strip(),
            "player3_discord": self.p3_discord.text().strip(),
            "discord_link": self.discord_link.text().strip(),
            "screenshot": self.shot_path.text().strip(),
        }

    def _load_data_into_ui(self):
        d = self.data
        self.team_name.setText(d.get("team_name", ""))
        self.schedule.setText(d.get("schedule", "18:30:00"))
        self.p1_discord.setText(d.get("player1_discord", ""))
        self.p2_name.setText(d.get("player2_name", ""))
        self.p2_discord.setText(d.get("player2_discord", ""))
        self.p3_name.setText(d.get("player3_name", ""))
        self.p3_discord.setText(d.get("player3_discord", ""))
        self.discord_link.setText(d.get("discord_link", ""))
        self.shot_path.setText(d.get("screenshot", ""))
        self.set_from_schedule()

    def pick_screenshot(self):
        path, _ = QFileDialog.getOpenFileName(self, "Выбрать скриншот", "", "Images (*.png *.jpg *.jpeg *.bmp)")
        if path: self.shot_path.setText(path)

    def clear_form(self):
        for w in (self.team_name, self.p1_discord, self.p2_name, self.p2_discord,
                  self.p3_name, self.p3_discord, self.discord_link, self.shot_path):
            w.clear()
        self._update_buttons_state()

    def _build_message(self, d):
        return (
            "**НОВАЯ РЕГИСТРАЦИЯ — 369**\n"
            f"Команда: **{d['team_name'] or '—'}**\n"
            f"Расписание: `{d['schedule'] or '—'}`\n"
            f"Игрок 1 (Discord ID): `{d['player1_discord'] or '—'}`\n"
            f"Игрок 2: **{d['player2_name'] or '—'}** / `{d['player2_discord'] or '—'}`\n"
            f"Игрок 3: **{d['player3_name'] or '—'}** / `{d['player3_discord'] or '—'}`\n"
            f"Ссылка: {d['discord_link'] or '—'}"
        )

    def _send_registration(self, auto=False):
        d = self._collect()
        if not auto and not self._is_form_valid():
            return False, "Заполните все обязательные поля (кроме скриншота)."
        content = self._build_message(d)
        shot = d["screenshot"] or None
        return send_to_discord_with_file(self.config, content, file_path=shot)

    def register(self):
        if not self._is_form_valid():
            QMessageBox.warning(self, "369", "Заполните все обязательные поля (кроме скриншота).")
            return
        ok, msg = self._send_registration(auto=False)
        if ok:
            self.data = self._collect(); save_json(DATA_FILE, self.data)
            QMessageBox.information(self, "369", "Регистрация отправлена в Discord ✅")
        else:
            QMessageBox.critical(self, "369", f"Ошибка отправки:\n{msg}")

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