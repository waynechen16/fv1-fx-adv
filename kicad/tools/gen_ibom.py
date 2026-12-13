"""Interactive HTML BOMs for both boards -> docs/bom/FV1_Front_ibom.html, FV1_Main_ibom.html
(run with KiCad's own python3; add `front` or `main` to make only one). Same page as Buchla Historic 258/tools/gen_ibom.py.

Uses the InteractiveHtmlBom plugin installed for KiCad 7 (v2.8), patched in a temp dir (the installed plugin is not touched).
The schematic has no Part / Note fields: they are filled in here (PART / NOTE below). A "Fit" field says who fits each
part: "JLCPCB" for the SMD parts in fab/<board>/<board>_CPL.csv (made by export_fab.py), except HAND; "hand" for the rest
and every through-hole part. DNP parts are left off the page. Checkboxes Sourced and Placed.
"JLCPCB Quote" / "Unit price" come from docs/bom/<board>_jlc_quote.csv once a JLCPCB cart has been read
(columns LCSC, Designator, Qty ordered, Ext. Price USD; CART below); until then they are empty and "Unit price" can be typed
in on the page. "Total" = Unit price x Quantity is worked out on the page and the header bar adds up the price of one board.
"Sourced website" is filled in on the page; its Save button (tools/ibom_user.js) downloads the page with the ticks, the prices
and the websites written into it. Run it again whenever a board or the CPL changes."""
import csv, html, json, os, pathlib, re, shutil, subprocess, sys, tempfile
import xml.etree.ElementTree as ET

KICAD = pathlib.Path(__file__).resolve().parents[1]
ROOT = KICAD.parent
CLI = "/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"
PLUGIN = pathlib.Path.home() / "Documents/KiCad/7.0/3rdparty/plugins/org_openscopeproject_InteractiveHtmlBom"
BOARDS = {"front": "FV1_Front", "main": "FV1_Main"}
# JLCPCB quotes read 2026-12-06 (Quote & Order page, 5 boards, standard PCBA, bottom side, edge rails by JLCPCB);
# parts per line in docs/bom/<board>_jlc_quote.csv. Not saved to the cart.
CART = {"front": {"date": "2026-12-06", "boards": 5, "pcb": 7.70, "pcba": 82.39, "feeders": 38.75},
        "main": {"date": "2026-12-06", "boards": 5, "pcb": 7.70, "pcba": 88.66, "feeders": 41.85}}
# SMD, but fitted by hand: not stocked at LCSC, a module, or on the top side of the front board (saves two-sided PCBA)
HAND = {"U3": "FV-1 不在 LCSC：自購（Spin / 代理商）後手焊",
        "U7": "城堡孔模組：自購後手焊",
        "J13": "前板正面 SMD，1.0 mm 腳距：淘寶「立式贴片 13.1H」，LCSC 無同款；先焊 16 腳，再從背面焊 4 支外殼腳",
        "R109": "前板正面，LCD_SCK 33Ω 源端串阻（U7 GP22 正對面）：裝顯示模組前手焊",
        "R110": "前板正面，LCD_MOSI 33Ω 源端串阻（U7 GP23 正對面）：裝顯示模組前手焊"}
HAND["SW3"] = "LCSC 缺貨（報價時庫存不足 5 顆）：自購 TL3342 手焊"
LOWSTOCK = {"Y1": "JLCPCB 標為「加工困難」：下單後人工審核，可能加收費用"}

# Part: what to buy, by value / footprint
def part(value, fp):
    v = value.lower()
    m = re.search(r"_(0402|0603|0805|1206)_", fp)
    size = m.group(1) if m else ""
    if fp.startswith("R_"):
        return f"{size} 厚膜 1%"
    if fp.startswith("C_"):
        if "c0g" in v: return f"{size} MLCC C0G 50V"
        if "x7r" in v: return f"{size} MLCC X7R 25V"
        uf = re.match(r"([\d.]+)u", v)
        return f"{size} MLCC X7R 50V" if not uf else f"{size} MLCC X5R/X7R 25V"
    if fp.startswith("CP_Elec"):
        return "鋁電解 SMD 5x5.4"
    table = [("SS14", "SS14 蕭特基 1A 40V（SMA）"), ("1N5819WS", "JSMSEMI 1N5819WS S4 蕭特基 350mA 40V（SOD-323）"),
             ("BAT54SLT1G", "onsemi BAT54SLT1G 雙蕭特基（SOT-23）"), ("BAT54S", "BAT54S 雙蕭特基（SOT-23）"), ("1N4148W", "1N4148W（SOD-123）"),
             ("MMBT3904", "MMBT3904 NPN（SOT-23）"), ("AO3401A", "AO3401A P-MOS（SOT-23）"), ("USBLC6", "USBLC6-2SC6 ESD"),
             ("L78M05", "ST L78M05CDT（DPAK）"), ("AP2112K", "Diodes AP2112K-3.3TRG1"), ("ADP150", "ADI ADP150AUJZ-3.3-R7"), ("FV-1", "Spin Semiconductor FV-1（SOIC-28W）"),
             ("TL074CDR", "TI TL074CDR SOIC-14"), ("TL072IDR", "TI TL072IDR SOIC-8"), ("TL074", "TL074 SOIC-14"), ("TL072", "TL072 SOIC-8"), ("24LC32", "Microchip 24LC32A SOIC-8"),
             ("FC-135", "Epson FC-135 32.768 kHz CL 12.5 pF"), ("RP2350B", "Spotpear RP2350B-MINI-A（無 PSRAM）"),
             ("USB-C", "SHOU HAN 立式 USB-C 16P"), ("EC11E", "Alps EC11E 帶按鍵編碼器（20 mm 軸）"),
             ("B50k dual", "Alps RK09L 雙聯 B50k"), ("B10k", "RV09 B10k 短柄"), ("TL1105", "E-Switch TL1105 面板按鍵"),
             ("TL3342", "E-Switch TL3342 SMD 按鍵"), ("LED", "3 mm LED"), ("Eurorack", "2x5 2.54 mm 牛角座")]
    for k, p in table:
        if k.lower() in v or k.lower() in fp.lower():
            return p
    if "Jack_3.5mm" in fp: return "Thonkiconn PJ398SM（QingPu WQP）"
    if fp.startswith("PinSocket"): return "2.54 mm 排母"
    if fp.startswith("PinHeader"): return "2.54 mm 排針"
    return ""

# Where a hand-bought part was sourced: board -> {ref: URL(s)}. Shown in the "Sourced website" column as the default;
# a URL typed on the page (kept in the browser / the saved copy) takes its place for that ref.
SOURCE = {"front": {"J13": "https://item.taobao.com/item.htm?id=944452747359"},  # 华源芯 TYPE-C 16P 立式（选 立式贴片 13.1H）
          "main": {"Y1": "https://item.taobao.com/item.htm?id=764924288563&skuId=6113942246153"}}  # 爱普生陶瓷（12.5PF）: Epson FC-135 12.5 pF 20 ppm

# LCSC part numbers, shared with export_fab.py: (Value, Footprint) -> (LCSC, library type, MPN)
with open(pathlib.Path(__file__).with_name("lcsc_map.csv"), newline="") as _f:
    LCSC = {(r["Value"], r["Footprint"]): (r["LCSC"], r["Library"], r["MPN"]) for r in csv.DictReader(_f)}


def part_lcsc(value, fp):
    base = part(value, fp)
    if (value, fp) not in LCSC:
        return base
    c, lib, mpn = LCSC[(value, fp)]
    return f"{base}｜LCSC {c}（{lib}）{mpn}"


NOTE = {"R7": "I²C 上拉，必焊", "R8": "I²C 上拉，必焊",
        "R101": "跨板數位線限流", "R102": "跨板數位線限流", "R103": "跨板數位線限流", "R104": "跨板數位線限流", "R105": "跨板數位線限流",
        "D101": "FV-1 輸入箝位", "D102": "FV-1 輸入箝位", "D103": "TRIG 反向保護，陰極接 TRIG_B",
        "C19": "晶振 X2 負載，必須 C0G", "Y1": "CL 12.5 pF",
        "U1": "約 1 W，背面大面積鋪銅散熱", "J1": "pin 1 = -12V（紅線）",
        "D1": "反接保護", "D2": "反接保護",
        "D3": "機箱 5V OR", "D4": "USB VBUS OR",
        "R47": "背光下拉 1k（模組內建上拉也關得掉）", "Q2": "背光高側開關",
        "R55": "IN 取樣 20k（R57 不焊）", "R58": "IN 取樣 20k（R60 不焊）",
        "R62": "OUT 取樣偏壓 27k/27k", "R63": "OUT 取樣偏壓 27k/27k", "R65": "OUT 取樣偏壓 27k/27k", "R66": "OUT 取樣偏壓 27k/27k",
        "J11": "1×8 加長排針：2.0″ 模組直接焊上，玻璃貼面板背面", "J14": "板間連接器", "J15": "板間連接器", "J16": "板間連接器", "J17": "板間連接器",
        "RV1": "輸入增益微調", "RV2": "輸入增益微調"}
NOTE.update(HAND); NOTE.update(LOWSTOCK)

which = sys.argv[1:] or list(BOARDS)
if bad := [w for w in which if w not in BOARDS]:
    sys.exit(f"unknown board {bad}; choose from {list(BOARDS)}")
if not PLUGIN.exists():
    sys.exit(f"InteractiveHtmlBom not found at {PLUGIN}")

CSS = (pathlib.Path(__file__).with_name("ibom_user.css")).read_text()
out = ROOT / "docs/bom"
out.mkdir(parents=True, exist_ok=True)
with tempfile.TemporaryDirectory() as d:
    d = pathlib.Path(d); p = d / "ibom"; shutil.copytree(PLUGIN, p)
    k = p / "ecad/kicad.py"; s = k.read_text()
    for a, b in (("for s in shape.GetSubshapes():", "for s in _seq(shape.GetSubshapes()):"), ("for s in d.GetShapes():", "for s in _seq(d.GetShapes()):"),
                 ('elif d.GetClass() in ["PTEXT", "MTEXT", "FP_TEXT", "PCB_TEXT"]:', 'elif d.GetClass() in ["PTEXT", "MTEXT", "FP_TEXT", "PCB_TEXT", "PCB_FIELD"]:'),
                 ("import pcbnew\n", "import pcbnew\n\n\ndef _seq(v):\n    return [(x.Cast() if hasattr(x, 'Cast') else x) for x in (v[i] for i in range(len(v)))]\n")):
        if a not in s:
            sys.exit(f"InteractiveHtmlBom changed, patch point missing: {a[:50]}")
        s = s.replace(a, b, 1)
    k.write_text(s)
    web = p / "web"
    (web / "user.js").write_text((pathlib.Path(__file__).with_name("ibom_user.js")).read_text())
    (web / "user.css").write_text(CSS)
    for board in which:
        name = BOARDS[board]
        with open(ROOT / f"fab/{name}/{name}_CPL.csv", newline="") as f:
            smd = {r["Designator"] for r in csv.DictReader(f)}
        jlc = smd - set(HAND)
        quote, unit, q = {}, {}, []
        qf = ROOT / f"docs/bom/{name}_jlc_quote.csv"
        if CART[board] and qf.exists():
            with open(qf, newline="") as f:
                q = list(csv.DictReader(f))
            for r in q:
                refs = [x.strip() for x in r["Designator"].split(",")]
                for ref in refs:
                    quote[ref] = f'${r["Ext. Price USD"]} / {r["Qty ordered"]} pcs'
                    unit[ref] = f'${float(r["Ext. Price USD"]) / CART[board]["boards"] / len(refs):.4f}'
        if CART[board]:
            c = CART[board]
            parts_total = sum(float(r["Ext. Price USD"]) for r in q)
            info = (f"JLCPCB 報價（{c['date']}，{c['boards']} 片，未加入購物車）：零件 {len(q)} 種 ${parts_total:.2f}；"
                    f"PCBA 小計 ${c['pcba']:.2f}（含零件、換線費 ${c['feeders']:.2f}、開機費與鋼網）；PCB ${c['pcb']:.2f}；"
                    f"合計 ${c['pcba'] + c['pcb']:.2f}")
        else:
            info = (f"{name}：JLCPCB 貼片 {len(jlc)} 顆（背面 SMD），其餘手焊；尚未報價，單價可在頁面上填入")
        (web / "userheader.html").write_text(
            f'<div id="erb-bar"><span>{html.escape(info)}</span><span id="erb-board-total"></span>'
            '<button id="erb-save">存檔</button><span id="erb-status"></span></div>\n'
            '<script id="erb-edits" type="application/json">null</script>\n'
            '<script id="erb-defaults" type="application/json">'
            + json.dumps({"website": SOURCE[board]}).replace("<", "\\u003c") + '</script>\n')
        raw = d / f"{name}.xml"
        subprocess.run([CLI, "sch", "export", "netlist", "--format", "kicadxml", "-o", str(raw), str(KICAD / f"{name}.kicad_sch")],
                       check=True, capture_output=True)
        tree = ET.parse(raw)
        for c in tree.iter("comp"):
            ref = c.get("ref")
            fields = c.find("fields")
            if fields is None:
                fields = ET.SubElement(c, "fields")
            dnp = c.find("property[@name='dnp']") is not None
            fit = "JLCPCB" if ref in jlc else "hand"
            val = c.findtext("value") or ""; fpn = (c.findtext("footprint") or "").split(":")[-1]
            for n, v in (("Part", part_lcsc(val, fpn)), ("Note", NOTE.get(ref, "")), ("Fit", fit),
                         ("JLCPCB Quote", quote.get(ref, "") if fit == "JLCPCB" else ""),
                         ("Unit price", unit.get(ref, "") if fit == "JLCPCB" else ""),
                         ("Total", ""), ("Sourced website", ""), ("DNP", "DNP" if dnp else "")):
                ET.SubElement(fields, "field", name=n).text = v
        xml = d / f"{board}.xml"; tree.write(xml, encoding="utf-8", xml_declaration=True)
        page = f"{name}_ibom"
        r = subprocess.run([sys.executable, str(p / "generate_interactive_bom.py"), "--no-browser", "--dest-dir", str(out), "--name-format", page,
                            "--include-tracks", "--include-nets", "--highlight-pin1", "all", "--extra-data-file", str(xml),
                            "--show-fields", "Value,Footprint,Part,Fit,JLCPCB Quote,Unit price,Total,Sourced website,Note",
                            "--group-fields", "Value,Footprint,Part,Fit,JLCPCB Quote,Unit price", "--checkboxes", "Sourced,Placed",
                            "--dnp-field", "DNP", "--blacklist", "H*", str(KICAD / f"{name}.kicad_pcb")],
                           env={**os.environ, "INTERACTIVE_HTML_BOM_NO_DISPLAY": "1"}, capture_output=True, text=True)
        if r.returncode or not (out / f"{page}.html").exists():
            sys.exit(r.stdout[-2000:] + r.stderr[-2000:])
        print("wrote", (out / f"{page}.html").relative_to(ROOT), "JLCPCB", len(jlc))
