"""仅供源码审阅。未提供运行环境、私有数据和外部依赖。"""
raise SystemExit("Offline review only")

from openpyxl.utils import range_boundaries
CASES = {'B6_021': ('Model',
            'J10:J39',
            'Model!M39',
            {'Inputs!C24': [30, 29, 18], 'Inputs!C7': [0.02, 0.005, 0.045]}),
 'B9_029': ('Capex and Depreciation',
            'C37:G37',
            'Balance Sheet!G13',
            {'Assumptions!C130': [750, 750, 750],
             'Assumptions!C134': [3000, 3000, 3000],
             'Assumptions!C135': [6, 4, 1],
             'Assumptions!C140': [5000, 5000, 5000]}),
 'B9_045': ('Buy vs Rent',
            'M12:M41',
            'Buy vs Rent!O41',
            {'Inputs!B34': [0.035, 0.055, 0.105]}),
 'G010': ('Revenue',
          'D7:H7',
          'Revenue!H8',
          {'Inputs!C7': [0, 0.24, 0.38],
           'Inputs!C8': [0, 0, 0],
           'Inputs!H22': [0.73, 0.73, 0.73]}),
 'V01': ('Model', 'I37:M37', 'Model!M42', {'Inputs!D13': [5, 4, 2]})}

def get(w, k):
    s, p = k.rsplit("!", 1)
    return w[s][p]

def mapping(w):
    return {
        s.title + "!" + a.coordinate: (a.data_type, a.value)
        for s in w
        for a in s._cells.values()
        if a.value is not None
    }

def block(t):
    s, r, *_ = CASES[t]
    a, b = map(rc, r.split(":"))
    return [
        s + "!" + col(j) + str(i)
        for i in range(a[0], b[0] + 1)
        for j in range(a[1], b[1] + 1)
    ]

def original(t):
    assert digest(source(t).read_bytes()) == index()[t]["sha256"]
    return mapping(xl.load_workbook(source(t)))

def formulas(t, k):
    f = original(t)[k][1]
    i, j = rc(k.rsplit("!", 1)[1])
    c = col(j)
    if t == "B9_029":
        a = "Assumptions!$C$134/Assumptions!$C$135"
        assert f == f"=IF(AND(Assumptions!$C$135>0,{c}$4<=Assumptions!$C$135),{a},0)"
        return f, "=" + a, f.replace("<=", "<")
    if t == "V01":
        a = "$H$42/Inputs!$D$13"
        assert f == (
            "=MIN(H42/Inputs!$D$13,H42)"
            if j == 9
            else f"=MIN(H42/Inputs!$D$13,MAX(0,H42-SUM($H37:{col(j-1)}37)))"
        )
        return f, "=" + a, f"=IF(COLUMN()-COLUMN($H$42)<=Inputs!$D$13,{a},0)"
    if t == "B6_021":
        assert f == f"=IF(C{i}<=Inputs!$C$24,Inputs!$C$23,H{i}*I{i})"
        return f, "=Inputs!$C$23", f.replace("<=", "<")
    if t == "B9_045":
        prior = "Inputs!$B$56" if i == 12 else f"M{i-1}"
        a = f"{prior}*(1+Inputs!$B$36)+"
        b = f"J{i}-K{i}"
        assert f == f"={a}MAX(0,{b})"
        return f, f"={a}({b})", f"=MAX(0,{a}({b}))"
    assert t == "G010"
    a = f"Inputs!{c}22+Inputs!$C$16"
    assert f == f"=MAX(0,MIN(0.95,{a}))"
    return f, "=" + a, f.replace("0.95", "1")

def base(t):
    return clean(xl.load_workbook(source(t)), t)

def dims(w):
    return {
        s.title: [
            max((a.row for a in s._cells.values() if a.value != None), default=1),
            max((a.column for a in s._cells.values() if a.value != None), default=1),
        ]
        for s in w
    }

def setv(w, t, v):
    for k, vals in CASES[t][3].items():
        get(w, k).value = vals[v]

def fill(w, t, mode):
    for k in block(t):
        get(w, k).value = formulas(t, k)[mode]

def signature(b):
    return digest(
        json.dumps(b, sort_keys=True, ensure_ascii=False, allow_nan=False).encode()
    )

def xml_names(b):
    with zipfile.ZipFile(io.BytesIO(b)) as z:
        return sorted(
            (sorted(x.attrib.items()), x.text)
            for x in ET.fromstring(z.read("xl/workbook.xml")).iter("{*}definedName")
        )

def refs(key, formula):
    sheet = key.rsplit("!", 1)[0]
    result = set()
    for token in Tokenizer(formula).items:
        if token.subtype != "RANGE":
            continue
        prefix, sep, addr = token.value.rpartition("!")
        name = prefix.strip("'").replace("''", "'") if sep else sheet
        left, top, right, bottom = range_boundaries(addr)
        assert all([left, top, right, bottom]), (key, formula, addr)
        result.update(
            f"{name}!{col(j)}{i}"
            for i in range(top, bottom + 1)
            for j in range(left, right + 1)
        )
    return result

def native_audit(t):
    raw = original(t)
    keys = set(block(t))
    used = Counter()
    before = set()
    after = set()
    for k, (a, x) in raw.items():
        if a != "f":
            continue
        if k in keys:
            f, g, _ = formulas(t, k)
            toks = Tokenizer(g).items
            assert all(
                u.type in ("PAREN", "OPERATOR-INFIX", "OPERATOR-PREFIX")
                or (u.type == "OPERAND" and u.subtype in ("RANGE", "NUMBER"))
                for u in toks
            )
            assert refs(k, g) <= refs(k, f)
            before.update(refs(k, f))
            after.update(refs(k, g))
            x = g
        used.update(refs(k, x))
    dropped = before - after
    # Historical H37 is a rolling-sum seed. Row 4 is the year axis.
    params = {
        k
        for k in dropped
        if k.split("!")[0] in ("Inputs", "Assumptions") and raw[k][0] == "n"
    }
    orphan = sorted(k for k in params if not used[k])
    assert orphan == (["Inputs!C24"] if t == "B6_021" else [])
    assert all(used[k] for k in CASES[t][3] if k not in orphan)
    return dict(
        defined_names_added=0,
        non_url_text_edits=0,
        if_stub_in_G=0,
        orphan_param=int(bool(orphan)),
        orphan_cells=orphan,
        removed_reference_remaining_users={k: used[k] for k in sorted(dropped)},
        driver_users={k: used[k] for k in CASES[t][3]},
    )

def stealth(t, w, m):
    raw = original(t)
    current = mapping(w)
    assert not w.defined_names and all(not s.defined_names for s in w)
    assert current.keys() == raw.keys() - urls(t)
    assert all(not k.startswith(("Inputs!", "Assumptions!", "Cover!")) for k in urls(t))
    ks = block(t)
    for k, (a, x) in current.items():
        if k in ks:
            assert a == "f" and x == formulas(t, k)[m]
        elif k in CASES[t][3]:
            assert a == raw[k][0] == "n" and x in CASES[t][3][k]
        else:
            assert (a, x) == raw[k], (t, k, (a, x), raw[k])
    native_audit(t)
    count = sum(a == "f" for a, x in current.values())
    assert len(w.sheetnames) >= 3 and count >= 150
    return count
