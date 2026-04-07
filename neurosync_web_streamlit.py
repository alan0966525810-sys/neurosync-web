"""
NeuroSync 腦波數據檢索系統 v3.0
================================
【PyCharm 使用方式】
1. Terminal 執行：pip install Pillow
2. 按右上角綠色 Run 按鈕執行

【資料夾結構說明】
  每次測試 → 選一個資料夾 → 資料夾內放腦波圖片
  例如：
    2025-04-07_王小明/
        Fp1.png
        Fp2.png
        F3.png
        ...
"""

import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import sqlite3
import os
from datetime import datetime
from PIL import Image, ImageTk


# ═══════════════════════════════════════════════════════════════
#  OOP 類別層
# ═══════════════════════════════════════════════════════════════

class Subject:
    """檢測者"""
    def __init__(self, subject_id, name, birth_date, gender, phone, note='', created_at=''):
        self.subject_id = subject_id
        self.name       = name
        self.birth_date = birth_date
        self.gender     = gender
        self.phone      = phone
        self.note       = note
        self.created_at = created_at

    def __repr__(self):
        return f"Subject({self.subject_id}, {self.name})"


class TestSession:
    """一次腦波測試會話"""
    def __init__(self, session_id, subject_id, test_date, test_time,
                 location, folder_path, note=''):
        self.session_id  = session_id
        self.subject_id  = subject_id
        self.test_date   = test_date
        self.test_time   = test_time
        self.location    = location
        self.folder_path = folder_path
        self.note        = note

    def get_images(self):
        """回傳資料夾內所有圖片路徑"""
        if not self.folder_path or not os.path.isdir(self.folder_path):
            return []
        exts = ('.png', '.jpg', '.jpeg', '.bmp', '.gif', '.tiff', '.tif')
        files = sorted([
            os.path.join(self.folder_path, f)
            for f in os.listdir(self.folder_path)
            if f.lower().endswith(exts)
        ])
        return files

    def __repr__(self):
        return f"TestSession({self.session_id}, {self.test_date})"


# ═══════════════════════════════════════════════════════════════
#  資料庫層
# ═══════════════════════════════════════════════════════════════

class NeuroSyncDB:
    def __init__(self, db_path='neurosync.db'):
        self.conn = sqlite3.connect(db_path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self._create_tables()

    def _create_tables(self):
        self.conn.executescript('''
            CREATE TABLE IF NOT EXISTS SUBJECT (
                subject_id  TEXT PRIMARY KEY,
                name        TEXT NOT NULL,
                birth_date  TEXT,
                gender      TEXT,
                phone       TEXT,
                note        TEXT,
                created_at  TEXT
            );
            CREATE TABLE IF NOT EXISTS SESSION (
                session_id   TEXT PRIMARY KEY,
                subject_id   TEXT,
                test_date    TEXT,
                test_time    TEXT,
                location     TEXT,
                folder_path  TEXT,
                note         TEXT,
                FOREIGN KEY (subject_id) REFERENCES SUBJECT(subject_id)
            );
        ''')
        self.conn.commit()

    # ── 查詢 ──────────────────────────────────────────────────

    def search_subject(self, name):
        rows = self.conn.execute(
            "SELECT * FROM SUBJECT WHERE name LIKE ?", (f'%{name}%',)
        ).fetchall()
        return [Subject(r['subject_id'], r['name'], r['birth_date'],
                        r['gender'], r['phone'], r['note'], r['created_at'])
                for r in rows]

    def get_subject(self, sid):
        r = self.conn.execute(
            "SELECT * FROM SUBJECT WHERE subject_id=?", (sid,)
        ).fetchone()
        if not r:
            return None
        return Subject(r['subject_id'], r['name'], r['birth_date'],
                       r['gender'], r['phone'], r['note'], r['created_at'])

    def all_subjects(self):
        rows = self.conn.execute(
            "SELECT * FROM SUBJECT ORDER BY created_at DESC"
        ).fetchall()
        return [Subject(r['subject_id'], r['name'], r['birth_date'],
                        r['gender'], r['phone'], r['note'], r['created_at'])
                for r in rows]

    def sessions_of(self, subject_id):
        return self.conn.execute(
            "SELECT * FROM SESSION WHERE subject_id=? ORDER BY test_date DESC, test_time DESC",
            (subject_id,)
        ).fetchall()

    def get_session(self, session_id):
        r = self.conn.execute(
            "SELECT * FROM SESSION WHERE session_id=?", (session_id,)
        ).fetchone()
        return r

    def count_sessions(self, subject_id):
        return self.conn.execute(
            "SELECT COUNT(*) FROM SESSION WHERE subject_id=?", (subject_id,)
        ).fetchone()[0]

    # ── 寫入 ──────────────────────────────────────────────────

    def create_subject(self, name, birth_date, gender, phone, note=''):
        n   = self.conn.execute("SELECT COUNT(*) FROM SUBJECT").fetchone()[0]
        sid = f"S{n + 1:03d}"
        while self.conn.execute(
            "SELECT 1 FROM SUBJECT WHERE subject_id=?", (sid,)
        ).fetchone():
            n  += 1
            sid = f"S{n + 1:03d}"
        now = datetime.now().strftime('%Y-%m-%d %H:%M')
        self.conn.execute(
            "INSERT INTO SUBJECT VALUES (?,?,?,?,?,?,?)",
            (sid, name, birth_date, gender, phone, note, now)
        )
        self.conn.commit()
        return Subject(sid, name, birth_date, gender, phone, note, now)

    def save_session(self, subject_id, test_date, test_time,
                     location, folder_path, note=''):
        now = datetime.now()
        session_id = 'T' + now.strftime('%Y%m%d%H%M%S')
        self.conn.execute(
            "INSERT INTO SESSION VALUES (?,?,?,?,?,?,?)",
            (session_id, subject_id, test_date, test_time,
             location, folder_path, note)
        )
        self.conn.commit()
        return session_id

    def close(self):
        self.conn.close()


# ═══════════════════════════════════════════════════════════════
#  工具函式
# ═══════════════════════════════════════════════════════════════

def make_scrollable(parent, bg):
    frame  = tk.Frame(parent, bg=bg)
    vsb    = ttk.Scrollbar(frame, orient='vertical')
    vsb.pack(side='right', fill='y')
    canvas = tk.Canvas(frame, bg=bg, bd=0, highlightthickness=0,
                       yscrollcommand=vsb.set)
    canvas.pack(side='left', fill='both', expand=True)
    vsb.config(command=canvas.yview)
    inner  = tk.Frame(canvas, bg=bg)
    wid    = canvas.create_window((0, 0), window=inner, anchor='nw')
    inner.bind('<Configure>',
               lambda e: canvas.configure(scrollregion=canvas.bbox('all')))
    canvas.bind('<Configure>',
                lambda e: canvas.itemconfig(wid, width=e.width))
    def _scroll(e):
        canvas.yview_scroll(int(-1 * (e.delta / 120)), 'units')
    for w in [canvas, inner, frame]:
        w.bind('<MouseWheel>', _scroll)
    return frame, inner


# ═══════════════════════════════════════════════════════════════
#  主應用程式
# ═══════════════════════════════════════════════════════════════

class App(tk.Tk):

    BG   = '#F0F4FA'
    CARD = '#FFFFFF'
    BDR  = '#DDE3EE'
    BDR2 = '#B8C4D9'

    P    = '#2563EB'
    PL   = '#DBEAFE'

    T1   = '#0F172A'
    T2   = '#475569'
    T3   = '#94A3B8'

    OK   = '#059669';  OKL = '#D1FAE5'
    WN   = '#D97706';  WNL = '#FEF3C7'
    ER   = '#DC2626';  ERL = '#FEE2E2'

    def __init__(self):
        super().__init__()
        self.title('NeuroSync  ·  腦波數據檢索系統')
        self.geometry('1020x740')
        self.minsize(880, 620)
        self.configure(bg=self.BG)

        self.db   = NeuroSyncDB()
        self._st  = {}
        self._img_cache = []   # 防止圖片被 GC

        self._setup_style()
        self._build_header()

        self.body = tk.Frame(self, bg=self.BG)
        self.body.pack(fill='both', expand=True)

        self.goto('home')

    # ── 樣式 ──────────────────────────────────────────────────

    def _setup_style(self):
        s = ttk.Style()
        s.theme_use('clam')
        s.configure('TScrollbar', background=self.BG, troughcolor=self.BDR,
                    arrowcolor=self.T3, relief='flat', borderwidth=0)
        s.configure('TCombobox', fieldbackground='#F8FAFC',
                    background=self.CARD, foreground=self.T1,
                    selectbackground=self.PL, selectforeground=self.T1)
        s.map('TCombobox', fieldbackground=[('readonly', '#F8FAFC')])

    # ── 頂部列 ────────────────────────────────────────────────

    def _build_header(self):
        bar = tk.Frame(self, bg=self.P, height=56)
        bar.pack(fill='x')
        bar.pack_propagate(False)

        lf = tk.Frame(bar, bg=self.P)
        lf.pack(side='left', padx=22, fill='y')
        tk.Label(lf, text='◈', font=('Helvetica', 20),
                 bg=self.P, fg='white').pack(side='left', pady=14)
        tf = tk.Frame(lf, bg=self.P)
        tf.pack(side='left', padx=(10, 0), fill='y')
        tk.Label(tf, text='NeuroSync', font=('Helvetica', 14, 'bold'),
                 bg=self.P, fg='white').pack(anchor='w', pady=(14, 0))
        tk.Label(tf, text='腦波數據檢索系統', font=('Helvetica', 8),
                 bg=self.P, fg='#BFDBFE').pack(anchor='w')

        self._bc = tk.StringVar(value='首頁')
        tk.Label(bar, textvariable=self._bc, font=('Helvetica', 10),
                 bg=self.P, fg='#93C5FD').pack(side='right', padx=22)

    # ── 導航 ──────────────────────────────────────────────────

    def goto(self, page, **kw):
        self._img_cache.clear()
        for w in self.body.winfo_children():
            w.destroy()
        self._st.update(kw)
        {
            'home':     self._page_home,
            'search':   self._page_search,
            'register': self._page_register,
            'add_test': self._page_add_test,
            'success':  self._page_success,
            'all_sub':  self._page_all_subjects,
            'records':  self._page_records,
            'detail':   self._page_detail,
        }[page]()

    # ══════════════════════════════════════════════════════════
    #  首頁
    # ══════════════════════════════════════════════════════════

    def _page_home(self):
        self._bc.set('首頁')
        outer, inner = make_scrollable(self.body, self.BG)
        outer.pack(fill='both', expand=True)
        pad = tk.Frame(inner, bg=self.BG)
        pad.pack(fill='both', padx=36, pady=30)

        tk.Label(pad, text='歡迎使用 NeuroSync',
                 font=('Helvetica', 22, 'bold'), bg=self.BG, fg=self.T1).pack(anchor='w')
        tk.Label(pad, text='腦波測試數據管理  ·  圖片儲存  ·  快速檢索',
                 font=('Helvetica', 12), bg=self.BG, fg=self.T2).pack(anchor='w', pady=(4, 26))

        # 操作卡
        row = tk.Frame(pad, bg=self.BG)
        row.pack(fill='x', pady=(0, 26))
        self._action_card(
            row, '＋  新增測試記錄',
            ['輸入檢測者姓名', '系統自動搜尋或建立資料', '選擇腦波圖片資料夾後儲存'],
            self.P, '開始新增', lambda: self.goto('search')
        ).pack(side='left', fill='both', expand=True, padx=(0, 14))
        self._action_card(
            row, '◎  查詢檢測記錄',
            ['搜尋檢測者', '查閱歷史測試記錄', '瀏覽腦波圖片'],
            self.OK, '開始查詢', lambda: self.goto('all_sub')
        ).pack(side='left', fill='both', expand=True)

        # 統計
        sub_n = self.db.conn.execute("SELECT COUNT(*) FROM SUBJECT").fetchone()[0]
        ses_n = self.db.conn.execute("SELECT COUNT(*) FROM SESSION").fetchone()[0]
        sr = tk.Frame(pad, bg=self.BG)
        sr.pack(fill='x', pady=(0, 26))
        for lbl, val, clr in [('總檢測者數', sub_n, self.P), ('測試記錄數', ses_n, self.OK)]:
            b = tk.Frame(sr, bg=self.CARD,
                         highlightbackground=self.BDR, highlightthickness=1)
            b.pack(side='left', expand=True, fill='x', padx=(0, 12))
            bi = tk.Frame(b, bg=self.CARD, padx=20, pady=18)
            bi.pack()
            tk.Label(bi, text=str(val), font=('Helvetica', 28, 'bold'),
                     bg=self.CARD, fg=clr).pack()
            tk.Label(bi, text=lbl, font=('Helvetica', 11),
                     bg=self.CARD, fg=self.T2).pack()

        # 最近記錄
        tk.Label(pad, text='最近測試記錄',
                 font=('Helvetica', 13, 'bold'), bg=self.BG, fg=self.T1).pack(anchor='w', pady=(0, 12))
        recent = self.db.conn.execute('''
            SELECT s.*, sub.name
            FROM SESSION s
            JOIN SUBJECT sub ON s.subject_id = sub.subject_id
            ORDER BY s.test_date DESC, s.test_time DESC LIMIT 8
        ''').fetchall()
        if not recent:
            tk.Label(pad, text='尚無測試記錄', font=('Helvetica', 11),
                     bg=self.BG, fg=self.T3).pack(anchor='w')
        for r in recent:
            self._session_row(pad, r['session_id'], r['name'],
                              r['test_date'], r['test_time'],
                              r['location'], r['folder_path'],
                              lambda sid=r['session_id'], subid=r['subject_id']:
                                  self.goto('detail', sid=sid, subid=subid))

    def _action_card(self, parent, title, lines, color, btn_text, cmd):
        card = tk.Frame(parent, bg=self.CARD, cursor='hand2',
                        highlightbackground=self.BDR, highlightthickness=1)
        inn = tk.Frame(card, bg=self.CARD, padx=24, pady=22)
        inn.pack(fill='both')
        tk.Label(inn, text=title, font=('Helvetica', 14, 'bold'),
                 bg=self.CARD, fg=color).pack(anchor='w', pady=(0, 10))
        for line in lines:
            tk.Label(inn, text=line, font=('Helvetica', 10),
                     bg=self.CARD, fg=self.T2).pack(anchor='w')
        tk.Button(inn, text=f'  {btn_text}  →',
                  font=('Helvetica', 11, 'bold'),
                  bg=color, fg='white', relief='flat', bd=0,
                  padx=18, pady=9, cursor='hand2',
                  command=cmd).pack(anchor='w', pady=(16, 0))
        card.bind('<Enter>', lambda e: card.config(highlightbackground=color, highlightthickness=2))
        card.bind('<Leave>', lambda e: card.config(highlightbackground=self.BDR, highlightthickness=1))
        return card

    # ══════════════════════════════════════════════════════════
    #  搜尋檢測者
    # ══════════════════════════════════════════════════════════

    def _page_search(self):
        self._bc.set('首頁  ›  新增測試記錄  ›  搜尋檢測者')
        pad = tk.Frame(self.body, bg=self.BG)
        pad.pack(fill='both', expand=True, padx=36, pady=26)

        self._back_btn(pad, lambda: self.goto('home'))
        self._step_bar(pad, 1, ['搜尋檢測者', '確認 / 建立資料', '選擇圖片資料夾', '完成'])

        tk.Label(pad, text='搜尋檢測者',
                 font=('Helvetica', 18, 'bold'), bg=self.BG, fg=self.T1).pack(anchor='w', pady=(14, 4))
        tk.Label(pad, text='輸入檢測者姓名，系統自動查詢是否有既有資料',
                 font=('Helvetica', 11), bg=self.BG, fg=self.T2).pack(anchor='w', pady=(0, 18))

        card = tk.Frame(pad, bg=self.CARD,
                        highlightbackground=self.BDR, highlightthickness=1)
        card.pack(fill='x')
        ci = tk.Frame(card, bg=self.CARD, padx=26, pady=24)
        ci.pack(fill='x')

        tk.Label(ci, text='檢測者姓名', font=('Helvetica', 11, 'bold'),
                 bg=self.CARD, fg=self.T1).pack(anchor='w', pady=(0, 8))
        self._sv = tk.StringVar()
        ent = tk.Entry(ci, textvariable=self._sv, font=('Helvetica', 16),
                       relief='flat', bd=0,
                       highlightbackground=self.BDR2, highlightthickness=1,
                       fg=self.T1, bg='#F8FAFC', insertbackground=self.T1)
        ent.pack(fill='x', ipady=12, ipadx=12)
        ent.focus()
        ent.bind('<Return>', lambda _: self._do_search())
        tk.Label(ci, text='輸入完整或部分姓名皆可',
                 font=('Helvetica', 9), bg=self.CARD, fg=self.T3).pack(anchor='w', pady=(6, 16))
        tk.Button(ci, text='  搜尋  ',
                  font=('Helvetica', 12, 'bold'),
                  bg=self.P, fg='white', relief='flat', bd=0,
                  padx=22, pady=10, cursor='hand2',
                  command=self._do_search).pack(anchor='w')

        self._sres = tk.Frame(pad, bg=self.BG)
        self._sres.pack(fill='x', pady=(16, 0))

    def _do_search(self):
        for w in self._sres.winfo_children():
            w.destroy()
        name = self._sv.get().strip()
        if not name:
            self._msg(self._sres, '請輸入檢測者姓名', 'err')
            return

        subs = self.db.search_subject(name)
        if subs:
            tk.Label(self._sres,
                     text=f'✓  找到 {len(subs)} 筆符合資料，請選擇',
                     font=('Helvetica', 11, 'bold'),
                     bg=self.BG, fg=self.OK).pack(anchor='w', pady=(0, 10))
            for s in subs:
                self._subject_card(self._sres, s)
        else:
            box = tk.Frame(self._sres, bg=self.WNL,
                           highlightbackground='#FCD34D', highlightthickness=1)
            box.pack(fill='x')
            bi = tk.Frame(box, bg=self.WNL, padx=22, pady=18)
            bi.pack(fill='x')
            tk.Label(bi, text=f'查無「{name}」的檢測者資料',
                     font=('Helvetica', 13, 'bold'), bg=self.WNL, fg='#92400E').pack(anchor='w')
            tk.Label(bi, text='尚未建立資料，請點擊下方按鈕建立',
                     font=('Helvetica', 10), bg=self.WNL, fg='#B45309').pack(anchor='w', pady=(6, 14))
            tk.Button(bi, text='  建立新檢測者資料  ',
                      font=('Helvetica', 11, 'bold'),
                      bg=self.WN, fg='white', relief='flat', bd=0,
                      padx=18, pady=9, cursor='hand2',
                      command=lambda n=name: self.goto('register', pre_name=n)).pack(anchor='w')

    def _subject_card(self, parent, s):
        card = tk.Frame(parent, bg=self.CARD,
                        highlightbackground=self.BDR, highlightthickness=1)
        card.pack(fill='x', pady=5)
        ci = tk.Frame(card, bg=self.CARD, padx=16, pady=14)
        ci.pack(fill='x')
        av = tk.Canvas(ci, width=44, height=44, bg=self.PL, bd=0, highlightthickness=0)
        av.pack(side='left', padx=(0, 14))
        av.create_text(22, 22, text=s.name[0],
                       font=('Helvetica', 16, 'bold'), fill=self.P)
        info = tk.Frame(ci, bg=self.CARD)
        info.pack(side='left', fill='x', expand=True)
        tk.Label(info, text=s.name, font=('Helvetica', 13, 'bold'),
                 bg=self.CARD, fg=self.T1).pack(anchor='w')
        tk.Label(info, text=f"ID：{s.subject_id}   {s.gender}   生日：{s.birth_date}   電話：{s.phone}",
                 font=('Helvetica', 10), bg=self.CARD, fg=self.T2).pack(anchor='w')
        tk.Button(ci, text='選擇  →',
                  font=('Helvetica', 11, 'bold'),
                  bg=self.P, fg='white', relief='flat', bd=0,
                  padx=16, pady=8, cursor='hand2',
                  command=lambda sub=s: self.goto('add_test', subject=sub)).pack(side='right')
        card.bind('<Enter>', lambda e: card.config(highlightbackground=self.P))
        card.bind('<Leave>', lambda e: card.config(highlightbackground=self.BDR))

    # ══════════════════════════════════════════════════════════
    #  建立新檢測者
    # ══════════════════════════════════════════════════════════

    def _page_register(self):
        pre = self._st.get('pre_name', '')
        self._bc.set('首頁  ›  新增測試記錄  ›  建立檢測者資料')

        # ── 底部固定按鈕列（先 pack，佔住底部空間）──
        bottom_bar = tk.Frame(self.body, bg=self.CARD,
                              highlightbackground=self.BDR, highlightthickness=1)
        bottom_bar.pack(side='bottom', fill='x')
        bb = tk.Frame(bottom_bar, bg=self.CARD, padx=36, pady=14)
        bb.pack(fill='x')
        tk.Button(bb, text='  確認建立  ',
                  font=('Helvetica', 13, 'bold'),
                  bg=self.P, fg='white', relief='flat', bd=0,
                  padx=26, pady=11, cursor='hand2',
                  command=self._do_register).pack(side='left')
        tk.Button(bb, text='取消',
                  font=('Helvetica', 11),
                  bg=self.CARD, fg=self.T2, relief='flat', bd=0,
                  padx=16, pady=11, cursor='hand2',
                  highlightbackground=self.BDR, highlightthickness=1,
                  command=lambda: self.goto('search')).pack(side='left', padx=(12, 0))
        self._reg_err = tk.Label(bb, text='', font=('Helvetica', 10),
                                 bg=self.CARD, fg=self.ER)
        self._reg_err.pack(side='left', padx=(14, 0))

        outer, inner = make_scrollable(self.body, self.BG)
        outer.pack(fill='both', expand=True)
        pad = tk.Frame(inner, bg=self.BG)
        pad.pack(fill='both', padx=36, pady=26)
        self._back_btn(pad, lambda: self.goto('search'))
        self._step_bar(pad, 2, ['搜尋檢測者', '建立資料', '選擇圖片資料夾', '完成'])

        tk.Label(pad, text='建立新檢測者資料',
                 font=('Helvetica', 18, 'bold'), bg=self.BG, fg=self.T1).pack(anchor='w', pady=(14, 4))
        tk.Label(pad, text='請填寫基本資料（* 為必填）',
                 font=('Helvetica', 11), bg=self.BG, fg=self.T2).pack(anchor='w', pady=(0, 18))

        card = tk.Frame(pad, bg=self.CARD,
                        highlightbackground=self.BDR, highlightthickness=1)
        card.pack(fill='x')
        form = tk.Frame(card, bg=self.CARD, padx=30, pady=26)
        form.pack(fill='x')

        self._rn = tk.StringVar(value=pre)
        self._rp = tk.StringVar()
        self._rb = tk.StringVar(value='1990-01-01')
        self._rg = tk.StringVar(value='男')
        self._rnt= tk.StringVar()

        grid = tk.Frame(form, bg=self.CARD)
        grid.pack(fill='x')

        def field(r, c, label, var, hint, ftype='entry', opts=None):
            f = tk.Frame(grid, bg=self.CARD)
            f.grid(row=r, column=c, sticky='ew',
                   padx=(0, 28 if c == 0 else 0), pady=10)
            grid.grid_columnconfigure(c, weight=1)
            tk.Label(f, text=label, font=('Helvetica', 10, 'bold'),
                     bg=self.CARD, fg=self.T1).pack(anchor='w', pady=(0, 5))
            if ftype == 'entry':
                tk.Entry(f, textvariable=var, font=('Helvetica', 12),
                         relief='flat', bd=0,
                         highlightbackground=self.BDR2, highlightthickness=1,
                         fg=self.T1, bg='#F8FAFC',
                         insertbackground=self.T1).pack(fill='x', ipady=9, ipadx=10)
            elif ftype == 'combo':
                ttk.Combobox(f, textvariable=var, values=opts,
                             font=('Helvetica', 12),
                             state='readonly').pack(fill='x', ipady=5)
            tk.Label(f, text=hint, font=('Helvetica', 9),
                     bg=self.CARD, fg=self.T3).pack(anchor='w', pady=(4, 0))
            return f

        field(0, 0, '姓名 *',  self._rn,  '例：張三')
        field(0, 1, '電話 *',  self._rp,  '例：0912-345-678')
        field(1, 0, '生日 *',  self._rb,  '格式：YYYY-MM-DD')
        field(1, 1, '性別 *',  self._rg,  '', ftype='combo', opts=['男', '女', '其他'])
        field(2, 0, '備註',    self._rnt, '可選填，例：測試編號、分組等')

    def _do_register(self):
        name  = self._rn.get().strip()
        phone = self._rp.get().strip()
        dob   = self._rb.get().strip()
        gen   = self._rg.get().strip()
        note  = self._rnt.get().strip()
        if not name:
            self._reg_err.config(text='請填寫姓名'); return
        if not phone:
            self._reg_err.config(text='請填寫電話'); return
        if not dob:
            self._reg_err.config(text='請填寫生日'); return
        try:
            sub = self.db.create_subject(name, dob, gen, phone, note)
            self.goto('success',
                      title='檢測者資料建立成功！',
                      lines=[f'姓  名：{sub.name}',
                             f'編  號：{sub.subject_id}',
                             f'性  別：{sub.gender}   生日：{sub.birth_date}',
                             '資料已儲存至系統'],
                      btn1=('繼續新增測試記錄',
                            lambda s=sub: self.goto('add_test', subject=s)),
                      btn2=('返回首頁', lambda: self.goto('home')))
        except Exception as ex:
            self._reg_err.config(text=f'建立失敗：{ex}')

    # ══════════════════════════════════════════════════════════
    #  新增測試（選資料夾）
    # ══════════════════════════════════════════════════════════

    def _page_add_test(self):
        sub = self._st.get('subject')
        if not sub:
            self.goto('home'); return
        self._bc.set(f'首頁  ›  {sub.name}  ›  新增測試記錄')

        # ── 底部固定按鈕列 ──
        bottom_bar = tk.Frame(self.body, bg=self.CARD,
                              highlightbackground=self.BDR, highlightthickness=1)
        bottom_bar.pack(side='bottom', fill='x')
        bb = tk.Frame(bottom_bar, bg=self.CARD, padx=36, pady=14)
        bb.pack(fill='x')
        self._add_err = tk.Label(bb, text='', font=('Helvetica', 10),
                                 bg=self.CARD, fg=self.ER)
        self._add_err.pack(anchor='w', pady=(0, 6))
        tk.Button(bb, text='  儲存測試記錄  ',
                  font=('Helvetica', 13, 'bold'),
                  bg=self.P, fg='white', relief='flat', bd=0,
                  padx=28, pady=11, cursor='hand2',
                  command=lambda s=sub: self._do_save(s)).pack(side='left')
        tk.Button(bb, text='取消',
                  font=('Helvetica', 11),
                  bg=self.CARD, fg=self.T2, relief='flat', bd=0,
                  padx=16, pady=11, cursor='hand2',
                  highlightbackground=self.BDR, highlightthickness=1,
                  command=lambda: self.goto('home')).pack(side='left', padx=(12, 0))

        outer, inner = make_scrollable(self.body, self.BG)
        outer.pack(fill='both', expand=True)
        pad = tk.Frame(inner, bg=self.BG)
        pad.pack(fill='both', padx=36, pady=26)
        self._back_btn(pad, lambda: self.goto('search'))
        self._step_bar(pad, 3, ['搜尋檢測者', '確認 / 建立資料', '選擇圖片資料夾', '完成'])

        # 檢測者橫幅
        banner = tk.Frame(pad, bg=self.PL,
                          highlightbackground=self.P, highlightthickness=1)
        banner.pack(fill='x', pady=(16, 24))
        bi = tk.Frame(banner, bg=self.PL, padx=22, pady=14)
        bi.pack(fill='x')
        av = tk.Canvas(bi, width=44, height=44, bg=self.P, bd=0, highlightthickness=0)
        av.pack(side='left', padx=(0, 14))
        av.create_text(22, 22, text=sub.name[0],
                       font=('Helvetica', 16, 'bold'), fill='white')
        pf = tk.Frame(bi, bg=self.PL)
        pf.pack(side='left')
        tk.Label(pf, text=f'檢測者：{sub.name}  ({sub.subject_id})',
                 font=('Helvetica', 12, 'bold'), bg=self.PL, fg='#1E3A8A').pack(anchor='w')
        tk.Label(pf, text=f'{sub.gender}  ·  生日：{sub.birth_date}  ·  電話：{sub.phone}',
                 font=('Helvetica', 10), bg=self.PL, fg='#1E40AF').pack(anchor='w')

        # 基本資料
        self._sec(pad, '測試基本資料')
        c1 = tk.Frame(pad, bg=self.CARD,
                      highlightbackground=self.BDR, highlightthickness=1)
        c1.pack(fill='x', pady=(0, 20))
        sf = tk.Frame(c1, bg=self.CARD, padx=26, pady=20)
        sf.pack(fill='x')

        now = datetime.now()
        self._td  = tk.StringVar(value=now.strftime('%Y-%m-%d'))
        self._tt  = tk.StringVar(value=now.strftime('%H:%M'))
        self._tloc= tk.StringVar()
        self._tnt = tk.StringVar()

        for lbl, var, hint, r, c in [
            ('測試日期', self._td,   '格式：YYYY-MM-DD', 0, 0),
            ('測試時間', self._tt,   '格式：HH:MM',      0, 1),
            ('地　　點', self._tloc, '例：實驗室 A',     1, 0),
            ('備　　註', self._tnt,  '可選填',           1, 1),
        ]:
            f = tk.Frame(sf, bg=self.CARD)
            f.grid(row=r, column=c, sticky='ew',
                   padx=(0, 26 if c == 0 else 0), pady=8)
            sf.grid_columnconfigure(c, weight=1)
            tk.Label(f, text=lbl, font=('Helvetica', 10, 'bold'),
                     bg=self.CARD, fg=self.T2).pack(anchor='w', pady=(0, 5))
            tk.Entry(f, textvariable=var, font=('Helvetica', 12),
                     relief='flat', bd=0,
                     highlightbackground=self.BDR2, highlightthickness=1,
                     fg=self.T1, bg='#F8FAFC',
                     insertbackground=self.T1).pack(fill='x', ipady=8, ipadx=10)
            tk.Label(f, text=hint, font=('Helvetica', 9),
                     bg=self.CARD, fg=self.T3).pack(anchor='w', pady=(3, 0))

        # 選擇圖片資料夾
        self._sec(pad, '選擇腦波圖片資料夾')
        c2 = tk.Frame(pad, bg=self.CARD,
                      highlightbackground=self.BDR, highlightthickness=1)
        c2.pack(fill='x', pady=(0, 20))
        fi = tk.Frame(c2, bg=self.CARD, padx=26, pady=22)
        fi.pack(fill='x')

        self._folder_var = tk.StringVar(value='尚未選擇資料夾')
        self._img_count  = tk.StringVar(value='')

        # 資料夾路徑顯示
        path_frame = tk.Frame(fi, bg='#F8FAFC',
                              highlightbackground=self.BDR2, highlightthickness=1)
        path_frame.pack(fill='x', pady=(0, 12))
        tk.Label(path_frame, textvariable=self._folder_var,
                 font=('Helvetica', 10), bg='#F8FAFC', fg=self.T2,
                 anchor='w', padx=12, pady=10).pack(fill='x')

        btn_row = tk.Frame(fi, bg=self.CARD)
        btn_row.pack(fill='x')
        tk.Button(btn_row, text='  瀏覽資料夾  ',
                  font=('Helvetica', 11, 'bold'),
                  bg=self.P, fg='white', relief='flat', bd=0,
                  padx=18, pady=9, cursor='hand2',
                  command=self._browse_folder).pack(side='left')
        tk.Label(btn_row, textvariable=self._img_count,
                 font=('Helvetica', 10), bg=self.CARD, fg=self.OK).pack(side='left', padx=(14, 0))

        # 圖片預覽
        self._preview_frame = tk.Frame(fi, bg=self.CARD)
        self._preview_frame.pack(fill='x', pady=(14, 0))

        tk.Label(fi, text='支援格式：PNG、JPG、JPEG、BMP、GIF、TIFF',
                 font=('Helvetica', 9), bg=self.CARD, fg=self.T3).pack(anchor='w', pady=(10, 0))

    def _browse_folder(self):
        path = filedialog.askdirectory(title='選擇腦波圖片資料夾')
        if not path:
            return
        self._folder_var.set(path)

        exts = ('.png', '.jpg', '.jpeg', '.bmp', '.gif', '.tiff', '.tif')
        imgs = sorted([
            f for f in os.listdir(path)
            if f.lower().endswith(exts)
        ])
        self._img_count.set(f'✓  找到 {len(imgs)} 張圖片')

        # 清舊預覽
        for w in self._preview_frame.winfo_children():
            w.destroy()
        self._img_cache.clear()

        if not imgs:
            tk.Label(self._preview_frame, text='此資料夾沒有圖片',
                     font=('Helvetica', 10), bg=self.CARD, fg=self.WN).pack(anchor='w')
            return

        tk.Label(self._preview_frame, text='預覽（前 8 張）：',
                 font=('Helvetica', 10, 'bold'), bg=self.CARD, fg=self.T2).pack(anchor='w', pady=(0, 8))
        row = tk.Frame(self._preview_frame, bg=self.CARD)
        row.pack(fill='x')

        for idx, fname in enumerate(imgs[:8]):
            fpath = os.path.join(self._folder_var.get(), fname)
            try:
                img = Image.open(fpath)
                img.thumbnail((110, 90))
                photo = ImageTk.PhotoImage(img)
                self._img_cache.append(photo)

                cell = tk.Frame(row, bg='#F1F5F9',
                                highlightbackground=self.BDR, highlightthickness=1)
                cell.pack(side='left', padx=(0, 8), pady=4)
                tk.Label(cell, image=photo, bg='#F1F5F9').pack(padx=4, pady=4)
                name = fname if len(fname) <= 12 else fname[:10] + '..'
                tk.Label(cell, text=name, font=('Helvetica', 8),
                         bg='#F1F5F9', fg=self.T2).pack(pady=(0, 4))
            except Exception:
                pass

    def _do_save(self, sub):
        folder = self._folder_var.get()
        if folder == '尚未選擇資料夾' or not os.path.isdir(folder):
            self._add_err.config(text='請先選擇圖片資料夾'); return
        if not self._tloc.get().strip():
            self._add_err.config(text='請填寫測試地點'); return
        try:
            sid = self.db.save_session(
                sub.subject_id,
                self._td.get(), self._tt.get(),
                self._tloc.get(), folder,
                self._tnt.get()
            )
            exts = ('.png', '.jpg', '.jpeg', '.bmp', '.gif', '.tiff', '.tif')
            img_count = len([f for f in os.listdir(folder) if f.lower().endswith(exts)])
            self.goto('success',
                      title='測試記錄儲存成功！',
                      lines=[f'檢測者：{sub.name}  ({sub.subject_id})',
                             f'測試 ID：{sid}',
                             f'地  點：{self._tloc.get()}',
                             f'圖片數：共 {img_count} 張已連結'],
                      btn1=('查看此次記錄',
                            lambda s=sid, si=sub.subject_id:
                                self.goto('detail', sid=s, subid=si)),
                      btn2=('返回首頁', lambda: self.goto('home')))
        except Exception as ex:
            self._add_err.config(text=f'儲存失敗：{ex}')

    # ══════════════════════════════════════════════════════════
    #  成功畫面
    # ══════════════════════════════════════════════════════════

    def _page_success(self):
        self._bc.set('完成')
        title = self._st.get('title', '操作成功')
        lines = self._st.get('lines', [])
        b1lbl, b1cb = self._st.get('btn1', ('繼續', lambda: self.goto('home')))
        b2 = self._st.get('btn2', None)

        outer = tk.Frame(self.body, bg=self.BG)
        outer.pack(fill='both', expand=True)
        center = tk.Frame(outer, bg=self.BG)
        center.place(relx=0.5, rely=0.44, anchor='center')

        ic = tk.Canvas(center, width=90, height=90,
                       bg=self.BG, bd=0, highlightthickness=0)
        ic.pack(pady=(0, 20))
        ic.create_oval(4, 4, 86, 86, fill=self.OK, outline='')
        ic.create_text(45, 47, text='✓', font=('Helvetica', 38, 'bold'), fill='white')

        tk.Label(center, text=title,
                 font=('Helvetica', 20, 'bold'), bg=self.BG, fg=self.T1).pack(pady=(0, 12))
        for line in lines:
            tk.Label(center, text=line, font=('Helvetica', 11),
                     bg=self.BG, fg=self.T2).pack()

        br = tk.Frame(center, bg=self.BG)
        br.pack(pady=(28, 0))
        tk.Button(br, text=f'  {b1lbl}  ',
                  font=('Helvetica', 12, 'bold'),
                  bg=self.P, fg='white', relief='flat', bd=0,
                  padx=24, pady=11, cursor='hand2',
                  command=b1cb).pack(side='left')
        if b2:
            b2lbl, b2cb = b2
            tk.Button(br, text=b2lbl,
                      font=('Helvetica', 11),
                      bg=self.CARD, fg=self.T2, relief='flat', bd=0,
                      padx=18, pady=11, cursor='hand2',
                      highlightbackground=self.BDR, highlightthickness=1,
                      command=b2cb).pack(side='left', padx=(12, 0))

    # ══════════════════════════════════════════════════════════
    #  所有檢測者
    # ══════════════════════════════════════════════════════════

    def _page_all_subjects(self):
        self._bc.set('首頁  ›  查詢檢測記錄')
        outer, inner = make_scrollable(self.body, self.BG)
        outer.pack(fill='both', expand=True)
        pad = tk.Frame(inner, bg=self.BG)
        pad.pack(fill='both', padx=36, pady=26)
        self._back_btn(pad, lambda: self.goto('home'))
        tk.Label(pad, text='查詢檢測記錄',
                 font=('Helvetica', 18, 'bold'), bg=self.BG, fg=self.T1).pack(anchor='w', pady=(14, 14))

        sv = tk.StringVar()
        tk.Entry(pad, textvariable=sv, font=('Helvetica', 13),
                 relief='flat', bd=0,
                 highlightbackground=self.BDR2, highlightthickness=1,
                 fg=self.T1, bg=self.CARD,
                 insertbackground=self.T1,
                 ).pack(fill='x', ipady=10, ipadx=12, pady=(0, 16))

        res = tk.Frame(pad, bg=self.BG)
        res.pack(fill='x')

        def show(q=''):
            for w in res.winfo_children():
                w.destroy()
            subs = self.db.search_subject(q) if q else self.db.all_subjects()
            if not subs:
                tk.Label(res, text='找不到檢測者資料', font=('Helvetica', 12),
                         bg=self.BG, fg=self.T3).pack(pady=20)
                return
            for s in subs:
                sc = self.db.count_sessions(s.subject_id)
                card = tk.Frame(res, bg=self.CARD, cursor='hand2',
                                highlightbackground=self.BDR, highlightthickness=1)
                card.pack(fill='x', pady=5)
                ci = tk.Frame(card, bg=self.CARD, padx=16, pady=13)
                ci.pack(fill='x')
                av = tk.Canvas(ci, width=44, height=44, bg=self.PL, bd=0, highlightthickness=0)
                av.pack(side='left', padx=(0, 14))
                av.create_text(22, 22, text=s.name[0],
                               font=('Helvetica', 15, 'bold'), fill=self.P)
                inf = tk.Frame(ci, bg=self.CARD)
                inf.pack(side='left', fill='x', expand=True)
                tk.Label(inf, text=s.name, font=('Helvetica', 13, 'bold'),
                         bg=self.CARD, fg=self.T1).pack(anchor='w')
                tk.Label(inf,
                         text=f"ID：{s.subject_id}   {s.gender}   電話：{s.phone}   共 {sc} 筆記錄",
                         font=('Helvetica', 10), bg=self.CARD, fg=self.T2).pack(anchor='w')
                lbl = tk.Label(ci, text='查看  ›',
                               font=('Helvetica', 11, 'bold'),
                               bg=self.PL, fg=self.P, padx=12, pady=6)
                lbl.pack(side='right')
                for w in [card, ci, inf, lbl]:
                    w.bind('<Button-1>', lambda e, sub=s: self.goto('records', subject=sub))
                card.bind('<Enter>', lambda e, c=card: c.config(highlightbackground=self.P))
                card.bind('<Leave>', lambda e, c=card: c.config(highlightbackground=self.BDR))

        sv.trace_add('write', lambda *_: show(sv.get().strip()))
        show()

    # ══════════════════════════════════════════════════════════
    #  檢測者所有記錄
    # ══════════════════════════════════════════════════════════

    def _page_records(self):
        sub = self._st.get('subject')
        if not sub:
            self.goto('home'); return
        self._bc.set(f'首頁  ›  {sub.name}')
        outer, inner = make_scrollable(self.body, self.BG)
        outer.pack(fill='both', expand=True)
        pad = tk.Frame(inner, bg=self.BG)
        pad.pack(fill='both', padx=36, pady=26)
        self._back_btn(pad, lambda: self.goto('all_sub'))

        # 橫幅
        banner = tk.Frame(pad, bg=self.PL,
                          highlightbackground=self.P, highlightthickness=1)
        banner.pack(fill='x', pady=(14, 20))
        bi = tk.Frame(banner, bg=self.PL, padx=22, pady=16)
        bi.pack(fill='x')
        av = tk.Canvas(bi, width=50, height=50, bg=self.P, bd=0, highlightthickness=0)
        av.pack(side='left', padx=(0, 16))
        av.create_text(25, 25, text=sub.name[0],
                       font=('Helvetica', 19, 'bold'), fill='white')
        pf = tk.Frame(bi, bg=self.PL)
        pf.pack(side='left', fill='x', expand=True)
        tk.Label(pf, text=sub.name, font=('Helvetica', 15, 'bold'),
                 bg=self.PL, fg='#1E3A8A').pack(anchor='w')
        tk.Label(pf,
                 text=f"ID：{sub.subject_id}   {sub.gender}   生日：{sub.birth_date}   電話：{sub.phone}",
                 font=('Helvetica', 10), bg=self.PL, fg='#1E40AF').pack(anchor='w')
        tk.Button(bi, text='＋ 新增測試記錄',
                  font=('Helvetica', 11, 'bold'),
                  bg=self.P, fg='white', relief='flat', bd=0,
                  padx=16, pady=8, cursor='hand2',
                  command=lambda s=sub: self.goto('add_test', subject=s)).pack(side='right')

        sessions = self.db.sessions_of(sub.subject_id)
        if not sessions:
            tk.Label(pad, text='尚無測試記錄', font=('Helvetica', 13),
                     bg=self.BG, fg=self.T3).pack(pady=30)
            return

        tk.Label(pad, text=f'共 {len(sessions)} 筆測試記錄',
                 font=('Helvetica', 11), bg=self.BG, fg=self.T2).pack(anchor='w', pady=(0, 12))
        for s in sessions:
            self._session_row(
                pad, s['session_id'], sub.name,
                s['test_date'], s['test_time'],
                s['location'], s['folder_path'],
                lambda sid=s['session_id'], subid=sub.subject_id:
                    self.goto('detail', sid=sid, subid=subid)
            )

    # ══════════════════════════════════════════════════════════
    #  測試詳細 / 圖片瀏覽
    # ══════════════════════════════════════════════════════════

    def _page_detail(self):
        sid   = self._st.get('sid')
        subid = self._st.get('subid')
        if not sid:
            self.goto('home'); return

        sub  = self.db.get_subject(subid)
        sess = self.db.get_session(sid)
        name = sub.name if sub else '未知'
        self._bc.set(f'首頁  ›  {name}  ›  {sid}')

        outer, inner = make_scrollable(self.body, self.BG)
        outer.pack(fill='both', expand=True)
        pad = tk.Frame(inner, bg=self.BG)
        pad.pack(fill='both', padx=36, pady=26)

        back_cmd = (lambda s=sub: self.goto('records', subject=s)) \
                   if sub else (lambda: self.goto('home'))
        self._back_btn(pad, back_cmd)

        # 標頭
        hf = tk.Frame(pad, bg=self.BG)
        hf.pack(fill='x', pady=(14, 18))
        if sub:
            av = tk.Canvas(hf, width=48, height=48, bg=self.P, bd=0, highlightthickness=0)
            av.pack(side='left', padx=(0, 14))
            av.create_text(24, 24, text=sub.name[0],
                           font=('Helvetica', 18, 'bold'), fill='white')
        hi = tk.Frame(hf, bg=self.BG)
        hi.pack(side='left')
        tk.Label(hi, text=f'{name}  ({subid})',
                 font=('Helvetica', 15, 'bold'), bg=self.BG, fg=self.T1).pack(anchor='w')
        if sess:
            tk.Label(hi,
                     text=f"{sess['test_date']}  {sess['test_time']}  ·  {sess['location']}",
                     font=('Helvetica', 10), bg=self.BG, fg=self.T2).pack(anchor='w', pady=(2, 0))
            if sess['note']:
                tk.Label(hi, text=f"備註：{sess['note']}",
                         font=('Helvetica', 10), bg=self.BG, fg=self.T3).pack(anchor='w')

        # 資料夾路徑
        folder = sess['folder_path'] if sess else ''
        exts = ('.png', '.jpg', '.jpeg', '.bmp', '.gif', '.tiff', '.tif')

        if folder and os.path.isdir(folder):
            imgs = sorted([
                os.path.join(folder, f)
                for f in os.listdir(folder)
                if f.lower().endswith(exts)
            ])
        else:
            imgs = []

        # 統計列
        info_row = tk.Frame(pad, bg=self.BG)
        info_row.pack(fill='x', pady=(0, 16))
        for lbl, val, clr, bg in [
            ('圖片數量',  str(len(imgs)), self.P, self.PL),
            ('測試日期',  sess['test_date'] if sess else '-', self.T1, '#F1F5F9'),
            ('測試時間',  sess['test_time'] if sess else '-', self.T1, '#F1F5F9'),
        ]:
            bx = tk.Frame(info_row, bg=bg,
                          highlightbackground=self.BDR, highlightthickness=1)
            bx.pack(side='left', expand=True, fill='x', padx=(0, 8))
            bi = tk.Frame(bx, bg=bg, padx=18, pady=14)
            bi.pack()
            tk.Label(bi, text=lbl, font=('Helvetica', 10), bg=bg, fg=self.T2).pack()
            tk.Label(bi, text=val, font=('Helvetica', 18, 'bold'), bg=bg, fg=clr).pack()

        # 資料夾路徑顯示
        if folder:
            pf = tk.Frame(pad, bg='#F8FAFC',
                          highlightbackground=self.BDR, highlightthickness=1)
            pf.pack(fill='x', pady=(0, 18))
            tk.Label(pf, text=f'📁  {folder}',
                     font=('Helvetica', 9), bg='#F8FAFC', fg=self.T3,
                     anchor='w', padx=14, pady=8).pack(fill='x')

        # 圖片展示
        if not imgs:
            box = tk.Frame(pad, bg=self.WNL,
                           highlightbackground='#FCD34D', highlightthickness=1)
            box.pack(fill='x')
            tk.Label(box,
                     text='找不到圖片，請確認資料夾路徑是否正確',
                     font=('Helvetica', 11), bg=self.WNL, fg='#92400E',
                     padx=18, pady=14).pack(anchor='w')
            return

        tk.Label(pad, text=f'腦波圖片  ·  共 {len(imgs)} 張',
                 font=('Helvetica', 12, 'bold'), bg=self.BG, fg=self.T1).pack(anchor='w', pady=(0, 14))

        # 點擊可放大的圖片格
        COLS = 4
        grid = tk.Frame(pad, bg=self.BG)
        grid.pack(fill='x')

        self._img_cache.clear()
        for idx, fpath in enumerate(imgs):
            r, c = idx // COLS, idx % COLS
            try:
                img = Image.open(fpath)
                img.thumbnail((200, 160))
                photo = ImageTk.PhotoImage(img)
                self._img_cache.append(photo)

                cell = tk.Frame(grid, bg=self.CARD, cursor='hand2',
                                highlightbackground=self.BDR, highlightthickness=1)
                cell.grid(row=r, column=c, padx=5, pady=5, sticky='nsew')

                tk.Label(cell, image=photo, bg=self.CARD).pack(padx=6, pady=(8, 4))
                fname = os.path.basename(fpath)
                short = fname if len(fname) <= 18 else fname[:16] + '..'
                tk.Label(cell, text=short, font=('Helvetica', 9),
                         bg=self.CARD, fg=self.T2).pack(pady=(0, 8))

                cell.bind('<Button-1>', lambda e, p=fpath: self._open_big(p))
                cell.bind('<Enter>', lambda e, cl=cell: cl.config(highlightbackground=self.P))
                cell.bind('<Leave>', lambda e, cl=cell: cl.config(highlightbackground=self.BDR))
            except Exception:
                cell = tk.Frame(grid, bg='#FEF2F2',
                                highlightbackground=self.ER, highlightthickness=1)
                cell.grid(row=r, column=c, padx=5, pady=5, sticky='nsew')
                tk.Label(cell, text='無法載入', font=('Helvetica', 9),
                         bg='#FEF2F2', fg=self.ER).pack(padx=10, pady=20)

        for c in range(COLS):
            grid.grid_columnconfigure(c, weight=1)

    def _open_big(self, fpath):
        """點擊縮圖 → 彈出放大視窗"""
        win = tk.Toplevel(self)
        win.title(os.path.basename(fpath))
        win.configure(bg=self.T1)
        win.grab_set()

        try:
            img = Image.open(fpath)
            # 限制最大顯示尺寸
            max_w, max_h = 900, 700
            img.thumbnail((max_w, max_h), Image.LANCZOS)
            photo = ImageTk.PhotoImage(img)
            self._img_cache.append(photo)

            tk.Label(win, image=photo, bg=self.T1).pack(padx=16, pady=16)
            tk.Label(win, text=os.path.basename(fpath),
                     font=('Helvetica', 10), bg=self.T1, fg=self.T3).pack(pady=(0, 8))
            tk.Button(win, text='關閉', font=('Helvetica', 11),
                      bg=self.CARD, fg=self.T1, relief='flat', bd=0,
                      padx=20, pady=7, cursor='hand2',
                      command=win.destroy).pack(pady=(0, 12))
        except Exception as ex:
            tk.Label(win, text=f'無法開啟圖片：{ex}',
                     font=('Helvetica', 11), bg=self.CARD, fg=self.ER,
                     padx=20, pady=20).pack()

    # ══════════════════════════════════════════════════════════
    #  共用 UI 元件
    # ══════════════════════════════════════════════════════════

    def _back_btn(self, parent, cmd):
        tk.Button(parent, text='←  返回',
                  font=('Helvetica', 10),
                  bg=self.CARD, fg=self.T2, relief='flat', bd=0,
                  highlightbackground=self.BDR, highlightthickness=1,
                  padx=14, pady=6, cursor='hand2',
                  command=cmd).pack(anchor='w')

    def _step_bar(self, parent, current, steps):
        row = tk.Frame(parent, bg=self.BG)
        row.pack(anchor='w', pady=(12, 0))
        for i, step in enumerate(steps):
            done    = (i + 1 < current)
            is_curr = (i + 1 == current)
            fg  = self.OK if done else (self.P if is_curr else self.T3)
            bg  = self.OKL if done else (self.PL if is_curr else self.BG)
            c   = tk.Canvas(row, width=24, height=24, bg=self.BG, bd=0, highlightthickness=0)
            c.pack(side='left')
            c.create_oval(2, 2, 22, 22, fill=bg, outline=fg)
            c.create_text(12, 12, text='✓' if done else str(i + 1),
                          font=('Helvetica', 9, 'bold'), fill=fg)
            tk.Label(row, text=step,
                     font=('Helvetica', 9, 'bold' if is_curr else 'normal'),
                     bg=self.BG,
                     fg=self.T1 if is_curr else self.T3).pack(side='left', padx=(3, 0))
            if i < len(steps) - 1:
                tk.Label(row, text='  —  ', font=('Helvetica', 9),
                         bg=self.BG, fg=self.T3).pack(side='left')

    def _sec(self, parent, text):
        f = tk.Frame(parent, bg=self.BG)
        f.pack(fill='x', pady=(4, 8))
        tk.Label(f, text=text, font=('Helvetica', 12, 'bold'),
                 bg=self.BG, fg=self.T1).pack(side='left')
        tk.Frame(f, bg=self.BDR, height=1).pack(
            side='left', fill='x', expand=True, padx=(12, 0), pady=8)

    def _msg(self, parent, text, kind='err'):
        bg = self.ERL if kind == 'err' else self.WNL
        fg = self.ER  if kind == 'err' else self.WN
        tk.Label(parent, text=text, font=('Helvetica', 11),
                 bg=bg, fg=fg, padx=16, pady=10).pack(fill='x', pady=4)

    def _session_row(self, parent, sid, sname, date, time, loc, folder, cmd):
        exts    = ('.png', '.jpg', '.jpeg', '.bmp', '.gif', '.tiff', '.tif')
        img_cnt = 0
        if folder and os.path.isdir(folder):
            img_cnt = len([f for f in os.listdir(folder) if f.lower().endswith(exts)])

        card = tk.Frame(parent, bg=self.CARD, cursor='hand2',
                        highlightbackground=self.BDR, highlightthickness=1)
        card.pack(fill='x', pady=5)
        ci = tk.Frame(card, bg=self.CARD, padx=16, pady=12)
        ci.pack(fill='x')

        tk.Label(ci, text=sid, font=('Courier', 9),
                 bg=self.CARD, fg=self.T3).pack(side='left', padx=(0, 12))

        inf = tk.Frame(ci, bg=self.CARD)
        inf.pack(side='left', fill='x', expand=True)
        tk.Label(inf, text=f'{sname}  ·  {date}  {time}',
                 font=('Helvetica', 12, 'bold'), bg=self.CARD, fg=self.T1).pack(anchor='w')
        tk.Label(inf,
                 text=f'{loc}  ·  {img_cnt} 張圖片' if loc else f'{img_cnt} 張圖片',
                 font=('Helvetica', 10), bg=self.CARD, fg=self.T2).pack(anchor='w')

        badge_bg = self.OKL if img_cnt > 0 else self.WNL
        badge_fg = self.OK  if img_cnt > 0 else self.WN
        tk.Label(ci, text=f'{img_cnt} 張',
                 font=('Helvetica', 10, 'bold'),
                 bg=badge_bg, fg=badge_fg, padx=12, pady=4).pack(side='right', padx=(10, 0))
        tk.Label(ci, text='›', font=('Helvetica', 16),
                 bg=self.CARD, fg=self.T3).pack(side='right')

        for w in [card, ci, inf]:
            w.bind('<Button-1>', lambda e: cmd())
        card.bind('<Enter>', lambda e: card.config(highlightbackground=self.P))
        card.bind('<Leave>', lambda e: card.config(highlightbackground=self.BDR))

    # ── 關閉 ──────────────────────────────────────────────────

    def on_close(self):
        self.db.close()
        self.destroy()


# ═══════════════════════════════════════════════════════════════
#  程式進入點
# ═══════════════════════════════════════════════════════════════

if __name__ == '__main__':
    app = App()
    app.protocol('WM_DELETE_WINDOW', app.on_close)
    app.mainloop()