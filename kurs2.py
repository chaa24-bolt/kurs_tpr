# fuel_calibration_vehicle_types.py
# Калибровка расхода топлива транспорта с учетом типа автомобиля.
#
# Исправления по сравнению с предыдущей версией:
# 1) MAPE считается корректно: как СРЕДНЯЯ процентная ошибка, а не сумма процентов.
# 2) Прогноз пересчитывается по введенным значениям и выбранному типу автомобиля.
# 3) Добавлены типы транспорта: Газель, Средний грузовик, Тяжелый грузовик.
# 4) Для каждого типа транспорта заданы допустимые диапазоны скорости, загрузки,
#    холостого хода и фактического расхода.
# 5) Расчет модели выполняется отдельно для выбранного типа автомобиля.
#
# Запуск:
#   python fuel_calibration_vehicle_types.py
#
# Используются только стандартные библиотеки Python: tkinter, csv, math.

import csv
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from math import sqrt, log10


# -------------------- Типы транспорта и допустимые диапазоны --------------------
# Диапазоны заданы как практические ограничения для учебной модели.
# Они нужны, чтобы пользователь не вводил физически бессмысленные значения.

VEHICLE_RULES = {
    "Газель": {
        "speed": (20, 110),       # км/ч
        "load": (0, 1500),        # кг
        "idle": (0, 45),          # мин/100 км
        "fuel": (7, 25),          # л/100 км
        "note": "Легкий коммерческий автомобиль. Используется для малотоннажных перевозок."
    },
    "Средний грузовик": {
        "speed": (20, 100),
        "load": (0, 5000),
        "idle": (0, 60),
        "fuel": (12, 40),
        "note": "Среднетоннажный автомобиль. Используется для городских и межгородских перевозок."
    },
    "Тяжелый грузовик": {
        "speed": (20, 95),
        "load": (0, 20000),
        "idle": (0, 75),
        "fuel": (20, 65),
        "note": "Крупнотоннажный автомобиль. Используется для перевозки тяжелых грузов."
    },
}


# -------------------- Исходные данные --------------------
# Формат строки:
# [тип транспорта, средняя скорость, загрузка, холостой ход, фактический расход]
#
# Расход задан в л/100 км.
# Данные используются как демонстрационный набор для калибровки модели.

INITIAL_DATA = [
    ["Газель", 35, 120, 18, 10.9],
    ["Газель", 42, 180, 15, 10.7],
    ["Газель", 50, 220, 10, 10.4],
    ["Газель", 58, 260, 8, 10.3],
    ["Газель", 65, 300, 7, 10.4],
    ["Газель", 72, 350, 6, 10.6],
    ["Газель", 80, 600, 8, 11.6],
    ["Газель", 88, 900, 10, 12.9],
    ["Газель", 45, 500, 14, 11.5],
    ["Газель", 55, 750, 11, 11.8],
    ["Газель", 62, 1000, 9, 12.4],
    ["Газель", 70, 1250, 7, 13.1],
    ["Газель", 78, 1400, 6, 13.6],
    ["Газель", 85, 1500, 5, 14.1],

    ["Средний грузовик", 30, 500, 25, 18.8],
    ["Средний грузовик", 40, 800, 22, 18.8],
    ["Средний грузовик", 50, 1200, 16, 19.0],
    ["Средний грузовик", 58, 1500, 12, 19.4],
    ["Средний грузовик", 65, 2000, 10, 20.3],
    ["Средний грузовик", 72, 2500, 9, 21.5],
    ["Средний грузовик", 80, 3000, 8, 22.8],
    ["Средний грузовик", 88, 3500, 7, 24.2],
    ["Средний грузовик", 45, 4000, 18, 25.1],
    ["Средний грузовик", 55, 4500, 14, 25.8],
    ["Средний грузовик", 62, 4800, 12, 26.3],
    ["Средний грузовик", 70, 5000, 10, 26.7],

    ["Тяжелый грузовик", 28, 2000, 35, 29.6],
    ["Тяжелый грузовик", 38, 4000, 30, 30.4],
    ["Тяжелый грузовик", 48, 6000, 24, 31.3],
    ["Тяжелый грузовик", 58, 8000, 18, 32.5],
    ["Тяжелый грузовик", 65, 10000, 16, 34.3],
    ["Тяжелый грузовик", 72, 12000, 14, 36.1],
    ["Тяжелый грузовик", 80, 14000, 12, 38.1],
    ["Тяжелый грузовик", 88, 16000, 10, 40.3],
    ["Тяжелый грузовик", 45, 18000, 22, 42.1],
    ["Тяжелый грузовик", 55, 20000, 18, 43.4],
    ["Тяжелый грузовик", 62, 15000, 15, 38.6],
    ["Тяжелый грузовик", 70, 10000, 13, 34.2],
]


# -------------------- Математическая модель --------------------
# Нелинейная модель расхода:
#
# y = w0 + w1*x1 + w2*x1^2 + w3*x2 + w4*x3,
#
# где:
# y  — расход топлива, л/100 км;
# x1 — нормированная средняя скорость;
# x2 — нормированная загрузка;
# x3 — нормированное время холостого хода.
#
# Нелинейность задается через x1^2.
#
# Целевая функция:
#
# J(w) = (1/n) * sum((y_model - y_fact)^2)
#
# Градиент:
#
# grad = (2/n) * X^T * (Xw - y)
#
# Обновление:
#
# w_new = w_old - alpha * grad


def normalize_columns(rows):
    """Возвращает средние значения и стандартные отклонения по столбцам."""
    cols = list(zip(*rows))
    means = [sum(col) / len(col) for col in cols]
    stds = []

    for col, mean in zip(cols, means):
        variance = sum((value - mean) ** 2 for value in col) / len(col)
        stds.append(sqrt(variance) or 1.0)

    return means, stds


def make_matrix(raw_rows, means=None, stds=None):
    """Формирует матрицу признаков для нелинейной модели."""
    if means is None or stds is None:
        means, stds = normalize_columns(raw_rows)

    X = []

    for speed, load, idle in raw_rows:
        x1 = (speed - means[0]) / stds[0]
        x2 = (load - means[1]) / stds[1]
        x3 = (idle - means[2]) / stds[2]

        X.append([
            1.0,        # w0
            x1,         # w1*x1
            x1 * x1,    # w2*x1^2
            x2,         # w3*x2
            x3          # w4*x3
        ])

    return X, means, stds


def gradient_descent(X, y, learning_rate=0.03, epochs=5000):
    """Калибрует коэффициенты модели методом градиентного спуска."""
    n = len(X)
    m = len(X[0])
    weights = [0.0] * m
    history = []

    for _ in range(epochs):
        predictions = [
            sum(weights[j] * X[i][j] for j in range(m))
            for i in range(n)
        ]

        errors = [predictions[i] - y[i] for i in range(n)]
        loss = sum(error * error for error in errors) / n
        history.append(loss)

        gradient = []
        for j in range(m):
            grad_j = (2 / n) * sum(errors[i] * X[i][j] for i in range(n))
            gradient.append(grad_j)

        for j in range(m):
            weights[j] -= learning_rate * gradient[j]

        if sqrt(sum(g * g for g in gradient)) < 1e-8:
            break

    return weights, history


def predict_values(X, weights):
    """Считает расчетные значения расхода."""
    return [
        sum(weights[j] * row[j] for j in range(len(weights)))
        for row in X
    ]


def calc_metrics(y_fact, y_model):
    """Считает метрики качества модели."""
    n = len(y_fact)
    errors = [y_model[i] - y_fact[i] for i in range(n)]

    rmse = sqrt(sum(error * error for error in errors) / n)
    mae = sum(abs(error) for error in errors) / n

    # Исправленная формула MAPE:
    # это средняя процентная ошибка, поэтому сумму относительных ошибок делим на n.
    mape = sum(abs(errors[i] / y_fact[i]) for i in range(n)) * 100 / n

    return rmse, mae, mape


def decision_text(mape):
    """Интерпретация результата для лица, принимающего решение."""
    if mape <= 8:
        return "Решение: модель можно использовать для планирования расхода топлива."
    if mape <= 15:
        return "Решение: модель допустима, но желательно расширить набор наблюдений."
    return "Решение: модель недостаточно точна, требуется пересбор или уточнение данных."


# -------------------- Графический интерфейс --------------------

class FuelCalibrationApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Калибровка расхода топлива по типу транспорта")
        self.root.geometry("1240x800")
        self.root.minsize(1120, 720)
        self.root.configure(bg="#151515")

        self.data = [row[:] for row in INITIAL_DATA]

        self.weights = None
        self.means = None
        self.stds = None
        self.model_values = None
        self.history = None
        self.metrics = None
        self.model_vehicle = None

        self.bg = "#151515"
        self.panel = "#202020"
        self.panel2 = "#2a2a2a"
        self.text = "#f2f2f2"
        self.muted = "#bcbcbc"
        self.blue = "#3d7cff"
        self.green = "#4bd37b"
        self.orange = "#ffbd4a"
        self.red = "#ff5f57"

        self.font = ("Segoe UI", 10)
        self.title_font = ("Segoe UI", 13, "bold")

        self.setup_style()
        self.build_ui()
        self.refresh_table()
        self.update_vehicle_hint()
        self.draw_empty_graphs()

    def setup_style(self):
        style = ttk.Style()
        style.theme_use("clam")

        style.configure("TFrame", background=self.bg)
        style.configure("TLabel", background=self.bg, foreground=self.text, font=self.font)
        style.configure("Title.TLabel", background=self.bg, foreground="#ffffff", font=self.title_font)

        style.configure(
            "TButton",
            background="#2d6cdf",
            foreground="#ffffff",
            padding=7,
            font=("Segoe UI", 10, "bold")
        )
        style.map("TButton", background=[("active", self.blue)])

        style.configure(
            "Treeview",
            background=self.panel,
            foreground=self.text,
            fieldbackground=self.panel,
            rowheight=25,
            font=self.font
        )
        style.configure(
            "Treeview.Heading",
            background=self.panel2,
            foreground="#ffffff",
            font=("Segoe UI", 10, "bold")
        )

        style.configure(
            "TCombobox",
            fieldbackground=self.panel,
            background=self.panel,
            foreground=self.text,
            arrowcolor=self.text,
            font=self.font
        )

    def build_ui(self):
        container = ttk.Frame(self.root)
        container.pack(fill="both", expand=True)

        self.main_canvas = tk.Canvas(container, bg=self.bg, highlightthickness=0, borderwidth=0)
        self.scrollbar = ttk.Scrollbar(container, orient="vertical", command=self.main_canvas.yview)
        self.main_canvas.configure(yscrollcommand=self.scrollbar.set)

        self.scrollbar.pack(side="right", fill="y")
        self.main_canvas.pack(side="left", fill="both", expand=True)

        self.scrollable_frame = ttk.Frame(self.main_canvas)
        self.scroll_window = self.main_canvas.create_window((0, 0), window=self.scrollable_frame, anchor="nw")

        self.scrollable_frame.bind(
            "<Configure>",
            lambda event: self.main_canvas.configure(scrollregion=self.main_canvas.bbox("all"))
        )
        self.main_canvas.bind(
            "<Configure>",
            lambda event: self.main_canvas.itemconfigure(self.scroll_window, width=event.width)
        )

        self.root.bind_all("<MouseWheel>", self.on_mousewheel)
        self.root.bind_all("<Button-4>", self.on_mousewheel_linux)
        self.root.bind_all("<Button-5>", self.on_mousewheel_linux)

        main = ttk.Frame(self.scrollable_frame)
        main.pack(fill="both", expand=True, padx=14, pady=14)

        left = ttk.Frame(main)
        left.pack(side="left", fill="y", padx=(0, 14))

        right = ttk.Frame(main)
        right.pack(side="right", fill="both", expand=True)

        self.build_left_panel(left)
        self.build_right_panel(right)

    def on_mousewheel(self, event):
        self.main_canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")

    def on_mousewheel_linux(self, event):
        if event.num == 4:
            self.main_canvas.yview_scroll(-3, "units")
        elif event.num == 5:
            self.main_canvas.yview_scroll(3, "units")

    def build_left_panel(self, parent):
        ttk.Label(parent, text="Данные по типу транспорта", style="Title.TLabel").pack(anchor="w", pady=(0, 8))

        ttk.Label(parent, text="Тип автомобиля").pack(anchor="w")
        self.vehicle_var = tk.StringVar(value="Газель")
        self.vehicle_combo = ttk.Combobox(
            parent,
            textvariable=self.vehicle_var,
            values=list(VEHICLE_RULES.keys()),
            state="readonly",
            width=30
        )
        self.vehicle_combo.pack(fill="x", ipady=3, pady=(2, 6))
        self.vehicle_combo.bind("<<ComboboxSelected>>", self.on_vehicle_change)

        self.vehicle_hint = tk.Label(
            parent,
            text="",
            bg=self.panel,
            fg=self.text,
            font=("Segoe UI", 9),
            justify="left",
            anchor="w",
            padx=10,
            pady=8,
            wraplength=400
        )
        self.vehicle_hint.pack(fill="x", pady=(0, 8))

        table_frame = ttk.Frame(parent)
        table_frame.pack(fill="x")

        columns = ("vehicle", "speed", "load", "idle", "fuel")
        self.table = ttk.Treeview(table_frame, columns=columns, show="headings", height=14, selectmode="extended")

        headings = ["Тип", "Скорость", "Загрузка", "Холостой ход", "Расход"]
        widths = [126, 82, 82, 100, 82]

        for col, title, width in zip(columns, headings, widths):
            self.table.heading(col, text=title)
            self.table.column(col, width=width, anchor="center")

        scrollbar = ttk.Scrollbar(table_frame, orient="vertical", command=self.table.yview)
        self.table.configure(yscrollcommand=scrollbar.set)

        self.table.pack(side="left", fill="y")
        scrollbar.pack(side="right", fill="y")

        self.table.bind("<<TreeviewSelect>>", self.load_selected_to_inputs)
        self.table.bind("<Double-1>", self.load_selected_to_inputs)

        ttk.Label(parent, text="Добавление или изменение строки", style="Title.TLabel").pack(anchor="w", pady=(14, 6))

        self.speed_var = tk.StringVar()
        self.load_var = tk.StringVar()
        self.idle_var = tk.StringVar()
        self.fuel_var = tk.StringVar()

        self.add_entry(parent, "Средняя скорость, км/ч", self.speed_var)
        self.add_entry(parent, "Загрузка, кг", self.load_var)
        self.add_entry(parent, "Холостой ход, мин/100 км", self.idle_var)
        self.add_entry(parent, "Фактический расход, л/100 км", self.fuel_var)

        row1 = ttk.Frame(parent)
        row1.pack(fill="x", pady=(9, 3))
        ttk.Button(row1, text="Добавить", command=self.add_row).pack(side="left", fill="x", expand=True, padx=(0, 3))
        ttk.Button(row1, text="Изменить", command=self.update_selected_row).pack(side="left", fill="x", expand=True, padx=(3, 0))

        row2 = ttk.Frame(parent)
        row2.pack(fill="x", pady=3)
        ttk.Button(row2, text="Удалить", command=self.delete_selected_rows).pack(side="left", fill="x", expand=True, padx=(0, 3))
        ttk.Button(row2, text="Очистить ввод", command=self.clear_inputs).pack(side="left", fill="x", expand=True, padx=(3, 0))

        row3 = ttk.Frame(parent)
        row3.pack(fill="x", pady=3)
        ttk.Button(row3, text="Очистить таблицу", command=self.clear_table).pack(side="left", fill="x", expand=True, padx=(0, 3))
        ttk.Button(row3, text="Исходные данные", command=self.restore_initial_data).pack(side="left", fill="x", expand=True, padx=(3, 0))

        row4 = ttk.Frame(parent)
        row4.pack(fill="x", pady=3)
        ttk.Button(row4, text="Импорт CSV", command=self.import_csv).pack(side="left", fill="x", expand=True, padx=(0, 3))
        ttk.Button(row4, text="Сохранить CSV", command=self.save_csv).pack(side="left", fill="x", expand=True, padx=(3, 0))

    def build_right_panel(self, parent):
        ttk.Label(parent, text="Расчет, прогноз и графики", style="Title.TLabel").pack(anchor="w", pady=(0, 8))

        top = ttk.Frame(parent)
        top.pack(fill="x", pady=(0, 10))

        buttons = ttk.Frame(top)
        buttons.pack(side="left", fill="y", padx=(0, 14))

        ttk.Button(buttons, text="1. Рассчитать модель", command=self.fit_model).pack(fill="x", pady=(0, 6))
        ttk.Button(buttons, text="Сбросить графики", command=self.draw_empty_graphs).pack(fill="x", pady=6)

        forecast = ttk.Frame(top)
        forecast.pack(side="left", fill="x", expand=True)

        ttk.Label(forecast, text="Прогноз расхода по новым условиям", style="Title.TLabel").pack(anchor="w", pady=(0, 5))

        form = ttk.Frame(forecast)
        form.pack(fill="x")

        self.pred_speed_var = tk.StringVar(value="70")
        self.pred_load_var = tk.StringVar(value="500")
        self.pred_idle_var = tk.StringVar(value="8")

        self.add_small_entry(form, "Скорость, км/ч", self.pred_speed_var, 0)
        self.add_small_entry(form, "Загрузка, кг", self.pred_load_var, 1)
        self.add_small_entry(form, "Холостой ход", self.pred_idle_var, 2)

        ttk.Button(forecast, text="2. Рассчитать прогноз", command=self.forecast_one).pack(anchor="w", pady=(8, 6))

        self.forecast_label = tk.Label(
            forecast,
            text="Прогноз появится после расчета модели.",
            bg=self.panel,
            fg="#ffffff",
            font=("Segoe UI", 12, "bold"),
            anchor="w",
            justify="left",
            padx=12,
            pady=10,
            wraplength=640
        )
        self.forecast_label.pack(fill="x", pady=(0, 4))

        self.forecast_note = tk.Label(
            forecast,
            text="Прогноз строится только для выбранного типа автомобиля и проверяется по допустимым диапазонам.",
            bg=self.bg,
            fg=self.muted,
            font=("Segoe UI", 9),
            anchor="w",
            justify="left",
            wraplength=640
        )
        self.forecast_note.pack(fill="x")

        self.info = tk.Text(
            parent,
            height=8,
            bg=self.panel,
            fg=self.text,
            insertbackground=self.text,
            relief="flat",
            font=self.font,
            wrap="word"
        )
        self.info.pack(fill="x", pady=(0, 10))

        self.set_info(
            "Выберите тип автомобиля, проверьте данные и нажмите «Рассчитать модель».\n"
            "Модель обучается только на наблюдениях выбранного типа транспорта.\n"
            "После расчета будут показаны метрики точности, график «факт — модель» и график сходимости ошибки."
        )

        self.graph_fact = tk.Canvas(parent, height=285, bg=self.panel, highlightthickness=0)
        self.graph_fact.pack(fill="both", expand=True, pady=(0, 10))

        self.graph_loss = tk.Canvas(parent, height=285, bg=self.panel, highlightthickness=0)
        self.graph_loss.pack(fill="x")

    def add_entry(self, parent, label_text, variable):
        ttk.Label(parent, text=label_text).pack(anchor="w", pady=(4, 1))
        entry = tk.Entry(parent, textvariable=variable, bg=self.panel, fg=self.text,
                         insertbackground=self.text, relief="flat", font=self.font)
        entry.pack(fill="x", ipady=4)
        return entry

    def add_small_entry(self, parent, label_text, variable, column):
        frame = ttk.Frame(parent)
        frame.grid(row=0, column=column, sticky="ew", padx=(0, 8))
        parent.columnconfigure(column, weight=1)

        ttk.Label(frame, text=label_text).pack(anchor="w")
        entry = tk.Entry(frame, textvariable=variable, bg=self.panel, fg=self.text,
                         insertbackground=self.text, relief="flat", font=self.font)
        entry.pack(fill="x", ipady=4)

    # -------------------- Работа с типом автомобиля --------------------

    def on_vehicle_change(self, event=None):
        self.update_vehicle_hint()
        self.reset_model()
        self.set_info(
            f"Выбран тип автомобиля: {self.vehicle_var.get()}.\n"
            "Для расчета будут использованы только строки этого типа."
        )

    def update_vehicle_hint(self):
        vehicle = self.vehicle_var.get()
        rules = VEHICLE_RULES[vehicle]

        self.vehicle_hint.config(
            text=(
                f"{rules['note']}\n"
                f"Допустимо: скорость {rules['speed'][0]}–{rules['speed'][1]} км/ч; "
                f"загрузка {rules['load'][0]}–{rules['load'][1]} кг; "
                f"холостой ход {rules['idle'][0]}–{rules['idle'][1]} мин/100 км; "
                f"расход {rules['fuel'][0]}–{rules['fuel'][1]} л/100 км."
            )
        )

    def get_rows_for_vehicle(self, vehicle):
        return [row for row in self.data if row[0] == vehicle]

    # -------------------- Работа с таблицей --------------------

    def parse_float(self, value):
        return float(value.strip().replace(",", "."))

    def validate_values(self, vehicle, speed, load, idle, fuel=None, check_fuel=True):
        rules = VEHICLE_RULES[vehicle]

        checks = [
            ("Скорость", speed, rules["speed"], "км/ч"),
            ("Загрузка", load, rules["load"], "кг"),
            ("Холостой ход", idle, rules["idle"], "мин/100 км"),
        ]

        if check_fuel:
            checks.append(("Расход", fuel, rules["fuel"], "л/100 км"))

        for name, value, bounds, unit in checks:
            min_v, max_v = bounds
            if value < min_v or value > max_v:
                messagebox.showerror(
                    "Недопустимое значение",
                    f"{name} для типа «{vehicle}» должна быть в диапазоне "
                    f"{min_v}–{max_v} {unit}.\n"
                    f"Введено: {value:g}."
                )
                return False

        return True

    def read_input_row(self):
        vehicle = self.vehicle_var.get()

        try:
            speed = self.parse_float(self.speed_var.get())
            load = self.parse_float(self.load_var.get())
            idle = self.parse_float(self.idle_var.get())
            fuel = self.parse_float(self.fuel_var.get())
        except ValueError:
            messagebox.showerror("Ошибка ввода", "Все значения должны быть числами.")
            return None

        if not self.validate_values(vehicle, speed, load, idle, fuel, check_fuel=True):
            return None

        return [vehicle, speed, load, idle, fuel]

    def add_row(self):
        row = self.read_input_row()
        if row is None:
            return

        self.data.append(row)
        self.refresh_table()
        self.reset_model()
        self.set_info("Строка добавлена. Для обновления результатов нажмите «Рассчитать модель».")

    def update_selected_row(self):
        selected = self.table.selection()

        if len(selected) != 1:
            messagebox.showwarning("Выбор строки", "Выберите ровно одну строку для изменения.")
            return

        row = self.read_input_row()
        if row is None:
            return

        index = self.table.index(selected[0])
        self.data[index] = row
        self.refresh_table()
        self.reset_model()
        self.set_info("Строка изменена. Для обновления результатов нажмите «Рассчитать модель».")

    def delete_selected_rows(self):
        selected = self.table.selection()

        if not selected:
            messagebox.showwarning("Выбор строки", "Выберите одну или несколько строк для удаления.")
            return

        indexes = sorted([self.table.index(item) for item in selected], reverse=True)

        for index in indexes:
            del self.data[index]

        self.refresh_table()
        self.reset_model()
        self.set_info("Выбранные строки удалены. Для обновления результатов нажмите «Рассчитать модель».")

    def clear_table(self):
        if messagebox.askyesno("Очистка таблицы", "Удалить все строки из таблицы?"):
            self.data.clear()
            self.refresh_table()
            self.reset_model()
            self.set_info("Таблица очищена. Можно добавить собственные данные вручную или через CSV.")

    def restore_initial_data(self):
        self.data = [row[:] for row in INITIAL_DATA]
        self.refresh_table()
        self.reset_model()
        self.set_info("Исходные данные восстановлены.")

    def clear_inputs(self):
        self.speed_var.set("")
        self.load_var.set("")
        self.idle_var.set("")
        self.fuel_var.set("")

    def load_selected_to_inputs(self, event=None):
        selected = self.table.selection()

        if len(selected) != 1:
            return

        index = self.table.index(selected[0])
        row = self.data[index]

        self.vehicle_var.set(row[0])
        self.update_vehicle_hint()

        self.speed_var.set(self.format_number(row[1]))
        self.load_var.set(self.format_number(row[2]))
        self.idle_var.set(self.format_number(row[3]))
        self.fuel_var.set(self.format_number(row[4]))

    def refresh_table(self):
        self.table.delete(*self.table.get_children())

        for row in self.data:
            self.table.insert(
                "",
                "end",
                values=(
                    row[0],
                    self.format_number(row[1]),
                    self.format_number(row[2]),
                    self.format_number(row[3]),
                    self.format_number(row[4]),
                )
            )

    def format_number(self, value):
        return f"{value:.2f}".rstrip("0").rstrip(".")

    # -------------------- CSV --------------------

    def import_csv(self):
        path = filedialog.askopenfilename(
            title="Выберите CSV-файл",
            filetypes=[("CSV files", "*.csv"), ("All files", "*.*")]
        )

        if not path:
            return

        imported = []

        try:
            with open(path, "r", encoding="utf-8-sig", newline="") as file:
                reader = csv.reader(file)

                for row in reader:
                    if not row:
                        continue

                    # Формат 1: vehicle,speed,load,idle,fuel
                    # Формат 2: speed,load,idle,fuel — тогда тип берется из выпадающего списка.
                    first = row[0].strip().lower()

                    if first in ("vehicle", "тип", "тип автомобиля", "speed", "скорость"):
                        continue

                    if len(row) >= 5 and row[0].strip() in VEHICLE_RULES:
                        vehicle = row[0].strip()
                        speed = self.parse_float(row[1])
                        load = self.parse_float(row[2])
                        idle = self.parse_float(row[3])
                        fuel = self.parse_float(row[4])
                    elif len(row) >= 4:
                        vehicle = self.vehicle_var.get()
                        speed = self.parse_float(row[0])
                        load = self.parse_float(row[1])
                        idle = self.parse_float(row[2])
                        fuel = self.parse_float(row[3])
                    else:
                        continue

                    if self.validate_values(vehicle, speed, load, idle, fuel, check_fuel=True):
                        imported.append([vehicle, speed, load, idle, fuel])

        except Exception as exc:
            messagebox.showerror("Ошибка импорта", f"Не удалось прочитать CSV-файл:\n{exc}")
            return

        if not imported:
            messagebox.showwarning(
                "Нет данных",
                "В файле не найдены подходящие строки.\n"
                "Формат CSV: тип, скорость, загрузка, холостой ход, расход."
            )
            return

        self.data = imported
        self.refresh_table()
        self.reset_model()
        self.set_info(f"Импортировано строк: {len(imported)}. Можно рассчитать модель.")

    def save_csv(self):
        if not self.data:
            messagebox.showwarning("Нет данных", "Сначала добавьте данные в таблицу.")
            return

        path = filedialog.asksaveasfilename(
            title="Сохранить CSV",
            defaultextension=".csv",
            filetypes=[("CSV files", "*.csv"), ("All files", "*.*")]
        )

        if not path:
            return

        try:
            with open(path, "w", encoding="utf-8-sig", newline="") as file:
                writer = csv.writer(file)
                writer.writerow(["vehicle", "speed", "load", "idle", "fuel"])
                writer.writerows(self.data)

        except Exception as exc:
            messagebox.showerror("Ошибка сохранения", f"Не удалось сохранить CSV-файл:\n{exc}")
            return

        self.set_info(f"Данные сохранены в файл:\n{path}")

    # -------------------- Расчет и прогноз --------------------

    def reset_model(self):
        self.weights = None
        self.means = None
        self.stds = None
        self.model_values = None
        self.history = None
        self.metrics = None
        self.model_vehicle = None
        self.forecast_label.config(text="Прогноз появится после расчета модели.")
        self.draw_empty_graphs()

    def fit_model(self):
        vehicle = self.vehicle_var.get()
        rows = self.get_rows_for_vehicle(vehicle)

        if len(rows) < 5:
            messagebox.showerror(
                "Недостаточно данных",
                f"Для калибровки типа «{vehicle}» нужно минимум 5 строк."
            )
            return

        raw_x = [row[1:4] for row in rows]
        y_fact = [row[4] for row in rows]

        X, self.means, self.stds = make_matrix(raw_x)
        self.weights, self.history = gradient_descent(X, y_fact)
        self.model_values = predict_values(X, self.weights)

        rmse, mae, mape = calc_metrics(y_fact, self.model_values)
        self.metrics = (rmse, mae, mape)
        self.model_vehicle = vehicle

        self.set_info(
            f"Модель откалибрована для типа: {vehicle}.\n"
            f"Количество наблюдений: {len(rows)}.\n"
            f"RMSE = {rmse:.3f} л/100 км; MAE = {mae:.3f} л/100 км; MAPE = {mape:.2f}%.\n"
            f"Коэффициенты модели: {[round(value, 4) for value in self.weights]}.\n"
            f"{decision_text(mape)}"
        )

        self.draw_result_graphs(rows)

    def forecast_one(self):
        vehicle = self.vehicle_var.get()

        if self.weights is None or self.model_vehicle != vehicle:
            messagebox.showwarning(
                "Модель не рассчитана",
                f"Сначала рассчитайте модель для типа «{vehicle}»."
            )
            return

        try:
            speed = self.parse_float(self.pred_speed_var.get())
            load = self.parse_float(self.pred_load_var.get())
            idle = self.parse_float(self.pred_idle_var.get())
        except ValueError:
            messagebox.showerror("Ошибка ввода", "Введите числовые значения для прогноза.")
            return

        if not self.validate_values(vehicle, speed, load, idle, fuel=None, check_fuel=False):
            return

        X, _, _ = make_matrix([[speed, load, idle]], self.means, self.stds)
        value = predict_values(X, self.weights)[0]

        self.forecast_label.config(
            text=(
                f"Тип: {vehicle}\n"
                f"Прогнозный расход: {value:.2f} л/100 км\n"
                f"Условия: скорость {speed:g} км/ч, загрузка {load:g} кг, "
                f"холостой ход {idle:g} мин/100 км."
            )
        )

    def set_info(self, text):
        self.info.config(state="normal")
        self.info.delete("1.0", "end")
        self.info.insert("end", text)
        self.info.config(state="disabled")

    # -------------------- Графики на Canvas --------------------

    def draw_empty_graphs(self):
        self.draw_axes(self.graph_fact, "График 1. Фактический и расчетный расход")
        self.draw_axes(self.graph_loss, "График 2. Сходимость градиентного метода")

    def draw_result_graphs(self, rows):
        fact = [row[4] for row in rows]

        self.draw_lines(
            self.graph_fact,
            f"График 1. Факт и модель: {self.model_vehicle}",
            [
                (fact, self.orange, "Факт"),
                (self.model_values, self.green, "Модель"),
            ],
            y_name="Расход, л/100 км"
        )

        loss_log = [log10(value) if value > 0 else 0 for value in self.history]

        self.draw_lines(
            self.graph_loss,
            f"График 2. Сходимость: log10(J), {self.model_vehicle}",
            [
                (loss_log, self.blue, "Ошибка"),
            ],
            y_name="log10(J)"
        )

    def draw_axes(self, canvas, title):
        canvas.delete("all")
        canvas.update_idletasks()

        width = max(canvas.winfo_width(), 650)
        height = max(canvas.winfo_height(), 180)

        canvas.create_text(16, 14, text=title, fill="#ffffff", font=("Segoe UI", 11, "bold"), anchor="w")
        canvas.create_line(50, height - 38, width - 22, height - 38, fill="#777777")
        canvas.create_line(50, 40, 50, height - 38, fill="#777777")
        canvas.create_text(width // 2, height // 2, text="График будет построен после расчета", fill=self.muted, font=self.font)

    def draw_lines(self, canvas, title, series, y_name):
        canvas.delete("all")
        canvas.update_idletasks()

        width = max(canvas.winfo_width(), 650)
        height = max(canvas.winfo_height(), 180)

        left = 55
        right = 25
        top = 42
        bottom = 42

        plot_width = width - left - right
        plot_height = height - top - bottom

        all_values = []
        for values, _, _ in series:
            all_values.extend(values)

        ymin = min(all_values)
        ymax = max(all_values)

        if abs(ymax - ymin) < 1e-9:
            ymin -= 1
            ymax += 1

        canvas.create_text(16, 14, text=title, fill="#ffffff", font=("Segoe UI", 11, "bold"), anchor="w")

        canvas.create_line(left, height - bottom, width - right, height - bottom, fill="#777777")
        canvas.create_line(left, top, left, height - bottom, fill="#777777")

        canvas.create_text(8, top, text=f"{ymax:.2f}", fill=self.muted, font=("Segoe UI", 8), anchor="w")
        canvas.create_text(8, height - bottom, text=f"{ymin:.2f}", fill=self.muted, font=("Segoe UI", 8), anchor="w")
        canvas.create_text(width // 2, height - 12, text="Номер наблюдения / итерация", fill=self.muted, font=("Segoe UI", 8))
        canvas.create_text(12, height // 2, text=y_name, fill=self.muted, font=("Segoe UI", 8), angle=90)

        for index, (values, color, label) in enumerate(series):
            n = len(values)
            points = []

            for i, value in enumerate(values):
                x = left + plot_width * i / max(n - 1, 1)
                y = top + plot_height * (1 - (value - ymin) / (ymax - ymin))
                points.append((x, y))

            for i in range(len(points) - 1):
                canvas.create_line(
                    points[i][0], points[i][1],
                    points[i + 1][0], points[i + 1][1],
                    fill=color,
                    width=2
                )

            if len(points) <= 80:
                for x, y in points:
                    canvas.create_oval(x - 3, y - 3, x + 3, y + 3, fill=color, outline=color)

            legend_x = width - 165
            legend_y = 18 + index * 18
            canvas.create_line(legend_x, legend_y, legend_x + 24, legend_y, fill=color, width=3)
            canvas.create_text(legend_x + 30, legend_y, text=label, fill=self.text, font=("Segoe UI", 9), anchor="w")


if __name__ == "__main__":
    root = tk.Tk()
    app = FuelCalibrationApp(root)
    root.mainloop()
