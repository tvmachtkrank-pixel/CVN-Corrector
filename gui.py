import contextlib
import io
import os
import queue
import sys
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import main as core


class App:
    def __init__(self, root):
        self.root = root
        root.title("CVN-Corrector — BIN Diagnostics")
        root.geometry("780x610")
        root.minsize(660, 500)
        root.configure(bg="#111827")
        self.source = tk.StringVar()
        self.status = tk.StringVar(value="Выберите BIN-файл для анализа. Файл не будет изменён.")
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
        style.configure("Title.TLabel", font=("Segoe UI", 20, "bold"),
                        foreground="#ffffff")
        style.configure("Sub.TLabel", foreground="#9ca3af")
        style.configure("TButton", padding=9, font=("Segoe UI", 10))
        style.configure("TLabelframe", background="#111827", foreground="#e5e7eb")
        style.configure("TLabelframe.Label", background="#111827", foreground="#e5e7eb")

        body = ttk.Frame(root, padding=18)
        body.pack(fill="both", expand=True)
        ttk.Label(body, text="CVN-Corrector", style="Title.TLabel").pack(anchor="w")
        ttk.Label(body, text="MEDC17 / Bosch MED17–EDC17 — диагностика BIN",
                  style="Sub.TLabel").pack(anchor="w", pady=(3, 16))

        files = ttk.LabelFrame(body, text="Входной файл", padding=12)
        files.pack(fill="x", pady=(0, 12))
        row = ttk.Frame(files)
        row.pack(fill="x")
        ttk.Entry(row, textvariable=self.source).pack(side="left", fill="x", expand=True)
        ttk.Button(row, text="Выбрать BIN…", command=self.pick_file).pack(side="left", padx=(8, 0))

        ttk.Label(body, text="Отчёт диагностики:", style="Sub.TLabel").pack(anchor="w")
        self.log = tk.Text(body, height=18, wrap="word", bg="#030712", fg="#d1d5db",
                           insertbackground="white", relief="flat", padx=11, pady=10,
                           font=("Consolas", 9))
        self.log.pack(fill="both", expand=True, pady=(6, 10))

        actions = ttk.Frame(body)
        actions.pack(fill="x")
        self.analyze_button = ttk.Button(actions, text="Проверить BIN", command=self.analyze)
        self.analyze_button.pack(side="left")
        ttk.Label(actions, text="Режим только для чтения — исходный BIN не изменяется.",
                  style="Sub.TLabel").pack(side="left", padx=12)
        ttk.Label(body, textvariable=self.status, style="Sub.TLabel").pack(anchor="w", pady=(8, 0))
        root.after(100, self.poll)

    def pick_file(self):
        path = filedialog.askopenfilename(
            title="Выберите BIN-файл",
            filetypes=[("BIN files", "*.bin"), ("All files", "*.*")]
        )
        if path:
            self.source.set(path)

    def analyze(self):
        if self.busy:
            return
        path = self.source.get().strip()
        if not path or not os.path.isfile(path):
            messagebox.showwarning("Файл не выбран", "Выберите существующий BIN-файл.")
            return
        self.busy = True
        self.analyze_button.configure(state="disabled")
        self.status.set("Выполняется анализ…")
        self.log.delete("1.0", "end")
        self.log.insert("end", "Анализ BIN-файла. Исходные данные не изменяются.\n")
        threading.Thread(target=self.worker, args=(path,), daemon=True).start()

    def worker(self, path):
        old_argv = sys.argv[:]
        output = io.StringIO()
        code = 0
        try:
            sys.argv = ["CVN-Corrector", path]
            with contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
                try:
                    core.main()
                except SystemExit as exc:
                    code = exc.code if isinstance(exc.code, int) else 0
        except Exception as exc:
            output.write("\\nОшибка интерфейса: " + str(exc))
            code = 2
        finally:
            sys.argv = old_argv
        self.events.put((output.getvalue(), code))

    def poll(self):
        try:
            while True:
                output, code = self.events.get_nowait()
                self.log.delete("1.0", "end")
                self.log.insert("end", output or "Анализ завершён без текстового отчёта.")
                self.busy = False
                self.analyze_button.configure(state="normal")
                if code == 0:
                    self.status.set("Анализ завершён: ошибок checksum не обнаружено.")
                elif code == 1:
                    self.status.set("Анализ завершён: обнаружены невалидные или неподдерживаемые checksum.")
                else:
                    self.status.set("Не удалось выполнить анализ. Подробности приведены в отчёте.")
                    messagebox.showerror("Ошибка анализа", "Смотрите подробности в поле отчёта.")
        except queue.Empty:
            pass
        self.root.after(100, self.poll)


def launch():
    root = tk.Tk()
    App(root)
    root.mainloop()


if __name__ == "__main__":
    launch()
