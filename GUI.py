import tkinter as tk
from tkinter import messagebox
from PIL import Image, ImageTk
import requests
from io import BytesIO
import threading
import math
import time
from pyfirmata import Arduino, PWM

# --- КОНФИГУРАЦИЯ ---
ARDUINO_PORT = "COM3"  # Поменяй на свой порт
THEME_COLOR = "#00f0ff"  # Кибер-циан
BG_COLOR = "#050510"     # Глубокий темный
FONT_MAIN = ("Consolas", 10)
FONT_HEADER = ("Verdana", 14, "bold")

class CyberLEDController:
    def __init__(self, root):
        self.root = root
        self.root.title("CYBER-LINK // LED CONTROL")
        self.root.geometry("400x550")
        self.root.configure(bg=BG_COLOR)
        self.root.resizable(False, False)
        
        # Состояние анимации
        self.angle = 0
        self.radar_running = True
        self.pulses = [] # Список для хранения радиусов импульсов [r1, r2, r3...]

        # Подключение Arduino (Безопасное)
        self.board = None
        try:
            print(f"Попытка подключения к {ARDUINO_PORT}...")
            self.board = Arduino(ARDUINO_PORT)
            
            # Настройка пинов (PWM)
            self.board.digital[3].mode = PWM
            self.board.digital[5].mode = PWM
            print("Arduino подключено успешно.")
        except Exception as e:
            print(f"Ошибка Arduino: {e}")
            print("Запуск в режиме СИМУЛЯЦИИ (без железа).")

        self.setup_ui()
        self.animate_radar()

    def setup_ui(self):
        # 1. Заголовок
        header_frame = tk.Frame(self.root, bg=BG_COLOR)
        header_frame.pack(pady=10)
        
        tk.Label(header_frame, text="SYSTEM ONLINE", font=FONT_HEADER, 
                 fg=THEME_COLOR, bg=BG_COLOR).pack()
        
        # 2. Область визуализации (Canvas)
        self.canvas = tk.Canvas(self.root, width=200, height=200, 
                                bg="black", highlightthickness=2, highlightbackground=THEME_COLOR)
        self.canvas.pack(pady=10)

        # Загрузка картинки из интернета
        self.load_web_image("https://cdn-icons-png.flaticon.com/512/2628/2628734.png") 

        # 3. Управление (Слайдеры и вводы)
        ctrl_frame = tk.Frame(self.root, bg=BG_COLOR)
        ctrl_frame.pack(pady=10, fill="x", padx=20)

        # Время задержки
        tk.Label(ctrl_frame, text="Задержка (SEC):", font=FONT_MAIN, fg="white", bg=BG_COLOR).grid(row=0, column=0, sticky="w")
        self.entry_time = tk.Entry(ctrl_frame, bg="#1a1a2a", fg=THEME_COLOR, insertbackground="white", width=10)
        self.entry_time.insert(0, "1.0")
        self.entry_time.grid(row=0, column=1, pady=5)

        # Яркость
        tk.Label(ctrl_frame, text="Яркость (%):", font=FONT_MAIN, fg="white", bg=BG_COLOR).grid(row=1, column=0, sticky="w")
        self.scale_bright = tk.Scale(ctrl_frame, from_=0, to=100, orient=tk.HORIZONTAL, 
                                     bg=BG_COLOR, fg=THEME_COLOR, highlightthickness=0, troughcolor="#333", length=150)
        self.scale_bright.set(100)
        self.scale_bright.grid(row=1, column=1, pady=5)

        # 4. Кнопки действий
        btn_frame = tk.Frame(self.root, bg=BG_COLOR)
        btn_frame.pack(pady=20)

        self.btn_blue = self.create_cyber_btn(btn_frame, "ВКЛ", "#2980b9", lambda: self.run_led_thread(3, self.btn_blue))
        self.btn_blue.grid(row=0, column=0, padx=10)

        self.btn_red = self.create_cyber_btn(btn_frame, "ВЫКЛ", "#c0392b", lambda: self.run_led_thread(5, self.btn_red))
        self.btn_red.grid(row=0, column=1, padx=10)
        
        # Кнопка About
        tk.Button(self.root, text="[ Инфо ]", font=("Consolas", 8), 
                  bg=BG_COLOR, fg="gray", relief="flat", command=self.show_about).pack(side="bottom", pady=10)

    def create_cyber_btn(self, parent, text, color, cmd):
        return tk.Button(parent, text=text, font=("Impact", 12), bg=color, fg="white", 
                         activebackground="white", activeforeground=color, width=14, command=cmd)

    def load_web_image(self, url):
        """Загружает картинку из интернета, если не вышло - рисует заглушку"""
        try:
            response = requests.get(url, timeout=3)
            img_data = response.content
            pil_image = Image.open(BytesIO(img_data))
            pil_image = pil_image.resize((100, 100), Image.LANCZOS)
            self.tk_image = ImageTk.PhotoImage(pil_image)
            self.canvas.create_image(100, 100, image=self.tk_image, tags="bg_img")
        except Exception as e:
            print(f"Не удалось загрузить картинку: {e}")
            self.canvas.create_text(100, 100, text="NO DATA", fill="red", font=("Arial", 14, "bold"))

    def animate_radar(self):
        """Рисует вращающуюся линию (сканер) И расходящиеся импульсы"""
        if not self.radar_running:
            return

        cx, cy = 100, 100 # Центр
        max_radius = 95   # Максимальный радиус круга
        
        # --- 1. ЛОГИКА ИМПУЛЬСОВ (КРУГИ) ---
        self.canvas.delete("pulse_circle") # Удаляем старые круги
        
        # Добавляем новый импульс каждые ~20 кадров (когда угол проходит через 0)
        if self.angle % 120 == 0:  # Частота появления новых кругов
            self.pulses.append(10) # Начальный радиус

        # Обновляем и рисуем каждый импульс
        new_pulses = []
        for r in self.pulses:
            if r < max_radius:
                # Рисуем круг (овал)
                # Делаем цвет темнее по мере расширения (простая имитация)
                outline_color = THEME_COLOR if r < 50 else "#005f6b" 
                
                self.canvas.create_oval(cx-r, cy-r, cx+r, cy+r, 
                                        outline=outline_color, width=2, tags="pulse_circle")
                new_pulses.append(r + 2) # Скорость расширения (+2 пикселя)
        
        self.pulses = new_pulses

        # --- 2. ЛОГИКА ЛУЧА (СКАНЕР) ---
        radius_line = 90
        angle_rad = math.radians(self.angle)
        x_end = cx + radius_line * math.cos(angle_rad)
        y_end = cy + radius_line * math.sin(angle_rad)

        self.canvas.delete("radar_line")
        self.canvas.create_line(cx, cy, x_end, y_end, fill=THEME_COLOR, width=2, tags="radar_line")
        
        # Обновляем угол
        self.angle = (self.angle + 5) % 360
        
        # Перезапуск
        self.root.after(50, self.animate_radar)

    def run_led_thread(self, pin, btn_widget):
        t = threading.Thread(target=self.led_logic, args=(pin, btn_widget))
        t.start()

    def led_logic(self, pin, btn_widget):
        try:
            delay = float(self.entry_time.get())
            brightness = self.scale_bright.get() / 100.0
        except ValueError:
            messagebox.showerror("Ошибка", "Введите корректное число для времени!")
            return

        original_text = btn_widget.cget("text")
        btn_widget.config(state=tk.DISABLED, text="BUSY...", bg="#333")

        print(f"LED Pin {pin} ON. Brightness: {brightness}")
        
        if self.board:
            self.board.digital[pin].write(brightness)
        
        time.sleep(delay)
        
        if self.board:
            self.board.digital[pin].write(0)

        print(f"LED Pin {pin} OFF")
        btn_widget.config(state=tk.NORMAL, text=original_text, bg="#2980b9" if pin==3 else "#c0392b")

    def show_about(self):
        messagebox.showinfo("INFO", "CYBER LED CONTROLLER v2.1\nWith Radar Pulse\n2026")

if __name__ == "__main__":
    root = tk.Tk()
    app = CyberLEDController(root)
    root.mainloop()