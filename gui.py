import os
import queue
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import main as core


class App:
    def __init__(self, root):
        self.root = root
        root.title("CVN-Corrector — сравнение BIN")
        root.geometry("860x650")
        root.minsize(720, 560)
        root.configure(bg="#111827")
        self.paths = [tk.StringVar(), tk.StringVar()]
        self.status = tk.StringVar(value="Выберите два BIN-файла для сравнения.")
        self.events = queue.Queue()
        self.busy = False

        style = ttk.Style()
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure("TFrame", background="#111827")
        style.configure("TLabel", background="#111827", foreground="#e5e7eb",
                        font=("Segoe UI", 10))
        style.configure("Title.TLabel", font=("Segoe UI", 20, "bold"), foreground="#ffffff")
        style.configure("Sub.TLabel", foreground="#9ca3af")
        style.configure("TButton", padding=9, font=("Segoe UI", 10))
        style.configure("TLabelframe", background="#111827", foreground="#e5e7eb")
        style.configure("TLabelframe.Label", background="#111827", foreground="#e5e7eb")

        body = ttk.Frame(root, padding=18)
        body.pack(fill="both", expand=True)
        ttk.Label(body, text="CVN-Corrector", style="Title.TLabel").pack(anchor="w")
        ttk.Label(body, text="Сравнение двух BIN — только чтение",
                  style="Sub.TLabel").pack(anchor="w", pady=(3, 16))

        files = ttk.LabelFrame(body, text="Файлы для сравнения", padding=12)
        files.pack(fill="x", pady=(0, 12))
        for idx, label in enumerate(("Файл 1 (исходный)", "Файл 2 (проверяемый)")):
            row = ttk.Frame(files)
            row.pack(fill="x", pady=5)
            ttk.Label(row, text=label, width=22).pack(side="left")
            ttk.Entry(row, textvariable=self.paths[idx]).pack(side="left", fill="x", expand=True)
            ttk.Button(row, text="Выбрать BIN…",
                       command=lambda i=idx: self.pick_file(i)).pack(side="left", padx=(8, 0))

        ttk.Label(body, text="Результат:", style="Sub.TLabel").pack(anchor="w")
        self.log = tk.Text(body, height=22, wrap="word", bg="#030712", fg="#d1d5db",
                           insertbackground="white", relief="flat", padx=11, pady=10,
                           font=("Consolas", 10))
        self.log.pack(fill="both", expand=True, pady=(6, 10))

        actions = ttk.Frame(body)
        actions.pack(fill="x")
        self.run_button = ttk.Button(actions, text="Сравнить CVN", command=self.analyze)
        self.run_button.pack(side="left")
        ttk.Label(actions, text="BIN-файлы не изменяются и не записываются в ЭБУ.",
                  style="Sub.TLabel").pack(side="left", padx=12)
        ttk.Label(body, textvariable=self.status, style="Sub.TLabel").pack(anchor="w", pady=(8, 0))
        root.after(100, self.poll)

    def pick_file(self, idx):
        path = filedialog.askopenfilename(
            title="Выберите BIN-файл",
            filetypes=[("BIN files", "*.bin"), ("All files", "*.*")]
        )
        if path:
            self.paths[idx].set(path)

    def analyze(self):
        if self.busy:
            return
        paths = [p.get().strip() for p in self.paths]
        if any(not p or not os.path.isfile(p) for p in paths):
            messagebox.showwarning("Не выбраны файлы",
                                   "Укажите два существующих BIN-файла.")
            return
        if os.path.samefile(paths[0], paths[1]):
            messagebox.showwarning("Один и тот же файл",
                                   "Выберите два разных BIN-файла.")
            return
        self.busy = True
        self.run_button.configure(state="disabled")
        self.status.set("Выполняется анализ обоих файлов…")
        self.log.delete("1.0", "end")
        self.log.insert("end", "Чтение и сравнение BIN. Исходные файлы не изменяются.\n")
        threading.Thread(target=self.worker, args=(paths,), daemon=True).start()

    @staticmethod
    def inspect(path, label):
        parser = core.MEDC17BinaryParser(path)
        parser.parse()
        cvn = parser.cvn_feasibility()
        variants = parser.identify_ecu_variant()
        counts = parser.checksum_counts()
        lines = [
            f"{label}: {os.path.basename(path)}",
            f"Размер: {len(parser.data):,} байт",
            f"Bosch-блоков: {len(parser.bosch_blocks)}",
            f"Вариант ЭБУ: {', '.join(variants) if variants else 'не определён'}",
            f"Checksum: корректных {counts.get('valid_checksums', 0)}, "
            f"ошибок {counts.get('invalid_checksums', 0)}, "
            f"неподдерживаемых {counts.get('unknown_checksums', 0)}",
        ]
        if cvn.get("available") and cvn.get("value"):
            lines += [f"CVN: {cvn['value']}",
                      f"Областей CVN: {cvn.get('regions_in_file', 0)} из {cvn.get('regions', 0)}"]
        else:
            lines += ["CVN: НЕ ОПРЕДЕЛЁН",
                      f"Причина: {cvn.get('preserve_reason') or 'конфигурация CVN не найдена'}"]
        return "\n".join(lines), cvn

    def worker(self, paths):
        try:
            a_text, a = self.inspect(paths[0], "ФАЙЛ 1")
            b_text, b = self.inspect(paths[1], "ФАЙЛ 2")
            if a.get("value") and b.get("value"):
                comparison = ("CVN совпадают." if a["value"] == b["value"]
                              else "CVN различаются.")
            else:
                comparison = "Сравнение CVN невозможно: значение не рассчитано для одного или обоих файлов."
            report = a_text + "\n\n" + ("-" * 54) + "\n\n" + b_text
            report += "\n\n" + ("-" * 54) + "\n" + comparison
            self.events.put((report, None))
        except Exception as exc:
            self.events.put(("", str(exc)))

    def poll(self):
        try:
            while True:
                report, error = self.events.get_nowait()
                self.log.delete("1.0", "end")
                if error:
                    self.log.insert("end", "Ошибка анализа: " + error)
                    self.status.set("Анализ завершился с ошибкой.")
                    messagebox.showerror("Ошибка анализа", error)
                else:
                    self.log.insert("end", report)
                    self.status.set("Сравнение завершено. Проверьте значения и статус CVN в отчёте.")
                self.busy = False
                self.run_button.configure(state="normal")
        except queue.Empty:
            pass
        self.root.after(100, self.poll)


def launch():
    root = tk.Tk()
    App(root)
    root.mainloop()


if __name__ == "__main__":
    launch()
