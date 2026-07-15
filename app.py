import streamlit as st
import pandas as pd
import sqlite3
from datetime import date

DB_FILE = "factory.db"

def get_conn():
    return sqlite3.connect(DB_FILE, check_same_thread=False)

def init_db():
    with get_conn() as conn:
        conn.execute("CREATE TABLE IF NOT EXISTS weavers (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT, phone TEXT, job_paisa REAL DEFAULT 0, shrinkage REAL DEFAULT 3)")
        conn.execute("CREATE TABLE IF NOT EXISTS contracts (id INTEGER PRIMARY KEY AUTOINCREMENT, cdate TEXT, cno TEXT UNIQUE, weaver_id INTEGER, quality TEXT, total_beams INTEGER, status TEXT DEFAULT 'OPEN')")
        conn.execute("CREATE TABLE IF NOT EXISTS beams (id INTEGER PRIMARY KEY AUTOINCREMENT, contract_id INTEGER, beam_no TEXT UNIQUE, step TEXT, yarn_type TEXT, warp_count TEXT, total_kgs REAL, total_ends INTEGER, length_m REAL, reed_width REAL, status TEXT DEFAULT 'READY')")
        conn.execute("CREATE TABLE IF NOT EXISTS yarn_purchases (id INTEGER PRIMARY KEY AUTOINCREMENT, pdate TEXT, yarn_type TEXT, yarn_count TEXT, qty REAL, rate REAL, amount REAL)")
        conn.execute("CREATE TABLE IF NOT EXISTS yarn_stock (id INTEGER PRIMARY KEY AUTOINCREMENT, yarn_type TEXT, yarn_count TEXT, available REAL, UNIQUE(yarn_type, yarn_count))")
        conn.execute("CREATE TABLE IF NOT EXISTS sets (id INTEGER PRIMARY KEY AUTOINCREMENT, idate TEXT, contract_id INTEGER, beam_id INTEGER, weaver_id INTEGER, ppi REAL, reed_width REAL, shrinkage REAL, expected_m REAL, job_paisa REAL, weft_count TEXT, weft_req_kg REAL, status TEXT DEFAULT 'OPEN')")
        conn.execute("CREATE TABLE IF NOT EXISTS weft_issues (id INTEGER PRIMARY KEY AUTOINCREMENT, set_id INTEGER, wdate TEXT, weft_count TEXT, qty_kg REAL)")
        conn.execute("CREATE TABLE IF NOT EXISTS receipts (id INTEGER PRIMARY KEY AUTOINCREMENT, set_id INTEGER, rdate TEXT, meters REAL, ppi REAL, weft_count TEXT, weft_used_kg REAL, amount_rs REAL, paid INTEGER DEFAULT 0)")
        conn.commit()

def q(sql, params=()):
    with get_conn() as conn:
        return pd.read_sql(sql, conn, params=params)

def run(sql, params=()):
    with get_conn() as conn:
        conn.execute(sql, params)
        conn.commit()

def weft_kg(length_m, ppi, reed_in, count):
    try:
        count = float(count)
    except Exception:
        return 0.0
    if count <= 0 or reed_in <= 0:
        return 0.0
    base = length_m * ppi * reed_in / (1693.33 * count)
    return round(base * 1.05, 2)

def job_amt(meters, ppi, paisa):
    return round(meters * ppi * paisa / 100.0, 0)

st.set_page_config(page_title="KP Textiles", page_icon="loom", layout="centered")

CSS = """
<style>
#MainMenu {visibility: hidden;}
footer {visibility: hidden;}
.stApp {background: #f4f7fb;}
.header {background: linear-gradient(120deg, #0f4c75, #3282b8); color: white; padding: 18px; border-radius: 14px; text-align: center; margin-bottom: 14px;}
.header h1 {color: white; margin: 0; font-size: 24px;}
.card {background: white; border-radius: 14px; padding: 16px; box-shadow: 0 2px 10px rgba(0,0,0,0.08); text-align: center;}
.card .lbl {color: #64748b; font-size: 13px;}
.card .val {color: #0f4c75; font-size: 26px; font-weight: 700;}
.step {background: #0f4c75; color: white; padding: 8px 14px; border-radius: 10px; font-weight: 600; display: inline-block; margin-bottom: 8px;}
.stButton button {background: #0f4c75; color: white; border-radius: 10px; width: 100%; font-weight: 600;}
.stButton button:hover {background: #3282b8;}
.biggreen {background: #16a34a; color: white; padding: 10px; border-radius: 10px; text-align: center; font-weight: 700;}
.bigred {background: #dc2626; color: white; padding: 10px; border-radius: 10px; text-align: center; font-weight: 700;}
</style>
"""
st.markdown(CSS, unsafe_allow_html=True)
st.markdown('<div class="header"><h1>🏭 KP Textiles — Weaver Manager</h1></div>', unsafe_allow_html=True)

init_db()

APP_PIN = st.secrets.get("APP_PIN", "")
if APP_PIN:
    if st.text_input("🔐 Enter PIN", type="password") != APP_PIN:
        st.warning("Enter the correct PIN")
        st.stop()

def card(col, label, value):
    col.markdown('<div class="card"><div class="lbl">' + label + '</div><div class="val">' + str(value) + '</div></div>', unsafe_allow_html=True)

def open_sets():
    return q("SELECT s.id, w.name, b.beam_no, b.reed_width, s.ppi, s.weft_count, s.job_paisa, s.expected_m, s.weft_req_kg, w.shrinkage FROM sets s JOIN weavers w ON s.weaver_id=w.id JOIN beams b ON s.beam_id=b.id WHERE s.status='OPEN'")

def set_label(r):
    return "#" + str(r["id"]) + " | " + str(r["name"]) + " | Beam " + str(r["beam_no"])

menu = st.sidebar.radio("Menu", ["🏠 Home", "① Contract", "② Warping/Sizing", "③ Issue Beam", "④ Weft Issue", "⑤ Cloth Receive", "⑥ Close Set", "👤 Weavers", "🧵 Weft Stock", "📈 Report"])

if menu == "🏠 Home":
    opens = q("SELECT COUNT(*) as v FROM sets WHERE status='OPEN'")["v"][0]
    cto = q("SELECT COUNT(*) as v FROM contracts WHERE status='OPEN'")["v"][0]
    pend = q("SELECT SUM(amount_rs) as v FROM receipts WHERE paid=0")["v"][0] or 0
    cloth = q("SELECT SUM(meters) as v FROM receipts")["v"][0] or 0
    c1, c2 = st.columns(2)
    card(c1, "Open Contracts", cto)
    card(c2, "Beams Running", opens)
    c3, c4 = st.columns(2)
    card(c3, "Cloth Received", str(round(cloth, 0)) + " m")
    card(c4, "Pending ₹", int(pend))
    st.subheader("Beams Currently With Weavers")
    os = open_sets()
    if os.empty:
        st.info("No beams running")
    else:
        rec = q("SELECT set_id, SUM(meters) as m FROM receipts GROUP BY set_id")
        m_map = dict(zip(rec["set_id"], rec["m"])) if not rec.empty else {}
        rows = []
        for _, r in os.iterrows():
            got = m_map.get(r["id"], 0) or 0
            exp = r["expected_m"] or 1
            rows.append({"Weaver": r["name"], "Beam": r["beam_no"], "Expected (m)": round(exp, 0), "Received (m)": round(got, 1), "Done %": round(got / exp * 100, 1)})
        st.dataframe(pd.DataFrame(rows), use_container_width=True)

elif menu == "① Contract":
    st.markdown('<div class="step">STEP 1 — Beam Contract</div>', unsafe_allow_html=True)
    wv = q("SELECT id, name FROM weavers")
    if wv.empty:
        st.warning("Add weaver first (👤 Weavers)")
    else:
        with st.form("contract"):
            w_map = dict(zip(wv["name"], wv["id"]))
            wsel = st.selectbox("Weaver", list(w_map.keys()))
            cno = st.text_input("Contract No (e.g. C-2025-01)")
            qual = st.text_input("Fabric Quality / Sort (e.g. Shirting 40x40)")
            nbeam = st.number_input("Total Beams (Set)", min_value=1, step=1)
            if st.form_submit_button("Save Contract"):
                if not cno:
                    st.error("Enter contract number")
                else:
                    try:
                        run("INSERT INTO contracts (cdate,cno,weaver_id,quality,total_beams) VALUES (?,?,?,?,?)", (str(date.today()), cno.strip(), int(w_map[wsel]), qual.strip(), int(nbeam)))
                        st.success("Contract " + cno + " saved")
                        st.rerun()
                    except sqlite3.IntegrityError:
                        st.error("Contract number already exists")
    cdf = q("SELECT c.id, c.cno, w.name, c.quality, c.total_beams, c.status FROM contracts c JOIN weavers w ON c.weaver_id=w.id ORDER BY c.id DESC")
    if not cdf.empty:
        cnt = q("SELECT contract_id, COUNT(*) as n FROM sets GROUP BY contract_id")
        c_map = dict(zip(cnt["contract_id"], cnt["n"])) if not cnt.empty else {}
        cdf["Issued"] = cdf["id"].map(lambda x: int(c_map.get(x, 0) or 0))
        cdf["Balance"] = cdf["total_beams"] - cdf["Issued"]
        st.dataframe(cdf[["cno", "name", "quality", "total_beams", "Issued", "Balance", "status"]], use_container_width=True)

elif menu == "② Warping/Sizing":
    st.markdown('<div class="step">STEP 2 — Warping / Sizing</div>', unsafe_allow_html=True)
    cdf = q("SELECT id, cno FROM contracts WHERE status='OPEN'")
    if cdf.empty:
        st.warning("Create a contract first")
    else:
        with st.form("warping"):
            c_map = dict(zip(cdf["cno"], cdf["id"]))
            csel = st.selectbox("Contract", list(c_map.keys()))
            bno = st.text_input("Beam No (e.g. B-11)")
            step = st.selectbox("Process", ["WARPING", "SIZING"])
            ytype = st.text_input("Type of Yarn (e.g. Cotton / Polyester)")
            wcount = st.text_input("Warp Count (e.g. 40s)")
            tkgs = st.number_input("Total Kgs", min_value=0.0)
            tends = st.number_input("Total Ends", min_value=0, step=100)
            blen = st.number_input("Warp Length (m)", min_value=0.0)
            reed = st.number_input("Reed Width (inch)", min_value=0.0)
            if st.form_submit_button("Save Beam"):
                if not bno or blen <= 0:
                    st.error("Enter beam number and length")
                else:
                    try:
                        run("INSERT INTO beams (contract_id,beam_no,step,yarn_type,warp_count,total_kgs,total_ends,length_m,reed_width) VALUES (?,?,?,?,?,?,?,?,?)", (int(c_map[csel]), bno.strip(), step, ytype.strip(), wcount.strip(), tkgs, tends, blen, reed))
                        st.success("Beam " + bno + " READY")
                        st.rerun()
                    except sqlite3.IntegrityError:
                        st.error("Beam number already exists")
    bdf = q("SELECT b.id, c.cno, b.beam_no, b.step, b.yarn_type, b.total_kgs, b.total_ends, b.length_m, b.status FROM beams b JOIN contracts c ON b.contract_id=c.id ORDER BY b.id DESC")
    if not bdf.empty:
        st.dataframe(bdf, use_container_width=True)

elif menu == "③ Issue Beam":
    st.markdown('<div class="step">STEP 3 — Issue Beam to Weaver</div>', unsafe_allow_html=True)
    cdf = q("SELECT c.id, c.cno, c.total_beams, w.name, w.job_paisa, w.shrinkage FROM contracts c JOIN weavers w ON c.weaver_id=w.id WHERE c.status='OPEN'")
    if cdf.empty:
        st.warning("Create a contract first")
    else:
        cnt = q("SELECT contract_id, COUNT(*) as n FROM sets GROUP BY contract_id")
        c_map_used = dict(zip(cnt["contract_id"], cnt["n"])) if not cnt.empty else {}
        valid = cdf[cdf["id"].map(lambda x: cdf[cdf["id"] == x]["total_beams"].iloc[0] - int(c_map_used.get(x, 0) or 0) > 0)]
        if valid.empty:
            st.warning("All contract beams already issued")
        else:
            csel = st.selectbox("Contract", list(valid["cno"]))
            crow = valid[valid["cno"] == csel].iloc[0]
            bal = crow["total_beams"] - int(c_map_used.get(crow["id"], 0) or 0)
            st.info("Weaver: " + crow["name"] + " | Balance beams in contract: " + str(bal))
            beams = q("SELECT id, beam_no, length_m, reed_width FROM beams WHERE contract_id=? AND status='READY'", (int(crow["id"]),))
            if beams.empty:
                st.warning("No READY beams — do Warping/Sizing first")
            else:
                with st.form("issuebeam"):
                    b_map = dict(zip(beams["beam_no"], beams["id"]))
                    bsel = st.selectbox("Beam", list(b_map.keys()))
                    brow = beams[beams["beam_no"] == bsel].iloc[0]
                    st.caption("Warp length: " + str(brow["length_m"]) + " m")
                    reed = st.number_input("Reed Space (inch) — enter manually", min_value=0.0, value=float(brow["reed_width"] or 0))
                    shrink = st.number_input("Shrinkage % (cloth receivable)", min_value=0.0, max_value=25.0, value=float(crow["shrinkage"]))
                    ppi = st.number_input("Pick (PPI)", min_value=0.0)
                    jp = st.number_input("Job Rate (paisa per pick)", min_value=0.0, value=float(crow["job_paisa"]))
                    wf = q("SELECT yarn_count FROM yarn_stock WHERE yarn_type='WEFT' AND available > 0")
                    if wf.empty:
                        st.error("Buy weft first (🧵 Weft Stock)")
                    wcount = st.selectbox("Weft Count", wf["yarn_count"].tolist()) if not wf.empty else ""
                    exp_m = round(brow["length_m"] * (1 - shrink / 100), 1)
                    req = weft_kg(exp_m, ppi, reed, wcount) if wcount else 0
                    st.markdown('<div class="biggreen">Cloth Receivable: ' + str(exp_m) + ' m &nbsp;|&nbsp; Weft Required (+5%): ' + str(req) + ' kg</div>', unsafe_allow_html=True)
                    if st.form_submit_button("Issue Set to Weaver"):
                        if ppi <= 0 or reed <= 0:
                            st.error("Enter pick (PPI) and reed space")
                        else:
                            wid = q("SELECT weaver_id as v FROM contracts WHERE id=?", (int(crow["id"]),))["v"][0]
                            run("INSERT INTO sets (idate,contract_id,beam_id,weaver_id,ppi,reed_width,shrinkage,expected_m,job_paisa,weft_count,weft_req_kg) VALUES (?,?,?,?,?,?,?,?,?,?,?)", (str(date.today()), int(crow["id"]), int(b_map[bsel]), int(wid), ppi, reed, shrink, exp_m, jp, wcount, req))
                            run("UPDATE beams SET status='ISSUED' WHERE id=?", (int(b_map[bsel]),))
                            st.success("Beam " + bsel + " issued. Cloth receivable: " + str(exp_m) + " m")
                            st.rerun()

elif menu == "④ Weft Issue":
    st.markdown('<div class="step">STEP 4 — Weft Issue</div>', unsafe_allow_html=True)
    os = open_sets()
    if os.empty:
        st.info("No open sets")
    else:
        labels = {set_label(r): r["id"] for _, r in os.iterrows()}
        sel = st.selectbox("Select Set", list(labels.keys()))
        sid = labels[sel]
        srow = os[os["id"] == sid].iloc[0]
        issued = q("SELECT SUM(qty_kg) as v FROM weft_issues WHERE set_id=?", (sid,))["v"][0] or 0
        c1, c2 = st.columns(2)
        card(c1, "Weft Required (+5%)", str(srow["weft_req_kg"]) + " kg")
        card(c2, "Issued So Far", str(round(issued, 2)) + " kg")
        balw = round((srow["weft_req_kg"] or 0) - issued, 2)
        st.caption("Balance required: " + str(balw) + " kg")
        with st.form("weftissue"):
            wcount = st.text_input("Weft Count", value=str(srow["weft_count"]))
            qty = st.number_input("Quantity to Issue (kg)", min_value=0.0)
            if st.form_submit_button("Issue Weft"):
                if qty <= 0:
                    st.error("Enter quantity")
                else:
                    stock = q("SELECT available as v FROM yarn_stock WHERE yarn_type='WEFT' AND yarn_count=?", (wcount,))
                    av = stock["v"][0] if not stock.empty else 0
                    if qty > av:
                        st.error("Only " + str(round(av, 1)) + " kg " + wcount + " in stock")
                    else:
                        run("INSERT INTO weft_issues (set_id,wdate,weft_count,qty_kg) VALUES (?,?,?,?)", (sid, str(date.today()), wcount, qty))
                        run("UPDATE yarn_stock SET available = available - ? WHERE yarn_type='WEFT' AND yarn_count=?", (qty, wcount))
                        st.success("Issued " + str(qty) + " kg " + wcount)
                        st.rerun()
        wh = q("SELECT wdate as Date, weft_count as Count, qty_kg as Kg FROM weft_issues WHERE set_id=? ORDER BY id DESC", (sid,))
        if not wh.empty:
            st.dataframe(wh, use_container_width=True)

elif menu == "⑤ Cloth Receive":
    st.markdown('<div class="step">STEP 5 — Cloth Receiving</div>', unsafe_allow_html=True)
    os = open_sets()
    if os.empty:
        st.info("No open sets")
    else:
        labels = {set_label(r): r["id"] for _, r in os.iterrows()}
        sel = st.selectbox("Select Set", list(labels.keys()))
        sid = labels[sel]
        srow = os[os["id"] == sid].iloc[0]
        with st.form("recpt"):
            meters = st.number_input("Cloth Received (m)", min_value=0.0)
            ppi_act = st.number_input("Actual Pick (type manually)", min_value=0.0, value=float(srow["ppi"]))
            reed = st.number_input("Reed Space (inch) — type manually", min_value=0.0, value=float(srow["reed_width"] or 0))
            wcount = st.text_input("Weft Count", value=str(srow["weft_count"]))
            wused = weft_kg(meters, ppi_act, reed, wcount) if meters > 0 else 0
            amt = job_amt(meters, ppi_act, srow["job_paisa"]) if meters > 0 else 0
            st.markdown('<div class="biggreen">Weft Used (+5%): ' + str(wused) + ' kg &nbsp;|&nbsp; Job Amount: Rs ' + str(int(amt)) + '</div>', unsafe_allow_html=True)
            if st.form_submit_button("Save Cloth Receipt"):
                if meters <= 0 or reed <= 0:
                    st.error("Enter meters and reed space")
                else:
                    run("INSERT INTO receipts (set_id,rdate,meters,ppi,weft_count,weft_used_kg,amount_rs) VALUES (?,?,?,?,?,?,?)", (sid, str(date.today()), meters, ppi_act, wcount, wused, amt))
                    st.success("Saved: " + str(meters) + " m | Weft used " + str(wused) + " kg | Rs " + str(int(amt)))
                    st.rerun()
        rh = q("SELECT rdate as Date, meters as Meters, ppi as Pick, weft_used_kg as 'Weft Used kg', amount_rs as 'Amount Rs' FROM receipts WHERE set_id=? ORDER BY id DESC", (sid,))
        if not rh.empty:
            st.dataframe(rh, use_container_width=True)
        tot_r = q("SELECT SUM(meters) as v FROM receipts WHERE set_id=?", (sid,))["v"][0] or 0
        st.caption("Total received on this set: " + str(round(tot_r, 1)) + " m of " + str(round(srow["expected_m"], 0)) + " m expected")

elif menu == "⑥ Close Set":
    st.markdown('<div class="step">STEP 6 — Close Set (Final Settlement)</div>', unsafe_allow_html=True)
    os = open_sets()
    if os.empty:
        st.info("No open sets")
    else:
        labels = {set_label(r): r["id"] for _, r in os.iterrows()}
        sel = st.selectbox("Select Set to Close", list(labels.keys()))
        sid = labels[sel]
        srow = os[os["id"] == sid].iloc[0]
        tm = q("SELECT SUM(meters) as v FROM receipts WHERE set_id=?", (sid,))["v"][0] or 0
        tamt = q("SELECT SUM(amount_rs) as v FROM receipts WHERE set_id=?", (sid,))["v"][0] or 0
        tused = q("SELECT SUM(weft_used_kg) as v FROM receipts WHERE set_id=?", (sid,))["v"][0] or 0
        tissued = q("SELECT SUM(qty_kg) as v FROM weft_issues WHERE set_id=?", (sid,))["v"][0] or 0
        wdiff = round(tissued - tused, 2)
        c1, c2 = st.columns(2)
        card(c1, "Expected", str(round(srow["expected_m"], 0)) + " m")
        card(c2, "Received", str(round(tm, 1)) + " m")
        c3, c4 = st.columns(2)
        card(c3, "Job Amount", "Rs " + str(int(tamt)))
        card(c4, "Shrinkage", str(srow["shrinkage"]) + "%")
        st.write("")
        if wdiff >= 0:
            st.markdown('<div class="biggreen">Weft Issued: ' + str(round(tissued, 2)) + ' kg | Weft Used (+5%): ' + str(round(tused, 2)) + ' kg | Returnable: ' + str(wdiff) + ' kg</div>', unsafe_allow_html=True)
        else:
            st.markdown('<div class="bigred">Weft Issued: ' + str(round(tissued, 2)) + ' kg | Weft Used (+5%): ' + str(round(tused, 2)) + ' kg | Over-used: ' + str(abs(wdiff)) + ' kg</div>', unsafe_allow_html=True)
        paid = st.checkbox("Full Payment Done to Weaver")
        if st.button("🔒 CLOSE THIS SET"):
            run("UPDATE sets SET status='CLOSED' WHERE id=?", (sid,))
            run("UPDATE receipts SET paid=? WHERE set_id=?", (1 if paid else 0, sid))
            bid = q("SELECT beam_id as v FROM sets WHERE id=?", (sid,))["v"][0]
            run("UPDATE beams SET status='CLOSED' WHERE id=?", (int(bid),))
            st.success("Set closed. Payment: Rs " + str(int(tamt)) + (" (PAID)" if paid else " (PENDING)"))
            st.rerun()

elif menu == "👤 Weavers":
    st.markdown('<div class="step">Weaver Master</div>', unsafe_allow_html=True)
    with st.form("weaver"):
        wname = st.text_input("Name")
        wphone = st.text_input("Phone")
        jp = st.number_input("Job Rate (paisa per pick)", min_value=0.0)
        shr = st.number_input("Default Shrinkage % (warp column)", min_value=0.0, max_value=25.0, value=3.0)
        if st.form_submit_button("Save Weaver"):
            if not wname:
                st.error("Enter name")
            else:
                run("INSERT INTO weavers (name,phone,job_paisa,shrinkage) VALUES (?,?,?,?)", (wname.strip(), wphone.strip(), jp, shr))
                st.success("Weaver saved")
                st.rerun()
    wdf = q("SELECT name as Name, phone as Phone, job_paisa as 'Paisa/Pick', shrinkage as 'Shrinkage %' FROM weavers")
    if wdf.empty:
        st.info("No weavers yet")
    else:
        st.dataframe(wdf, use_container_width=True)

elif menu == "🧵 Weft Stock":
    st.markdown('<div class="step">Weft Yarn Purchase & Stock</div>', unsafe_allow_html=True)
    with st.form("yarn"):
        ycount = st.text_input("Weft Count (e.g. 40s)")
        yqty = st.number_input("Quantity (kg)", min_value=0.0)
        yrate = st.number_input("Rate (Rs/kg)", min_value=0.0)
        if st.form_submit_button("Save Purchase"):
            if not ycount or yqty <= 0:
                st.error("Enter count and quantity")
            else:
                run("INSERT INTO yarn_purchases (pdate,yarn_type,yarn_count,qty,rate,amount) VALUES (?,?,?,?,?,?)", (str(date.today()), "WEFT", ycount.strip(), yqty, yrate, yqty * yrate))
                run("INSERT INTO yarn_stock (yarn_type,yarn_count,available) VALUES (?,?,?) ON CONFLICT(yarn_type,yarn_count) DO UPDATE SET available = available + excluded.available", ("WEFT", ycount.strip(), yqty))
                st.success("Saved " + str(yqty) + " kg " + ycount)
                st.rerun()
    stk = q("SELECT yarn_count as Count, available as 'Stock (kg)' FROM yarn_stock")
    if stk.empty:
        st.info("No stock yet")
    else:
        st.dataframe(stk, use_container_width=True)

elif menu == "📈 Report":
    st.markdown('<div class="step">Weaver-wise Job Work Report</div>', unsafe_allow_html=True)
    rep = q("SELECT w.name as Weaver, COUNT(DISTINCT s.id) as Sets, SUM(r.meters) as 'Cloth (m)', SUM(r.amount_rs) as 'Job Rs', SUM(CASE WHEN r.paid=0 THEN r.amount_rs ELSE 0 END) as 'Pending Rs' FROM sets s JOIN weavers w ON s.weaver_id=w.id LEFT JOIN receipts r ON r.set_id=s.id GROUP BY w.name")
    if rep.empty:
        st.info("No data yet")
    else:
        st.dataframe(rep, use_container_width=True)
        pend = rep["Pending Rs"].sum() or 0
        tot = rep["Job Rs"].sum() or 0
        c1, c2 = st.columns(2)
        card(c1, "Total Job Work", "Rs " + str(int(tot)))
        card(c2, "Total Pending", "Rs " + str(int(pend)))
