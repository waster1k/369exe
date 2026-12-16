import os, sys, time
import pyautogui
import pygetwindow as gw

pyautogui.PAUSE = 0.25
pyautogui.FAILSAFE = True

BASE = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))

def asset(name):
    return os.path.join(BASE, "assets", name)

def activate_discord():
    wins = [w for w in gw.getAllTitles() if "Discord" in w]
    if wins:
        try:
            win = gw.getWindowsWithTitle(wins[0])[0]
            if win.isMinimized:
                win.restore()
            win.activate()
            time.sleep(0.5)
            return True
        except Exception:
            return False
    return False

def find_and_click(name, confidence=0.8, timeout=10, desc=""):
    path = asset(name)
    if not os.path.exists(path):
        return False, f"Не найден шаблон {name}"
    end = time.time() + timeout
    while time.time() < end:
        try:
            pos = pyautogui.locateCenterOnScreen(path, confidence=confidence)
            if pos:
                pyautogui.click(pos)
                time.sleep(0.4)
                return True, ""
        except Exception:
            pass
        time.sleep(0.3)
    return False, f"Не найдено на экране: {name} {desc}"

def click_field_and_type(field_name, text, confidence=0.8):
    ok, err = find_and_click(field_name, confidence=confidence, desc="(поле)")
    if not ok:
        return False, err
    pyautogui.hotkey("ctrl", "a")
    pyautogui.press("backspace")
    pyautogui.write(str(text), interval=0.05)
    return True, ""

def attach_screenshot(path):
    if not path or not os.path.isfile(path):
        return False, "Файл скриншота не найден."
    ok, err = find_and_click("modal_screenshot_upload.png", desc="(поле скриншота)")
    if not ok:
        return False, err
    time.sleep(1.2)
    pyautogui.write(path, interval=0.01)
    time.sleep(0.3)
    pyautogui.press("enter")
    time.sleep(1.0)
    return True, ""

def ui_register(data):
    if not activate_discord():
        return False, "Окно Discord не найдено."

    # 1. Зелёная "Зарегистрироваться"
    ok, err = find_and_click("btn_register_message.png", desc="(Зарегистрироваться)")
    if not ok: return False, err
    time.sleep(1.0)

    # 2. Синяя "Зарегистрировать"
    ok, err = find_and_click("btn_register_form.png", desc="(Зарегистрировать)")
    if not ok: return False, err
    time.sleep(1.0)

    # 2.5. Для НЕ-MCL: модалка "Заявка на Warzone" открывается сама
    if data.get("server", "MCL") != "MCL":
        # ждём поле названия команды (модалка уже открыта)
        ok, err = click_field_and_type("modal_teamname_field.png", data.get("team_name", ""))
        if not ok: return False, err
        # прикрепляем скрин оплаты
        ok, err = attach_screenshot(data.get("screenshot", ""))
        if not ok: return False, err
        # "Отправить"
        ok, err = find_and_click("modal_send.png", desc="(Отправить заявку Warzone)")
        if not ok: return False, err
        time.sleep(1.0)

    # 3. "Себя"
    ok, err = find_and_click("btn_self.png", desc="(Себя)")
    if not ok: return False, err
    time.sleep(0.8)

    # 4. Модалка "Ваш статик"
    ok, err = click_field_and_type("modal_static_field.png", data["players"][0]["static_id"])
    if not ok: return False, err
    ok, err = find_and_click("modal_send.png", desc="(Отправить в модалке)")
    if not ok: return False, err
    time.sleep(0.8)

    # 5. Игроки 2..N
    for i in range(2, int(data["players_count"]) + 1):
        btn = f"btn_player{i}.png"
        ok, err = find_and_click(btn, desc=f"(Игрок #{i})")
        if not ok: return False, err
        time.sleep(0.8)

        player = data["players"][i - 1] if i - 1 < len(data["players"]) else {}
        uname = player.get("discord_username", "")
        sid = player.get("static_id", "")

        ok, err = click_field_and_type("modal_username_field.png", uname)
        if not ok: return False, err
        time.sleep(0.8)
        pyautogui.press("down")
        pyautogui.press("enter")
        time.sleep(0.4)

        ok, err = click_field_and_type("modal_player_static_field.png", sid)
        if not ok: return False, err

        ok, err = find_and_click("modal_send.png", desc="(Отправить в модалке)")
        if not ok: return False, err
        time.sleep(0.8)

    # 6. "Отправить заявку"
    ok, err = find_and_click("btn_submit.png", desc="(Отправить заявку)")
    if not ok: return False, err
    time.sleep(0.6)

    return True, "Заявка отправлена."
