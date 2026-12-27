"""PawBit Creator — a local pixel editor for Pawbit data packs."""
import copy
import re
import tkinter as tk
from tkinter import ttk, filedialog, colorchooser, messagebox
from pathlib import Path
import model

BG="#171725"; PANEL="#232336"; FIELD="#303047"; TEXT="#eeeaf9"; MUTED="#a9a6bd"; ACCENT="#a48bff"
INK_NAMES={".":"Прозрачно","B":"Основа","S":"Тень","L":"Свет","H":"Блик","E":"Контур","A":"Акцент"}
CELL=16

def rgb(s): return tuple(int(s[n:n+2],16) for n in (1,3,5))
def mix(a,b,n,d): return tuple((x*(d-n)+y*n)//d for x,y in zip(a,b))
def colors(i):
    b=rgb(i["base"]); a=rgb(i["accent"])
    return {".":None,"B":b,"A":a,"E":mix(b,(17,21,34),3,4),
            "S":mix(b,(17,21,34),1,3),"L":mix(b,(255,255,255),1,4),"H":mix(b,(255,255,255),1,2)}
def hx(c): return "#%02x%02x%02x"%c

class Editor(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("PawBit Creator"); self.geometry("1040x690"); self.minsize(940,620)
        self.configure(bg=BG)
        self.p=model.project(); self.index=0; self.frame=0; self.ink="B"; self.tool="Кисть"
        self.path=None; self.changed=False; self.history=[]; self.playing=False; self.busy=False
        self.last_cell=None; self.stroke=False
        self.cells=[]; self.fills=[]
        self.style=ttk.Style(self); self.style.theme_use("clam")
        self.style.configure(".",background=PANEL,foreground=TEXT,fieldbackground=FIELD,bordercolor=FIELD)
        self.style.configure("TButton",padding=(10,6)); self.style.map("TButton",background=[("active","#494262")])
        self.style.configure("Accent.TButton",background="#7058be",foreground="white")
        self.style.configure("TCombobox",fieldbackground=FIELD,foreground=TEXT)
        self.style.configure("TEntry",fieldbackground=FIELD,foreground=TEXT)
        self.style.configure("TFrame",background=PANEL); self.style.configure("TLabel",background=PANEL,foreground=TEXT)
        self.style.configure("Muted.TLabel",foreground=MUTED)
        self.style.configure("Title.TLabel",font=("Segoe UI",15,"bold"))
        top=ttk.Frame(self,padding=10); top.pack(fill="x")
        ttk.Label(top,text="◈  PawBit Creator",style="Title.TLabel").pack(side="left",padx=(0,22))
        for label,fn in [("Новый",self.new),("Открыть",self.open),("Сохранить",self.save),("Экспорт",self.export)]:
            ttk.Button(top,text=label,command=fn,style="Accent.TButton" if label=="Экспорт" else "TButton").pack(side="left",padx=3)
        main=ttk.Frame(self,padding=8); main.pack(fill="both",expand=True)
        left=ttk.Frame(main,padding=8,width=170); left.pack(side="left",fill="y",padx=(0,8))
        ttk.Label(left,text="Коллекция",style="Title.TLabel").pack(anchor="w",pady=(0,8))
        self.collection=tk.StringVar()
        collection_entry=ttk.Entry(left,textvariable=self.collection,width=19)
        collection_entry.pack(fill="x",pady=(0,10)); collection_entry.bind("<KeyRelease>",lambda e:self.mark())
        self.list=tk.Listbox(left,bg=FIELD,fg=TEXT,selectbackground="#6953a9",highlightthickness=0,
                             relief="flat",width=21,font=("Segoe UI",10),exportselection=False)
        self.list.pack(fill="both",expand=True); self.list.bind("<<ListboxSelect>>",self.select)
        for label,fn in [("+ Скин",lambda:self.add("skin")),("+ Шляпа",lambda:self.add("hat")),("+ Тема",lambda:self.add("theme")),
                         ("Дублировать",self.duplicate),("Удалить",self.remove)]:
            ttk.Button(left,text=label,command=fn).pack(fill="x",pady=2)
        center=ttk.Frame(main,padding=8); center.pack(side="left",fill="both",expand=True,padx=(0,8))
        self.title=ttk.Label(center,text="Холст",style="Title.TLabel"); self.title.pack(anchor="w",pady=(0,8))
        self.canvas=tk.Canvas(center,width=36*CELL,height=28*CELL,bg=BG,highlightthickness=0)
        self.canvas.pack(anchor="center")
        self.canvas.bind("<Button-1>",self.down); self.canvas.bind("<B1-Motion>",self.drag)
        self.canvas.bind("<ButtonRelease-1>",lambda e:self.end())
        self.canvas.bind("<Button-3>",self.erase)
        bar=ttk.Frame(center); bar.pack(fill="x",pady=8)
        for label,fn in [("‹",lambda:self.step(-1)),("›",lambda:self.step(1)),("▶",self.play),("Отменить",self.undo)]:
            ttk.Button(bar,text=label,command=fn).pack(side="left",padx=2)
        self.frame_label=ttk.Label(bar,text="Кадр 1"); self.frame_label.pack(side="left",padx=8)
        self.anim=tk.BooleanVar(value=True)
        ttk.Checkbutton(bar,text="8 кадров",variable=self.anim,command=self.toggle_anim).pack(side="right")
        tools=ttk.Frame(center); tools.pack(fill="x")
        self.toolvar=tk.StringVar(value="Кисть")
        ttk.Combobox(tools,textvariable=self.toolvar,values=("Кисть","Заливка","Пипетка"),state="readonly",width=10).pack(side="left",padx=2)
        self.swatches={}
        for ink in "EBSLHA.":
            b=tk.Button(tools,width=3,relief="flat",command=lambda k=ink:self.choose_ink(k))
            b.pack(side="left",padx=2); self.swatches[ink]=b
        ttk.Button(tools,text="PNG → кадр",command=self.import_png).pack(side="right")
        right=ttk.Frame(main,padding=10,width=210); right.pack(side="right",fill="y")
        ttk.Label(right,text="Свойства",style="Title.TLabel").pack(anchor="w",pady=(0,12))
        self.vars={k:tk.StringVar() for k in ("kind","name","id","base","accent","pattern")}
        for key,label in [("kind","Тип"),("name","Название"),("id","ID"),("base","Основа"),("accent","Акцент"),("pattern","Вариант")]:
            ttk.Label(right,text=label,style="Muted.TLabel").pack(anchor="w",pady=(8,2))
            if key=="kind": w=ttk.Combobox(right,textvariable=self.vars[key],values=model.KINDS,state="readonly",width=15)
            else: w=ttk.Entry(right,textvariable=self.vars[key],width=18)
            w.pack(fill="x")
            w.bind("<KeyRelease>",lambda e:self.mark())
            if key=="kind": w.bind("<<ComboboxSelected>>",lambda e:self.mark())
            if key in ("base","accent"):
                ttk.Button(right,text="Выбрать цвет",command=lambda k=key:self.pick(k)).pack(fill="x",pady=2)
        ttk.Button(right,text="Применить",command=self.apply).pack(fill="x",pady=12)
        ttk.Label(right,text="ПКМ стирает пиксель.\nЭкспорт создаёт pack.txt и спрайты.",style="Muted.TLabel",wraplength=180).pack(anchor="w")
        self.status=ttk.Label(self,text="",padding=6,style="Muted.TLabel"); self.status.pack(fill="x")
        self.bind("<Control-s>",lambda e:self.save()); self.bind("<Control-o>",lambda e:self.open())
        self.bind("<Control-z>",lambda e:self.undo()); self.protocol("WM_DELETE_WINDOW",self.close)
        self.refresh()
    def mark(self): self.changed=True; self.caption()
    def caption(self):
        self.title_text=(" *" if self.changed else "")
        self.wm_title("PawBit Creator"+self.title_text+(" — "+self.path.name if self.path else ""))
    def snapshot(self):
        self.history.append((copy.deepcopy(self.p),self.index,self.frame))
        if len(self.history)>40: self.history.pop(0)
    def refresh(self):
        self.busy=True
        self.collection.set(self.p["name"]); self.list.delete(0,"end")
        for i in self.p["items"]: self.list.insert("end",i["kind"]+" · "+i["name"])
        self.index=min(self.index,len(self.p["items"])-1)
        self.list.selection_set(self.index); self.list.see(self.index)
        i=self.p["items"][self.index]
        for k,v in self.vars.items(): v.set(str(i[k]))
        self.frame=min(self.frame,max(0,len(i["frames"])-1))
        self.anim.set(len(i["frames"])==8)
        self.busy=False; self.paint(); self.caption()
    def apply(self,quiet=False):
        i=self.p["items"][self.index]; v={k:x.get().strip() for k,x in self.vars.items()}
        try:
            v["pattern"]=int(v["pattern"])
            if v["kind"] not in model.KINDS or not model.ID.fullmatch(v["id"]): raise ValueError("Неверный ID.")
            if any(x["id"]==v["id"] for n,x in enumerate(self.p["items"]) if n!=self.index): raise ValueError("ID уже используется.")
            if not v["name"] or len(v["name"])>24 or "|" in v["name"] or any(ord(c)<32 for c in v["name"]): raise ValueError("Название: 1–24 символа без |.")
            if not all(model.COLOR.fullmatch(v[k]) for k in ("base","accent")): raise ValueError("Цвет должен быть #RRGGBB.")
            if not 0<=v["pattern"]<(16 if v["kind"]=="hat" else 4): raise ValueError("Неверный вариант.")
        except (ValueError,TypeError) as e:
            messagebox.showerror("Свойства",str(e)); return False
        if any(i[k]!=v[k] for k in v):
            self.snapshot()
            if i["kind"]!=v["kind"]: i["frames"]=model.template(v["kind"])
            i.update(v); self.mark()
            if not quiet: self.refresh()
        return True
    def select(self,e=None):
        if self.busy or not self.list.curselection(): return
        n=self.list.curselection()[0]
        if n==self.index: return
        if not self.apply(True):
            self.busy=True; self.list.selection_clear(0,"end"); self.list.selection_set(self.index); self.busy=False; return
        self.index=n; self.frame=0; self.playing=False; self.refresh()
    def paint(self):
        i=self.p["items"][self.index]; palette=colors(i)
        frame=i["frames"][self.frame] if i["frames"] else None
        for y in range(28):
            for x in range(36):
                c=palette[frame[y][x]] if frame else None
                fill=hx(c) if c else ("#252538" if (x+y)%2 else "#2b2b41")
                n=y*36+x
                if n==len(self.cells):
                    self.cells.append(self.canvas.create_rectangle(x*CELL,y*CELL,(x+1)*CELL,(y+1)*CELL,fill=fill,outline="#37364a"))
                    self.fills.append(fill)
                elif self.fills[n]!=fill:
                    self.canvas.itemconfigure(self.cells[n],fill=fill); self.fills[n]=fill
        for k,b in self.swatches.items():
            col=hx(palette[k]) if palette[k] else BG
            b.configure(bg=col,fg="white" if sum(palette[k] or (0,0,0))<400 else "black",
                        text=k,relief="sunken" if k==self.ink else "raised",activebackground=col)
        self.frame_label.configure(text=("Тема" if not frame else "Кадр "+str(self.frame+1)+"/"+str(len(i["frames"]))))
        self.status.configure(text=INK_NAMES[self.ink]+"  ·  36 × 28  ·  "+i["id"])
    def choose_ink(self,k): self.ink=k; self.paint()
    def cell(self,e):
        x=int(e.x)//CELL; y=int(e.y)//CELL
        return (x,y) if 0<=x<36 and 0<=y<28 else None
    def write(self,e,erase=False):
        pos=self.cell(e); i=self.p["items"][self.index]
        if not pos or not i["frames"]: return
        x,y=pos; rows=i["frames"][self.frame]; old=rows[y][x]
        tool=self.toolvar.get(); ink="." if erase else self.ink
        if tool=="Пипетка" and not erase: self.choose_ink(old); return
        if old==ink: return
        if not self.stroke: self.snapshot(); self.stroke=True
        grid=[list(r) for r in rows]
        if tool=="Заливка" and not erase:
            stack=[(x,y)]
            while stack:
                xx,yy=stack.pop()
                if not (0<=xx<36 and 0<=yy<28) or grid[yy][xx]!=old: continue
                grid[yy][xx]=ink
                stack.extend(((xx-1,yy),(xx+1,yy),(xx,yy-1),(xx,yy+1)))
        else: grid[y][x]=ink
        i["frames"][self.frame]=["".join(r) for r in grid]
        self.mark(); self.paint()
    def down(self,e): self.playing=False; self.stroke=False; self.write(e)
    def drag(self,e):
        if self.toolvar.get()=="Кисть": self.write(e)
    def erase(self,e): self.stroke=False; self.write(e,True); self.end()
    def end(self): self.stroke=False
    def step(self,n):
        self.playing=False; f=self.p["items"][self.index]["frames"]
        self.frame=(self.frame+n)%max(1,len(f)); self.paint()
    def play(self):
        if self.playing: self.playing=False; return
        if len(self.p["items"][self.index]["frames"])!=8: return
        self.playing=True; self.animate()
    def animate(self):
        if not self.playing: return
        self.frame=(self.frame+1)%8; self.paint(); self.after(125,self.animate)
    def toggle_anim(self):
        i=self.p["items"][self.index]
        if i["kind"]=="theme": self.anim.set(False); return
        self.snapshot(); self.playing=False
        if self.anim.get() and len(i["frames"])==1: i["frames"]=[copy.deepcopy(i["frames"][0]) for _ in range(8)]
        elif not self.anim.get() and len(i["frames"])==8: i["frames"]=[i["frames"][self.frame]]; self.frame=0
        self.mark(); self.paint()
    def unique(self,kind):
        n=1; ids={i["id"] for i in self.p["items"]}
        while f"custom.{kind}{n}" in ids: n+=1
        return n
    def add(self,kind):
        if not self.apply(True): return
        self.snapshot(); self.p["items"].append(model.item(kind,self.unique(kind)))
        self.index=len(self.p["items"])-1; self.frame=0; self.playing=False; self.mark(); self.refresh()
    def duplicate(self):
        if not self.apply(True): return
        self.snapshot(); i=copy.deepcopy(self.p["items"][self.index]); i["id"]=f'custom.{i["kind"]}{self.unique(i["kind"])}'
        self.p["items"].append(i); self.index=len(self.p["items"])-1; self.frame=0; self.mark(); self.refresh()
    def remove(self):
        if len(self.p["items"])==1: messagebox.showinfo("Коллекция","Нужен хотя бы один предмет."); return
        if not messagebox.askyesno("Удалить","Удалить выбранный предмет?"): return
        self.snapshot(); self.p["items"].pop(self.index); self.index=max(0,self.index-1); self.frame=0; self.mark(); self.refresh()
    def undo(self):
        if not self.history: return
        self.playing=False; self.p,self.index,self.frame=self.history.pop(); self.mark(); self.refresh()
    def pick(self,k):
        col=colorchooser.askcolor(self.vars[k].get() if model.COLOR.fullmatch(self.vars[k].get()) else None,parent=self)[1]
        if col: self.vars[k].set(col); self.apply()
    def import_png(self):
        i=self.p["items"][self.index]
        if not i["frames"]: messagebox.showinfo("PNG","Выберите скин или шляпу."); return
        path=filedialog.askopenfilename(filetypes=[("PNG","*.png")])
        if not path: return
        try:
            img=tk.PhotoImage(file=path)
            if img.width()!=36 or img.height()!=28: raise ValueError("PNG должен быть 36 × 28.")
            pal=colors(i); rows=[]
            for y in range(28):
                row=""
                for x in range(36):
                    if img.transparency_get(x,y): row+="."; continue
                    v=img.get(x,y)
                    if isinstance(v,str): v=tuple(map(int,v.split()))
                    row+=min((k for k in pal if pal[k]),key=lambda k:sum((a-b)**2 for a,b in zip(v,pal[k])))
                rows.append(row)
            self.snapshot(); i["frames"][self.frame]=rows; self.mark(); self.paint()
        except (tk.TclError,ValueError) as e: messagebox.showerror("PNG",str(e))
    def ready(self):
        if not self.apply(True): return False
        self.p["name"]=self.collection.get().strip() or "My collection"
        try: model.validate(self.p); return True
        except ValueError as e: messagebox.showerror("Коллекция",str(e)); return False
    def save(self):
        if not self.ready(): return False
        path=self.path or filedialog.asksaveasfilename(defaultextension=".pawproj",filetypes=[("PawBit project","*.pawproj")])
        if not path: return False
        try: model.save(self.p,path)
        except OSError as e: messagebox.showerror("Сохранение",str(e)); return False
        self.path=Path(path); self.changed=False; self.caption(); self.status.configure(text="Сохранено"); return True
    def confirm_leave(self):
        if not self.changed: return True
        a=messagebox.askyesnocancel("PawBit Creator","Сохранить изменения?")
        return self.save() if a is True else a is False
    def new(self):
        if not self.confirm_leave(): return
        self.p=model.project(); self.index=self.frame=0; self.path=None; self.changed=False; self.history=[]; self.playing=False; self.refresh()
    def open(self):
        if not self.confirm_leave(): return
        path=filedialog.askopenfilename(filetypes=[("PawBit project","*.pawproj"),("JSON","*.json")])
        if not path: return
        try: p=model.load(path)
        except (OSError,ValueError,TypeError) as e: messagebox.showerror("Открытие",str(e)); return
        self.p=p; self.path=Path(path); self.index=self.frame=0; self.changed=False; self.history=[]; self.playing=False; self.refresh()
    def export(self):
        if not self.ready(): return
        root=filedialog.askdirectory(title="Папка для коллекции")
        if not root: return
        name=re.sub(r"[^a-z0-9_-]+","-",self.p["items"][0]["id"].lower()).strip("-") or "collection"
        dest=Path(root)/name
        if dest.exists() and not messagebox.askyesno("Экспорт","Перезаписать файлы коллекции в "+str(dest)+"?"): return
        try: model.export(self.p,dest)
        except OSError as e: messagebox.showerror("Экспорт",str(e)); return
        messagebox.showinfo("Экспорт","Коллекция готова:\n"+str(dest))
    def close(self):
        if self.confirm_leave(): self.destroy()

if __name__=="__main__": Editor().mainloop()

