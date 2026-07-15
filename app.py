
import streamlit as st
import pandas as pd
import sqlite3
from datetime import date

DB_FILE = "textile.db"

# ---------------- DATABASE ----------------
def get_conn():
    return sqlite3.connect(DB_FILE, check_same_thread=False)

def init_db():
    with get_conn() as conn:
        conn.execute("""CREATE TABLE IF NOT EXISTS weavers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT, phone TEXT, rate REAL DEFAULT 0)""")
        conn.execute("""CREATE TABLE IF NOT EXISTS yarn_purchases (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            pdate TEXT, yarn_type TEXT, yarn_count TEXT,
            qty REAL, rate REAL, amount REAL)""")
        conn.execute("""CREATE TABLE IF NOT EXISTS yarn_stock (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            yarn_type TEXT, yarn_count TEXT, available REAL,
            UNIQUE(yarn_type, yarn_count))""")
        conn.execute("""CREATE TABLE IF NOT EXISTS beams (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            beam_no TEXT UNIQUE, bdate TEXT, warp_count TEXT,
            ends INTEGER, length REAL, weight REAL,
            status TEXT DEFAULT 'READY')""")
        conn.execute("""CREATE TABLE IF NOT EXISTS issues (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            idate TEXT, weaver_id INTEGER, beam_id INTEGER,
            weft_count TEXT, weft_qty REAL, expected_m REAL,
            status TEXT DEFAULT 'ISSUED',
            rdate TEXT, received_m REAL, defects REAL,
            payment REAL, paid INTEGER DEFAULT 0)""")
        conn.commit()

def q(sql, params=()):
    with get_conn() as conn:
        return pd.read_sql(sql, conn, params=params)

def run(sql, params=()):
    with get_conn() as conn:
        conn.execute(sql, params)
        conn.commit()

# ---------------- APP SETUP ----------------
st.set_page_config(page_title="KP Textile Tracker", page_icon="🏭")
init_db()

# Optional PIN lock (set APP_PIN in Streamlit Secrets later)
APP_PIN = st.secrets.get("APP_PIN", "")
if APP_PIN:
    if st.text_input("🔐 Enter PIN", type="password") != APP_PIN:
        st.warning("Enter the correct PIN to continue")
        st.stop()

st.title("🏭 Textile Weaver Tracker")

menu = st.sidebar.radio("Menu", [
    "📊 Dashboard", "🧶 Yarn", "👤 Weavers", "⚙️ Beams",
    "📤 Issue", "📥 Receive", "💰 Payments"
])

# ---------------- DASHBOARD ----------------
if menu == "📊 Dashboard":
    warp = q("SELECT SUM(available) as v FROM yarn_stock WHERE yarn_type='WARP'")["v"][0] or 0
    weft = q("SELECT SUM(available) as v FROM yarn_stock WHERE yarn_type='WEFT'")["v"][0] or 0
    beams_out = q("SELECT COUNT(*) as v FROM issues WHERE status='ISSUED'")["v"][0]
    pending = q("SELECT SUM(payment) as v FROM issues WHERE status='RECEIVED' AND paid=0")["v"][0] or 0

    c1, c2 = st.columns(2)
    c1.metric("Warp Stock", f"{warp:.1f} kg")
    c2.metric("Weft Stock", f"{weft:.1f} kg")
    c3, c4 = st.columns(2)
    c3.metric("Beams with Weavers", beams_out)
    c4.metric("Pending Payment", f"₹{pending:.0f}")

    st.subheader("Recent Activity")
    df = q("""SELECT i.id as ID, w.name as Weaver, b.beam_no as Beam,
              i.idate as Date, i.status as Status
              FROM issues i JOIN weavers w ON i.weaver_id=w.id
              JOIN beams b ON i.beam_id=b.id ORDER BY i.id DESC LIMIT 10""")    if not df.empty:
        st.dataframe(df, use_container_width=True)
    else:
        st.info("No activity yet")
    

# ---------------- YARN ----------------
elif menu == "🧶 Yarn":
    st.subheader("Add Yarn Purchase")
    with st.form("yarn"):
        ytype = st.selectbox("Type", ["WARP", "WEFT"])
        ycount = st.text_input("Count (e.g. 40s)")
        yqty = st.number_input("Quantity (kg)", min_value=0.0)
        yrate = st.number_input("Rate (₹/kg)", min_value=0.0)
        if st.form_submit_button("Save Purchase"):
            if not ycount or yqty <= 0:
                st.error("Enter count and quantity")
            else:
                run("INSERT INTO yarn_purchases (pdate,yarn_type,yarn_count,qty,rate,amount) VALUES (?,?,?,?,?,?)",
                    (str(date.today()), ytype, ycount.strip(), yqty, yrate, yqty*yrate))
                run("""INSERT INTO yarn_stock (yarn_type,yarn_count,available) VALUES (?,?,?)
                       ON CONFLICT(yarn_type,yarn_count)
                       DO UPDATE SET available = available + excluded.available""",
                    (ytype, ycount.strip(), yqty))
                st.success(f"Saved: {yqty} kg {ycount} ({ytype}) — ₹{yqty*yrate:.0f}")
                st.rerun()
    st.subheader("Current Stock")
    st.dataframe(q("SELECT yarn_type as Type, yarn_count as Count, available as 'Available (kg)' FROM yarn_stock"), use_container_width=True)

# ---------------- WEAVERS ----------------
elif menu == "👤 Weavers":
    st.subheader("Add Weaver")
    with st.form("weaver"):
        wname = st.text_input("Name")
        wphone = st.text_input("Phone")
        wrate = st.number_input("Rate (₹ per meter)", min_value=0.0)
        if st.form_submit_button("Save Weaver"):
            if not wname:
                st.error("Enter name")
            else:
                run("INSERT INTO weavers (name,phone,rate) VALUES (?,?,?)", (wname.strip(), wphone.strip(), wrate))
                st.success(f"Weaver '{wname}' saved")
                st.rerun()
    st.dataframe(q("SELECT id as ID, name as Name, phone as Phone, rate as 'Rate ₹/m' FROM weavers"), use_container_width=True)

# ---------------- BEAMS ----------------
elif menu == "⚙️ Beams":
    st.subheader("Prepare Beam")
    with st.form("beam"):
        bno = st.text_input("Beam Number (e.g. B-101)")
        bcount = st.text_input("Warp Count (e.g. 40s)")
        bends = st.number_input("Total Ends", min_value=0, step=100)
        blen = st.number_input("Length (meters)", min_value=0.0)
        bwt = st.number_input("Weight (kg)", min_value=0.0)
        if st.form_submit_button("Save Beam"):
            if not bno:
                st.error("Enter beam number")
            else:
                try:
                    run("INSERT INTO beams (beam_no,bdate,warp_count,ends,length,weight) VALUES (?,?,?,?,?,?)",
                        (bno.strip(), str(date.today()), bcount.strip(), bends, blen, bwt))
                    st.success(f"Beam '{bno}' is READY")
                    st.rerun()
                except sqlite3.IntegrityError:
                    st.error("Beam number already exists!")
    st.dataframe(q("SELECT id as ID, beam_no as Beam, length as 'Length (m)', status as Status FROM beams ORDER BY id DESC"), use_container_width=True)

# ---------------- ISSUE ----------------
elif menu == "📤 Issue":
    weavers = q("SELECT id, name, rate FROM weavers")
    beams = q("SELECT id, beam_no, length FROM beams WHERE status='READY'")
    weft = q("SELECT yarn_count, available FROM yarn_stock WHERE yarn_type='WEFT' AND available > 0")

    if weavers.empty:
        st.warning("Add a weaver first (👤 Weavers)")
    elif beams.empty:
        st.warning("No READY beams (⚙️ Beams)")
    elif weft.empty:
        st.warning("No weft yarn in stock (🧶 Yarn)")
    else:
        with st.form("issue"):
            w_map = dict(zip(weavers["name"], weavers["id"]))
            b_map = dict(zip(beams["beam_no"], beams["id"]))
            wf_map = dict(zip(weft["yarn_count"], weft["available"]))
            wsel = st.selectbox("Weaver", list(w_map.keys()))
            bsel = st.selectbox("Beam", list(b_map.keys()))
            wfsel = st.selectbox("Weft Count", list(wf_map.keys()))
            st.caption(f"Available weft: {wf_map[wfsel]:.1f} kg")
            wqty = st.number_input("Weft to Issue (kg)", min_value=0.0)
            exp = st.number_input("Expected Cloth (m)", min_value=0.0,
                                  value=float(beams[beams["beam_no"]==bsel]["length"].iloc[0]))
            if st.form_submit_button("Issue to Weaver"):
                if wqty <= 0:
                    st.error("Enter weft quantity")
                elif wqty > wf_map[wfsel]:
                    st.error("Not enough weft in stock!")
                else:
                    run("""INSERT INTO issues (idate,weaver_id,beam_id,weft_count,weft_qty,expected_m)
                           VALUES (?,?,?,?,?,?)""",
                        (str(date.today()), int(w_map[wsel]), int(b_map[bsel]), wfsel, wqty, exp))
                    run("UPDATE beams SET status='ISSUED' WHERE id=?", (int(b_map[bsel]),))
                    run("UPDATE yarn_stock SET available = available - ? WHERE yarn_type='WEFT' AND yarn_count=?",
                        (wqty, wfsel))
                    st.success(f"✅ Beam {bsel} issued to {wsel}")
                    st.rerun()

# ---------------- RECEIVE ----------------
elif menu == "📥 Receive":
    active = q("""SELECT i.id, w.name, w.rate, b.beam_no, i.expected_m
                  FROM issues i JOIN weavers w ON i.weaver_id=w.id
                  JOIN beams b ON i.beam_id=b.id WHERE i.status='ISSUED'""")
    if active.empty:
        st.info("No pending issues. All cloth received.")
    else:
        labels = {f"#{r['id']} | {r['name']} | Beam {r['beam_no']}": r['id'] for _, r in active.iterrows()}
        with st.form("receive"):
            sel = st.selectbox("Select Issue", list(labels.keys()))
            rec = st.number_input("Cloth Received (meters)", min_value=0.0)
            defects = st.number_input("Defective Meters", min_value=0.0)
            if st.form_submit_button("Receive Cloth"):
                iid = labels[sel]
                row = active[active["id"] == iid].iloc[0]
                good_m = max(rec - defects, 0)
                payment = good_m * row["rate"]
                loss_pct = ((row["expected_m"] - rec) / row["expected_m"] * 100) if row["expected_m"] else 0
                run("""UPDATE issues SET status='RECEIVED', rdate=?, received_m=?, defects=?, payment=?
                       WHERE id=?""", (str(date.today()), rec, defects, payment, iid))
                beam_id = q("SELECT beam_id as v FROM issues WHERE id=?", (iid,))["v"][0]
                run("UPDATE beams SET status='READY' WHERE id=?", (int(beam_id),))
                st.success(f"✅ Received {rec} m | Good: {good_m} m | Loss: {loss_pct:.1f}% | Payment: ₹{payment:.0f}")
                st.rerun()

# ---------------- PAYMENTS ----------------
elif menu == "💰 Payments":
    st.subheader("Weaver Payment Ledger")
    df = q("""SELECT i.id as ID, w.name as Weaver, i.rdate as Date,
              i.received_m as Meters, i.payment as 'Amount ₹',
              CASE WHEN i.paid=1 THEN '✅ PAID' ELSE '⏳ PENDING' END as Status
              FROM issues i JOIN weavers w ON i.weaver_id=w.id
              WHERE i.status='RECEIVED' ORDER BY i.id DESC""")
    if df.empty:
        st.info("No payments yet")
    else:
        st.dataframe(df, use_container_width=True)
        st.subheader("Mark Payment")
        labels = {f"#{r['ID']} | {r['Weaver']} | ₹{r['Amount ₹']:.0f} | {r['Status']}": r['ID'] for _, r in df.iterrows()}
        sel = st.selectbox("Select Record", list(labels.keys()))
        cur_paid = q("SELECT paid as v FROM issues WHERE id=?", (labels[sel],))["v"][0]
        btn = "💵 Mark as PAID" if cur_paid == 0 else "↩️ Mark as PENDING"
        if st.button(btn):
            run("UPDATE issues SET paid=? WHERE id=?", (1 if cur_paid == 0 else 0, labels[sel]))
            st.rerun()
        st.metric("Total Pending", f"₹{q('SELECT SUM(payment) as v FROM issues WHERE status=\'RECEIVED\' AND paid=0')['v'][0] or 0:.0f}")




#
