import contextlib, io, os, queue, sys, threading, tkinter as tk
from tkinter import filedialog, messagebox, ttk
import main as core

class App:
    def __init__(self, root):
        self.root=root
        root.title("CVN-Corrector — MEDC17 Checksum Tool")
        root.geometry("760x590"); root.minsize(650,500)
        self.src=tk.StringVar(); self.original=tk.StringVar(); self.dest=tk.StringVar()
        self.cvn=tk.StringVar(value="Не менять")
        self.busy=False; self.events=queue.Queue()
        style=ttk.Style()
        try: style.theme_use("clam")
        except tk.TclError: pass
        style.configure("TFrame",background="#111827")
        style.configure("TLabel",background="#111827",foreground="#e5e7eb",font=("Segoe UI",10))
        style.configure("Title.TLabel",font=("Segoe UI",19,"bold"),foreground="white")
        style.configure("TButton",padding=8,font=("Segoe UI",10))
        style.configure("TLabelframe",background="#111827",foreground="#e5e7eb")
        style.configure("TLabelframe.Label",background="#111827",foreground="#e5e7eb")
        root.configure(bg="#111827")
        body=ttk.Frame(root,padding=18); body.pack(fill="both",expand=True)
        ttk.Label(body,text="CVN-Corrector",style="Title.TLabel").pack(anchor="w")
        ttk.Label(body,text="MEDC17 / Bosch MED17–EDC17 checksum analyzer & corrector").pack(anchor="w",pady=(2,14))
        box=ttk.LabelFrame(body,text="Файлы",padding=12); box.pack(fill="x",pady=6)
        self.row(box,"Входной BIN:",self.src,self.pick_src)
        self.row(box,"Оригинальный BIN для CVN:",self.original,self.pick_original)
        self.row(box,"Файл результата:",self.dest,self.pick_dest)
        opts=ttk.LabelFrame(body,text="Настройки CVN",padding=12); opts.pack(fill="x",pady=6)
        ttk.Label(opts,text="Режим:").pack(side="left")
        ttk.Combobox(opts,textvariable=self.cvn,state="readonly",width=28,
                     values=("Не менять","Взять CVN из оригинального BIN","Сохранить CVN (best effort)")).pack(side="left",padx=10)
        buttons=ttk.Frame(body); buttons.pack(fill="x",pady=10)
        self.check=ttk.Button(buttons,text="Проверить BIN",command=lambda:self.run(False)); self.check.pack(side="left")
        self.fix=ttk.Button(buttons,text="Исправить checksum",command=lambda:self.run(True)); self.fix.pack(side="left",padx=10)
        ttk.Label(body,text="Отчёт:").pack(anchor="w")
        self.log=tk.Text(body,height=15,bg="#030712",fg="#e5e7eb",insertbackground="white",
                         font=("Consolas",9),wrap="word",relief="flat",padx=10,pady=8)
        self.log.pack(fill="both",expand=True,pady=6)
        self.status=tk.StringVar(value="Выберите BIN-файл. Исходный файл не перезаписывается.")
        ttk.Label(body,textvariable=self.status).pack(anchor="w")
        root.after(100,self.poll)

    def row(self,parent,label,var,cmd):
        line=ttk.Frame(parent); line.pack(fill="x",pady=4)
        ttk.Label(line,text=label,width=26).pack(side="left")
        ttk.Entry(line,textvariable=var).pack(side="left",fill="x",expand=True,padx=7)
        ttk.Button(line,text="Обзор…",command=cmd).pack(side="right")

    def pick_src(self):
        p=filedialog.askopenfilename(filetypes=[("BIN files","*.bin"),("All files","*.*")])
        if p:
            self.src.set(p)
            if not self.dest.get():
                b,e=os.path.splitext(p); self.dest.set(b+"_corrected"+(e or ".bin"))
    def pick_original(self):
        p=filedialog.askopenfilename(filetypes=[("BIN files","*.bin"),("All files","*.*")])
        if p: self.original.set(p); self.cvn.set("Взять CVN из оригинального BIN")
    def pick_dest(self):
        p=filedialog.asksaveasfilename(defaultextension=".bin",filetypes=[("BIN files","*.bin"),("All files","*.*")])
        if p: self.dest.set(p)

    def run(self,correct):
        if self.busy: return
        src=self.src.get().strip()
        if not src or not os.path.isfile(src):
            messagebox.showwarning("Файл не выбран","Выберите существующий входной BIN-файл."); return
        args=[src]
        if correct:
            dest=self.dest.get().strip()
            if not dest:
                messagebox.showwarning("Нет файла результата","Укажите путь для сохранения."); return
            if os.path.abspath(src)==os.path.abspath(dest):
                messagebox.showwarning("Защита оригинала","Укажите отдельный файл результата — исходник не будет перезаписан."); return
            args += ["--correct","--output",dest]
            if self.cvn.get()=="Взять CVN из оригинального BIN":
                original=self.original.get().strip()
                if not original or not os.path.isfile(original):
                    messagebox.showwarning("Нужен оригинал","Выберите оригинальный BIN для переноса CVN."); return
                args += ["--fix-cvn",original]
            elif self.cvn.get()=="Сохранить CVN (best effort)":
                args += ["--fix-cvn-inplace"]
        self.busy=True; self.check.configure(state="disabled"); self.fix.configure(state="disabled")
        self.status.set("Обработка выполняется…"); self.log.delete("1.0","end")
        threading.Thread(target=self.worker,args=(args,correct),daemon=True).start()

    def worker(self,args,correct):
        old=sys.argv[:]; out=io.StringIO(); code=0
        try:
            sys.argv=["CVN-Corrector"]+args
            with contextlib.redirect_stdout(out),contextlib.redirect_stderr(out):
                try: core.main()
                except SystemExit as e: code=e.code if isinstance(e.code,int) else 0
        except Exception as e:
            out.write("\\nОшибка: "+str(e)); code=2
        finally: sys.argv=old
        self.events.put((out.getvalue(),code,correct))

    def poll(self):
        try:
            while True:
                out,code,correct=self.events.get_nowait()
                self.log.delete("1.0","end"); self.log.insert("end",out or "Операция завершена.")
                self.busy=False; self.check.configure(state="normal"); self.fix.configure(state="normal")
                if code==0:
                    self.status.set("Готово.")
                    if correct: messagebox.showinfo("Готово","Коррекция завершена. Проверьте сохранённый BIN-файл.")
                elif code==1: self.status.set("Проверка завершена: найдены некорректные checksum.")
                else:
                    self.status.set("Ошибка. Подробности указаны в отчёте.")
                    messagebox.showerror("Ошибка обработки","Смотрите подробности в поле отчёта.")
        except queue.Empty: pass
        self.root.after(100,self.poll)

def launch():
    root=tk.Tk(); App(root); root.mainloop()

if __name__=="__main__": launch()
