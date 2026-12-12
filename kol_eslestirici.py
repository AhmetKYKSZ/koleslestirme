"""
Kol Eşleştirici - Epic Games (ve diğer PC) oyunları için Xbox / PlayStation kolu köprüsü

Modlar:
  1) Xbox Emülasyonu : Kolu sanal Xbox 360 kolu olarak sunar (ViGEmBus gerekir)
  2) Klavye + Fare   : Kolu klavye/fareye çevirir (kol desteği olmayan oyunlar için)

Kurulum (Windows):
  pip install pygame vgamepad pynput
  (vgamepad kurulumu sırasında ViGEmBus sürücüsü yüklenir; gerekirse yeniden başlat)

Çalıştırma:
  python kol_eslestirici.py
"""
import os
import threading
import time
import tkinter as tk
from tkinter import ttk

# Oyun öndeyken de kol verisi okunabilsin
os.environ["SDL_JOYSTICK_ALLOW_BACKGROUND_EVENTS"] = "1"

import pygame
from pygame._sdl2 import controller as sdlc

# ----------------------------------------------------------------------------
# AYARLAR - klavye/fare modu eşlemeleri (istediğin gibi değiştir)
# ----------------------------------------------------------------------------
# Düğme adı -> klavye tuşu ("space", "shift", "ctrl", "enter", "esc", "tab",
# "up", "down", "left", "right" veya tek karakter)
KEY_MAP = {
    "A": "space",
    "B": "ctrl",
    "X": "e",
    "Y": "q",
    "LB": "shift",
    "RB": "r",
    "BACK": "tab",
    "START": "esc",
    "LS": "c",
    "RS": "v",
    "DPAD_UP": "up",
    "DPAD_DOWN": "down",
    "DPAD_LEFT": "left",
    "DPAD_RIGHT": "right",
}
STICK_KEYS = {"up": "w", "down": "s", "left": "a", "right": "d"}  # sol çubuk
STICK_THRESHOLD = 0.4
TRIGGER_THRESHOLD = 0.5  # sağ tetik = sol tık, sol tetik = sağ tık

# SDL düğme adları
BUTTONS = {
    "A": sdlc.CONTROLLER_BUTTON_A,
    "B": sdlc.CONTROLLER_BUTTON_B,
    "X": sdlc.CONTROLLER_BUTTON_X,
    "Y": sdlc.CONTROLLER_BUTTON_Y,
    "LB": sdlc.CONTROLLER_BUTTON_LEFTSHOULDER,
    "RB": sdlc.CONTROLLER_BUTTON_RIGHTSHOULDER,
    "BACK": sdlc.CONTROLLER_BUTTON_BACK,
    "START": sdlc.CONTROLLER_BUTTON_START,
    "GUIDE": sdlc.CONTROLLER_BUTTON_GUIDE,
    "LS": sdlc.CONTROLLER_BUTTON_LEFTSTICK,
    "RS": sdlc.CONTROLLER_BUTTON_RIGHTSTICK,
    "DPAD_UP": sdlc.CONTROLLER_BUTTON_DPAD_UP,
    "DPAD_DOWN": sdlc.CONTROLLER_BUTTON_DPAD_DOWN,
    "DPAD_LEFT": sdlc.CONTROLLER_BUTTON_DPAD_LEFT,
    "DPAD_RIGHT": sdlc.CONTROLLER_BUTTON_DPAD_RIGHT,
}

MODE_XBOX = "xbox"
MODE_KBM = "kbm"


def norm_axis(raw, deadzone):
    """-32768..32767 değerini -1..1'e çevirir ve ölü bölgeyi uygular."""
    v = max(-1.0, min(1.0, raw / 32767.0))
    a = abs(v)
    if a < deadzone:
        return 0.0
    scaled = (a - deadzone) / (1.0 - deadzone)
    return scaled if v > 0 else -scaled


class Engine:
    def __init__(self):
        self.mode = MODE_XBOX
        self.deadzone = 0.12
        self.mouse_speed = 18.0
        self.status = "Durduruldu"
        self.pad_names = []
        self._stop = threading.Event()
        self._thread = None

    # -- kontrol --------------------------------------------------------
    def start(self):
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def stop(self):
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=2)
        self.status = "Durduruldu"

    # -- ana döngü --------------------------------------------------------
    def _run(self):
        mode = self.mode  # çalışırken mod değişmez; durdurup yeniden başlat
        try:
            pygame.display.init()
            sdlc.init()
        except Exception as e:
            self.status = f"Pygame hatası: {e}"
            return

        pads = {}  # instance_id -> Controller

        def open_pad(index):
            if sdlc.is_controller(index):
                c = sdlc.Controller(index)
                pads[c.as_joystick().get_instance_id()] = c

        for i in range(sdlc.get_count()):
            open_pad(i)

        vpad = None
        kb = mouse = None
        try:
            if mode == MODE_XBOX:
                import vgamepad as vg
                vpad = vg.VX360Gamepad()
                self._vg = vg
                xmap = {
                    "A": vg.XUSB_BUTTON.XUSB_GAMEPAD_A,
                    "B": vg.XUSB_BUTTON.XUSB_GAMEPAD_B,
                    "X": vg.XUSB_BUTTON.XUSB_GAMEPAD_X,
                    "Y": vg.XUSB_BUTTON.XUSB_GAMEPAD_Y,
                    "LB": vg.XUSB_BUTTON.XUSB_GAMEPAD_LEFT_SHOULDER,
                    "RB": vg.XUSB_BUTTON.XUSB_GAMEPAD_RIGHT_SHOULDER,
                    "BACK": vg.XUSB_BUTTON.XUSB_GAMEPAD_BACK,
                    "START": vg.XUSB_BUTTON.XUSB_GAMEPAD_START,
                    "GUIDE": vg.XUSB_BUTTON.XUSB_GAMEPAD_GUIDE,
                    "LS": vg.XUSB_BUTTON.XUSB_GAMEPAD_LEFT_THUMB,
                    "RS": vg.XUSB_BUTTON.XUSB_GAMEPAD_RIGHT_THUMB,
                    "DPAD_UP": vg.XUSB_BUTTON.XUSB_GAMEPAD_DPAD_UP,
                    "DPAD_DOWN": vg.XUSB_BUTTON.XUSB_GAMEPAD_DPAD_DOWN,
                    "DPAD_LEFT": vg.XUSB_BUTTON.XUSB_GAMEPAD_DPAD_LEFT,
                    "DPAD_RIGHT": vg.XUSB_BUTTON.XUSB_GAMEPAD_DPAD_RIGHT,
                }
            else:
                from pynput.keyboard import Controller as KB, Key
                from pynput.mouse import Controller as Mouse, Button
                kb, mouse = KB(), Mouse()
                special = {
                    "space": Key.space, "shift": Key.shift, "ctrl": Key.ctrl,
                    "enter": Key.enter, "esc": Key.esc, "tab": Key.tab,
                    "up": Key.up, "down": Key.down, "left": Key.left, "right": Key.right,
                }
                resolve = lambda k: special.get(k, k)
                self._Button = Button
        except Exception as e:
            if "BUS_NOT_FOUND" in str(e):
                self.status = ("ViGEmBus sürücüsü kurulu değil. github.com/nefarius/ViGEmBus/releases "
                               "adresinden kurup programı yeniden aç.")
            else:
                self.status = f"Başlatılamadı: {e}"
            return

        pressed_btn = {}      # düğme durumu
        held_keys = set()     # basılı klavye tuşları
        click = {"l": False, "r": False}
        mx = my = 0.0

        def set_key(key, down):
            k = resolve(key)
            if down and key not in held_keys:
                kb.press(k)
                held_keys.add(key)
            elif not down and key in held_keys:
                kb.release(k)
                held_keys.discard(key)

        self.status = "Çalışıyor - kol bekleniyor..."
        try:
            while not self._stop.is_set():
                for e in pygame.event.get():
                    if e.type == pygame.CONTROLLERDEVICEADDED:
                        open_pad(e.device_index)
                    elif e.type == pygame.CONTROLLERDEVICEREMOVED:
                        pads.pop(e.instance_id, None)

                self.pad_names = [c.name for c in pads.values()]
                if not pads:
                    self.status = "Çalışıyor - kol bekleniyor..."
                    time.sleep(0.05)
                    continue
                pad = next(iter(pads.values()))  # ilk bağlı kol
                self.status = f"Aktif: {pad.name}  [{'Xbox emülasyonu' if mode == MODE_XBOX else 'Klavye+Fare'}]"

                lx = norm_axis(pad.get_axis(sdlc.CONTROLLER_AXIS_LEFTX), self.deadzone)
                ly = norm_axis(pad.get_axis(sdlc.CONTROLLER_AXIS_LEFTY), self.deadzone)
                rx = norm_axis(pad.get_axis(sdlc.CONTROLLER_AXIS_RIGHTX), self.deadzone)
                ry = norm_axis(pad.get_axis(sdlc.CONTROLLER_AXIS_RIGHTY), self.deadzone)
                lt = max(0.0, pad.get_axis(sdlc.CONTROLLER_AXIS_TRIGGERLEFT) / 32767.0)
                rt = max(0.0, pad.get_axis(sdlc.CONTROLLER_AXIS_TRIGGERRIGHT) / 32767.0)

                if mode == MODE_XBOX:
                    # SDL'de yukarı negatif, XInput'ta pozitif -> Y'yi ters çevir
                    vpad.left_joystick(int(lx * 32767), int(-ly * 32767))
                    vpad.right_joystick(int(rx * 32767), int(-ry * 32767))
                    vpad.left_trigger(int(lt * 255))
                    vpad.right_trigger(int(rt * 255))
                    for name, sdl_btn in BUTTONS.items():
                        now = bool(pad.get_button(sdl_btn))
                        if now != pressed_btn.get(name, False):
                            pressed_btn[name] = now
                            (vpad.press_button if now else vpad.release_button)(button=xmap[name])
                    vpad.update()
                else:
                    set_key(STICK_KEYS["left"], lx < -STICK_THRESHOLD)
                    set_key(STICK_KEYS["right"], lx > STICK_THRESHOLD)
                    set_key(STICK_KEYS["up"], ly < -STICK_THRESHOLD)
                    set_key(STICK_KEYS["down"], ly > STICK_THRESHOLD)
                    for name, key in KEY_MAP.items():
                        set_key(key, bool(pad.get_button(BUTTONS[name])))
                    # sağ çubuk -> fare (eğri: küçük hareketlerde hassas)
                    mx += (rx * abs(rx)) * self.mouse_speed
                    my += (ry * abs(ry)) * self.mouse_speed
                    dx, dy = int(mx), int(my)
                    if dx or dy:
                        mouse.move(dx, dy)
                        mx -= dx
                        my -= dy
                    for side, val, btn in (("l", rt, self._Button.left), ("r", lt, self._Button.right)):
                        down = val > TRIGGER_THRESHOLD
                        if down != click[side]:
                            click[side] = down
                            (mouse.press if down else mouse.release)(btn)

                time.sleep(0.004)  # ~250 Hz
        finally:
            # takılı kalan tuşları bırak
            if kb:
                for key in list(held_keys):
                    kb.release(resolve(key))
                for side, btn in (("l", self._Button.left), ("r", self._Button.right)):
                    if click[side]:
                        mouse.release(btn)
            if vpad:
                vpad.reset()
                vpad.update()
                del vpad
            for c in pads.values():
                c.quit()
            sdlc.quit()
            pygame.display.quit()


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Kol Eşleştirici")
        self.geometry("420x330")
        self.resizable(False, False)
        self.engine = Engine()

        pad = {"padx": 14, "pady": 6}
        ttk.Label(self, text="Epic Games için Xbox / PS Kol Köprüsü",
                  font=("Segoe UI", 12, "bold")).pack(pady=(14, 4))

        box = ttk.LabelFrame(self, text="Mod")
        box.pack(fill="x", **pad)
        self.mode_var = tk.StringVar(value=MODE_XBOX)
        ttk.Radiobutton(box, text="Xbox Emülasyonu (önerilen)",
                        variable=self.mode_var, value=MODE_XBOX).pack(anchor="w", padx=8, pady=2)
        ttk.Radiobutton(box, text="Klavye + Fare",
                        variable=self.mode_var, value=MODE_KBM).pack(anchor="w", padx=8, pady=2)

        sl = ttk.Frame(self)
        sl.pack(fill="x", **pad)
        ttk.Label(sl, text="Ölü bölge:").grid(row=0, column=0, sticky="w")
        self.dz = tk.DoubleVar(value=0.12)
        ttk.Scale(sl, from_=0.0, to=0.4, variable=self.dz, length=230,
                  command=lambda v: setattr(self.engine, "deadzone", float(v))).grid(row=0, column=1, padx=8)
        ttk.Label(sl, text="Fare hızı:").grid(row=1, column=0, sticky="w")
        self.ms = tk.DoubleVar(value=18.0)
        ttk.Scale(sl, from_=4, to=50, variable=self.ms, length=230,
                  command=lambda v: setattr(self.engine, "mouse_speed", float(v))).grid(row=1, column=1, padx=8)

        self.btn = ttk.Button(self, text="Başlat", command=self.toggle)
        self.btn.pack(pady=8)
        self.status = ttk.Label(self, text="Durduruldu", wraplength=380, foreground="#444")
        self.status.pack(**pad)

        self.after(300, self.refresh)
        self.protocol("WM_DELETE_WINDOW", self.on_close)

    def toggle(self):
        running = self.engine._thread and self.engine._thread.is_alive()
        if running:
            self.engine.stop()
            self.btn.config(text="Başlat")
        else:
            self.engine.mode = self.mode_var.get()
            self.engine.start()
            self.btn.config(text="Durdur")

    def refresh(self):
        self.status.config(text=self.engine.status)
        self.after(300, self.refresh)

    def on_close(self):
        self.engine.stop()
        self.destroy()


if __name__ == "__main__":
    App().mainloop()
