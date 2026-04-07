import os
import uuid
import sqlite3
from datetime import datetime
from pathlib import Path

import streamlit as st

APP_TITLE = "NeuroSync 腦波數據檢索系統｜網頁版"
DB_PATH = "neurosync_web.db"
UPLOAD_ROOT = Path("uploads")
UPLOAD_ROOT.mkdir(exist_ok=True)


def get_conn():
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_conn()
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS subject (
            subject_id   TEXT PRIMARY KEY,
            name         TEXT NOT NULL,
            birth_date   TEXT,
            gender       TEXT,
            phone        TEXT,
            note         TEXT,
            created_at   TEXT
        );

        CREATE TABLE IF NOT EXISTS session (
            session_id   TEXT PRIMARY KEY,
            subject_id   TEXT NOT NULL,
            test_date    TEXT,
            test_time    TEXT,
            location     TEXT,
            note         TEXT,
            created_at   TEXT,
            FOREIGN KEY (subject_id) REFERENCES subject(subject_id)
        );

        CREATE TABLE IF NOT EXISTS image_file (
            image_id      TEXT PRIMARY KEY,
            session_id     TEXT NOT NULL,
            original_name  TEXT,
            stored_name    TEXT,
            file_path      TEXT,
            created_at     TEXT,
            FOREIGN KEY (session_id) REFERENCES session(session_id)
        );
        """
    )
    conn.commit()
    conn.close()


class NeuroSyncWebDB:
    def __init__(self):
        self.conn = get_conn()

    def close(self):
        self.conn.close()

    def _next_subject_id(self):
        rows = self.conn.execute("SELECT subject_id FROM subject").fetchall()
        used = set()
        for r in rows:
            sid = r["subject_id"]
            if sid and sid.startswith("S"):
                try:
                    used.add(int(sid[1:]))
                except ValueError:
                    pass
        n = 1
        while n in used:
            n += 1
        return f"S{n:03d}"

    def create_subject(self, name, birth_date, gender, phone, note=""):
        sid = self._next_subject_id()
        now = datetime.now().strftime("%Y-%m-%d %H:%M")
        self.conn.execute(
            "INSERT INTO subject VALUES (?, ?, ?, ?, ?, ?, ?)",
            (sid, name, birth_date, gender, phone, note, now),
        )
        self.conn.commit()
        return sid

    def search_subjects(self, keyword=""):
        if keyword.strip():
            rows = self.conn.execute(
                "SELECT * FROM subject WHERE name LIKE ? ORDER BY created_at DESC",
                (f"%{keyword.strip()}%",),
            ).fetchall()
        else:
            rows = self.conn.execute(
                "SELECT * FROM subject ORDER BY created_at DESC"
            ).fetchall()
        return rows

    def get_subject(self, subject_id):
        return self.conn.execute(
            "SELECT * FROM subject WHERE subject_id = ?", (subject_id,)
        ).fetchone()

    def subject_count(self):
        return self.conn.execute("SELECT COUNT(*) FROM subject").fetchone()[0]

    def session_count(self):
        return self.conn.execute("SELECT COUNT(*) FROM session").fetchone()[0]

    def create_session(self, subject_id, test_date, test_time, location, note=""):
        now = datetime.now()
        session_id = "T" + now.strftime("%Y%m%d%H%M%S") + uuid.uuid4().hex[:4].upper()
        created_at = now.strftime("%Y-%m-%d %H:%M")
        self.conn.execute(
            "INSERT INTO session VALUES (?, ?, ?, ?, ?, ?, ?)",
            (session_id, subject_id, test_date, test_time, location, note, created_at),
        )
        self.conn.commit()
        return session_id

    def add_image(self, session_id, original_name, stored_name, file_path):
        image_id = uuid.uuid4().hex
        now = datetime.now().strftime("%Y-%m-%d %H:%M")
        self.conn.execute(
            "INSERT INTO image_file VALUES (?, ?, ?, ?, ?, ?)",
            (image_id, session_id, original_name, stored_name, file_path, now),
        )
        self.conn.commit()
        return image_id

    def get_recent_sessions(self, limit=8):
        return self.conn.execute(
            """
            SELECT se.*, su.name
            FROM session se
            JOIN subject su ON se.subject_id = su.subject_id
            ORDER BY se.test_date DESC, se.test_time DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()

    def sessions_of_subject(self, subject_id):
        return self.conn.execute(
            """
            SELECT * FROM session
            WHERE subject_id = ?
            ORDER BY test_date DESC, test_time DESC
            """,
            (subject_id,),
        ).fetchall()

    def get_session(self, session_id):
        return self.conn.execute(
            "SELECT * FROM session WHERE session_id = ?", (session_id,)
        ).fetchone()

    def session_image_count(self, session_id):
        return self.conn.execute(
            "SELECT COUNT(*) FROM image_file WHERE session_id = ?", (session_id,)
        ).fetchone()[0]

    def images_of_session(self, session_id):
        return self.conn.execute(
            "SELECT * FROM image_file WHERE session_id = ? ORDER BY created_at ASC",
            (session_id,),
        ).fetchall()


def init_state():
    defaults = {
        "page": "home",
        "selected_subject_id": None,
        "selected_session_id": None,
        "prefill_name": "",
        "flash": None,
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v


def goto(page, **kwargs):
    st.session_state.page = page
    for k, v in kwargs.items():
        st.session_state[k] = v


def set_flash(kind, text):
    st.session_state.flash = {"kind": kind, "text": text}


def show_flash():
    flash = st.session_state.get("flash")
    if not flash:
        return
    kind = flash.get("kind")
    text = flash.get("text")
    if kind == "success":
        st.success(text)
    elif kind == "warning":
        st.warning(text)
    elif kind == "error":
        st.error(text)
    else:
        st.info(text)
    st.session_state.flash = None


def save_uploaded_files(session_id, uploaded_files, db: NeuroSyncWebDB):
    saved_count = 0
    session_dir = UPLOAD_ROOT / session_id
    session_dir.mkdir(parents=True, exist_ok=True)

    for file in uploaded_files:
        suffix = Path(file.name).suffix.lower()
        stored_name = f"{uuid.uuid4().hex}{suffix}"
        file_path = session_dir / stored_name
        with open(file_path, "wb") as f:
            f.write(file.getbuffer())
        db.add_image(session_id, file.name, stored_name, str(file_path))
        saved_count += 1

    return saved_count


def render_topbar():
    st.set_page_config(page_title=APP_TITLE, page_icon="🧠", layout="wide")
    st.title(APP_TITLE)
    st.caption("檢測者管理｜測試記錄｜腦波圖片上傳與瀏覽")
    show_flash()


def page_home(db: NeuroSyncWebDB):
    col1, col2 = st.columns(2)
    with col1:
        st.subheader("新增測試記錄")
        st.write("輸入檢測者姓名，搜尋既有資料或建立新資料，再上傳腦波圖片。")
        if st.button("開始新增", use_container_width=True):
            goto("search")
            st.rerun()
    with col2:
        st.subheader("查詢檢測記錄")
        st.write("查閱所有檢測者、歷史測試記錄與腦波圖片。")
        if st.button("開始查詢", use_container_width=True):
            goto("subjects")
            st.rerun()

    st.markdown("---")
    c1, c2 = st.columns(2)
    c1.metric("總檢測者數", db.subject_count())
    c2.metric("測試記錄數", db.session_count())

    st.markdown("---")
    st.subheader("最近測試記錄")
    rows = db.get_recent_sessions(limit=8)
    if not rows:
        st.info("尚無測試記錄")
        return

    for r in rows:
        img_count = db.session_image_count(r["session_id"])
        with st.container(border=True):
            a, b, c = st.columns([3, 2, 1])
            with a:
                st.write(f"**{r['name']}**｜{r['test_date']} {r['test_time']}")
                st.caption(f"{r['session_id']}｜{r['location']}｜{img_count} 張圖片")
            with c:
                if st.button("查看", key=f"home_view_{r['session_id']}"):
                    goto("detail", selected_session_id=r["session_id"], selected_subject_id=r["subject_id"])
                    st.rerun()


def page_search(db: NeuroSyncWebDB):
    st.subheader("搜尋檢測者")
    keyword = st.text_input("輸入檢測者姓名", placeholder="可輸入完整或部分姓名")

    cols = st.columns([1, 1, 5])
    with cols[0]:
        search_clicked = st.button("搜尋", use_container_width=True)
    with cols[1]:
        if st.button("返回首頁", use_container_width=True):
            goto("home")
            st.rerun()

    if search_clicked or keyword:
        rows = db.search_subjects(keyword)
        if rows:
            st.success(f"找到 {len(rows)} 筆符合資料")
            for r in rows:
                with st.container(border=True):
                    a, b = st.columns([5, 1])
                    with a:
                        st.write(f"**{r['name']}**（{r['subject_id']}）")
                        st.caption(f"{r['gender']}｜生日：{r['birth_date']}｜電話：{r['phone']}")
                    with b:
                        if st.button("選擇", key=f"pick_{r['subject_id']}"):
                            goto("add_test", selected_subject_id=r["subject_id"])
                            st.rerun()
        elif keyword.strip():
            st.warning(f"查無「{keyword}」的檢測者資料")
            if st.button("建立新檢測者資料"):
                goto("register", prefill_name=keyword.strip())
                st.rerun()


def page_register(db: NeuroSyncWebDB):
    st.subheader("建立新檢測者資料")
    with st.form("register_form"):
        name = st.text_input("姓名 *", value=st.session_state.get("prefill_name", ""))
        col1, col2 = st.columns(2)
        with col1:
            phone = st.text_input("電話 *", placeholder="例：0912-345-678")
            birth_date = st.date_input("生日 *")
        with col2:
            gender = st.selectbox("性別 *", ["男", "女", "其他"])
            note = st.text_input("備註")

        c1, c2 = st.columns(2)
        submit = c1.form_submit_button("確認建立", use_container_width=True)
        back = c2.form_submit_button("取消", use_container_width=True)

    if back:
        goto("search")
        st.rerun()

    if submit:
        if not name.strip():
            st.error("請填寫姓名")
        elif not phone.strip():
            st.error("請填寫電話")
        else:
            sid = db.create_subject(
                name=name.strip(),
                birth_date=str(birth_date),
                gender=gender,
                phone=phone.strip(),
                note=note.strip(),
            )
            set_flash("success", f"檢測者資料建立成功：{sid}")
            goto("add_test", selected_subject_id=sid)
            st.rerun()


def page_add_test(db: NeuroSyncWebDB):
    subject_id = st.session_state.get("selected_subject_id")
    subject = db.get_subject(subject_id) if subject_id else None

    if not subject:
        st.warning("請先選擇檢測者")
        if st.button("前往搜尋檢測者"):
            goto("search")
            st.rerun()
        return

    st.subheader("新增測試記錄")
    st.info(
        f"檢測者：{subject['name']}（{subject['subject_id']}）｜{subject['gender']}｜生日：{subject['birth_date']}｜電話：{subject['phone']}"
    )

    with st.form("add_test_form"):
        col1, col2 = st.columns(2)
        with col1:
            test_date = st.date_input("測試日期")
            location = st.text_input("測試地點 *", placeholder="例：實驗室 A")
        with col2:
            default_time = datetime.now().strftime("%H:%M")
            test_time = st.text_input("測試時間", value=default_time)
            note = st.text_input("備註")

        uploaded_files = st.file_uploader(
            "上傳腦波圖片（可多選）",
            type=["png", "jpg", "jpeg", "bmp", "gif", "tiff", "tif"],
            accept_multiple_files=True,
            help="網頁版不能直接讀取電腦資料夾，需改成上傳圖片。",
        )

        c1, c2 = st.columns(2)
        submit = c1.form_submit_button("儲存測試記錄", use_container_width=True)
        cancel = c2.form_submit_button("取消", use_container_width=True)

    if cancel:
        goto("home")
        st.rerun()

    if submit:
        if not location.strip():
            st.error("請填寫測試地點")
            return
        if not uploaded_files:
            st.error("請至少上傳 1 張圖片")
            return

        session_id = db.create_session(
            subject_id=subject["subject_id"],
            test_date=str(test_date),
            test_time=test_time.strip(),
            location=location.strip(),
            note=note.strip(),
        )
        saved_count = save_uploaded_files(session_id, uploaded_files, db)
        set_flash("success", f"測試記錄儲存成功：{session_id}，共上傳 {saved_count} 張圖片")
        goto("detail", selected_subject_id=subject["subject_id"], selected_session_id=session_id)
        st.rerun()


def page_subjects(db: NeuroSyncWebDB):
    st.subheader("所有檢測者")
    keyword = st.text_input("搜尋檢測者", placeholder="輸入姓名關鍵字")
    rows = db.search_subjects(keyword)

    top1, top2 = st.columns([1, 1])
    if top1.button("返回首頁", use_container_width=True):
        goto("home")
        st.rerun()
    if top2.button("新增檢測者", use_container_width=True):
        goto("register")
        st.rerun()

    st.markdown("---")
    if not rows:
        st.info("找不到檢測者資料")
        return

    for r in rows:
        sessions = db.sessions_of_subject(r["subject_id"])
        with st.container(border=True):
            a, b = st.columns([5, 1])
            with a:
                st.write(f"**{r['name']}**（{r['subject_id']}）")
                st.caption(f"{r['gender']}｜電話：{r['phone']}｜共 {len(sessions)} 筆記錄")
            with b:
                if st.button("查看", key=f"subject_{r['subject_id']}"):
                    goto("records", selected_subject_id=r["subject_id"])
                    st.rerun()


def page_records(db: NeuroSyncWebDB):
    subject_id = st.session_state.get("selected_subject_id")
    subject = db.get_subject(subject_id) if subject_id else None
    if not subject:
        st.warning("找不到檢測者")
        if st.button("返回檢測者列表"):
            goto("subjects")
            st.rerun()
        return

    st.subheader(f"{subject['name']} 的測試記錄")
    st.caption(f"{subject['subject_id']}｜{subject['gender']}｜生日：{subject['birth_date']}｜電話：{subject['phone']}")

    c1, c2, c3 = st.columns(3)
    if c1.button("返回檢測者列表", use_container_width=True):
        goto("subjects")
        st.rerun()
    if c2.button("新增測試記錄", use_container_width=True):
        goto("add_test", selected_subject_id=subject["subject_id"])
        st.rerun()
    if c3.button("返回首頁", use_container_width=True):
        goto("home")
        st.rerun()

    st.markdown("---")
    rows = db.sessions_of_subject(subject["subject_id"])
    if not rows:
        st.info("尚無測試記錄")
        return

    for r in rows:
        img_count = db.session_image_count(r["session_id"])
        with st.container(border=True):
            a, b = st.columns([5, 1])
            with a:
                st.write(f"**{r['test_date']} {r['test_time']}**")
                st.caption(f"{r['session_id']}｜{r['location']}｜{img_count} 張圖片")
            with b:
                if st.button("詳情", key=f"record_{r['session_id']}"):
                    goto("detail", selected_subject_id=subject["subject_id"], selected_session_id=r["session_id"])
                    st.rerun()


def page_detail(db: NeuroSyncWebDB):
    session_id = st.session_state.get("selected_session_id")
    subject_id = st.session_state.get("selected_subject_id")
    session = db.get_session(session_id) if session_id else None
    subject = db.get_subject(subject_id) if subject_id else None

    if not session:
        st.warning("找不到測試記錄")
        if st.button("返回首頁"):
            goto("home")
            st.rerun()
        return

    if not subject:
        subject = db.get_subject(session["subject_id"])
        st.session_state.selected_subject_id = session["subject_id"]

    st.subheader("測試記錄詳情")
    st.write(f"**檢測者：{subject['name']}（{subject['subject_id']}）**")
    st.caption(f"日期：{session['test_date']}｜時間：{session['test_time']}｜地點：{session['location']}")
    if session["note"]:
        st.info(f"備註：{session['note']}")

    c1, c2, c3 = st.columns(3)
    c1.metric("圖片數量", db.session_image_count(session_id))
    c2.metric("測試日期", session["test_date"])
    c3.metric("測試時間", session["test_time"])

    btn1, btn2, btn3 = st.columns(3)
    if btn1.button("返回此檢測者記錄", use_container_width=True):
        goto("records", selected_subject_id=subject["subject_id"])
        st.rerun()
    if btn2.button("新增測試記錄", use_container_width=True):
        goto("add_test", selected_subject_id=subject["subject_id"])
        st.rerun()
    if btn3.button("返回首頁", use_container_width=True):
        goto("home")
        st.rerun()

    st.markdown("---")
    st.subheader("腦波圖片")
    images = db.images_of_session(session_id)
    if not images:
        st.warning("此記錄尚無圖片")
        return

    cols = st.columns(4)
    for i, img in enumerate(images):
        path = img["file_path"]
        with cols[i % 4]:
            if os.path.exists(path):
                try:
                    st.image(path, caption=img["original_name"], use_container_width=True)
                except Exception:
                    st.error(f"無法載入：{img['original_name']}")
            else:
                st.error(f"檔案不存在：{img['original_name']}")


def main():
    init_db()
    init_state()
    render_topbar()
    db = NeuroSyncWebDB()

    with st.sidebar:
        st.markdown("## 導覽")
        if st.button("首頁", use_container_width=True):
            goto("home")
            st.rerun()
        if st.button("新增測試記錄", use_container_width=True):
            goto("search")
            st.rerun()
        if st.button("查詢檢測記錄", use_container_width=True):
            goto("subjects")
            st.rerun()
        st.markdown("---")
        st.caption("部署後可直接分享網址給別人使用")

    page = st.session_state.page
    if page == "home":
        page_home(db)
    elif page == "search":
        page_search(db)
    elif page == "register":
        page_register(db)
    elif page == "add_test":
        page_add_test(db)
    elif page == "subjects":
        page_subjects(db)
    elif page == "records":
        page_records(db)
    elif page == "detail":
        page_detail(db)
    else:
        goto("home")
        st.rerun()

    db.close()


if __name__ == "__main__":
    main()
