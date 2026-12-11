"""Minimal KiCad symbol-library reader: s-expression parse, `extends` flattening, pin lookup."""
import os, re, math

KICAD_SYM_DIR = "/Applications/KiCad/KiCad.app/Contents/SharedSupport/symbols"
PROJECT_LIBS = {"FV1_Adv": os.path.join(os.path.dirname(__file__), "..", "FV1_Adv.kicad_sym")}


def tokenize(s):
    i, n = 0, len(s)
    while i < n:
        c = s[i]
        if c in " \t\r\n":
            i += 1
        elif c in "()":
            yield c
            i += 1
        elif c == '"':
            j = i + 1
            buf = []
            while s[j] != '"':
                if s[j] == "\\":
                    buf.append(s[j:j + 2])
                    j += 2
                else:
                    buf.append(s[j])
                    j += 1
            yield ('"' + "".join(buf) + '"',)
            i = j + 1
        else:
            j = i
            while j < n and s[j] not in ' \t\r\n()"':
                j += 1
            yield s[i:j]
            i = j


def parse(s):
    stack = [[]]
    for t in tokenize(s):
        if t == "(":
            stack.append([])
        elif t == ")":
            x = stack.pop()
            stack[-1].append(x)
        else:
            stack[-1].append(t[0] if isinstance(t, tuple) else t)
    return stack[0][0]


def dump(x, ind=0):
    if isinstance(x, list):
        if all(not isinstance(e, list) for e in x):
            return "(" + " ".join(x) + ")"
        out = "(" + " ".join(e for e in x if not isinstance(e, list) and x.index(e) == 0)
        parts = ["\t" * ind + "(" + x[0]]
        line = parts[0]
        for e in x[1:]:
            if isinstance(e, list):
                line += "\n" + dump(e, ind + 1)
            else:
                line += " " + e
        return line + ")" if ind == 0 else "\t" * 0 + line + ")"
    return x


def dumps(x, ind=0):
    pad = "\t" * ind
    if not isinstance(x, list):
        return pad + x
    if all(not isinstance(e, list) for e in x):
        return pad + "(" + " ".join(x) + ")"
    head = []
    rest = []
    for e in x:
        if isinstance(e, list) or rest:
            rest.append(e)
        else:
            head.append(e)
    s = pad + "(" + " ".join(head)
    for e in rest:
        s += "\n" + (dumps(e, ind + 1) if isinstance(e, list) else "\t" * (ind + 1) + e)
    return s + "\n" + pad + ")"


def unq(s):
    return s[1:-1] if s.startswith('"') else s


_cache = {}


def load_lib(lib):
    if lib in _cache:
        return _cache[lib]
    path = PROJECT_LIBS.get(lib) or os.path.join(KICAD_SYM_DIR, lib + ".kicad_sym")
    tree = parse(open(path, encoding="utf-8").read())
    syms = {unq(e[1]): e for e in tree if isinstance(e, list) and e[0] == "symbol"}
    _cache[lib] = syms
    return syms


def get_symbol(libid):
    """Return flattened symbol s-expr named 'Lib:Name' (as stored in a schematic's lib_symbols)."""
    lib, name = libid.split(":")
    syms = load_lib(lib)
    sym = syms[name]
    ext = [e for e in sym if isinstance(e, list) and e[0] == "extends"]
    if ext:
        parent = get_symbol(lib + ":" + unq(ext[0][1]))
        pname = unq(parent[1]).split(":")[1]
        child_props = {unq(e[1]): e for e in sym if isinstance(e, list) and e[0] == "property"}
        out = [parent[0], '"%s"' % libid]
        for e in parent[2:]:
            if isinstance(e, list) and e[0] == "property" and unq(e[1]) in child_props:
                out.append(child_props.pop(unq(e[1])))
            elif isinstance(e, list) and e[0] == "symbol":
                sub = [e[0], '"%s"' % unq(e[1]).replace(pname, name, 1)] + e[2:]
                out.append(sub)
            else:
                out.append(e)
        # child-only properties / flags
        idx = 2
        for p in child_props.values():
            out.insert(idx, p)
        for e in sym[2:]:
            if isinstance(e, list) and e[0] in ("pin_names", "pin_numbers", "exclude_from_sim", "in_bom", "on_board") :
                out = [o for o in out if not (isinstance(o, list) and o[0] == e[0])]
                out.insert(2, e)
        return out
    return [sym[0], '"%s"' % libid] + sym[2:]


def pins(libid):
    """dict pin_number -> list of (unit, x, y, angle, name)  (lib coords, y up)."""
    sym = get_symbol(libid)
    res = {}
    for sub in sym:
        if isinstance(sub, list) and sub[0] == "symbol":
            m = re.search(r"_(\d+)_(\d+)$", unq(sub[1]))
            unit = int(m.group(1))
            if int(m.group(2)) > 1:  # skip De Morgan alternate body style
                continue
            for p in sub:
                if isinstance(p, list) and p[0] == "pin":
                    at = next(e for e in p if isinstance(e, list) and e[0] == "at")
                    nm = next(e for e in p if isinstance(e, list) and e[0] == "name")
                    nb = next(e for e in p if isinstance(e, list) and e[0] == "number")
                    res.setdefault(unq(nb[1]), []).append(
                        (unit, float(at[1]), float(at[2]), float(at[3]) if len(at) > 3 else 0.0, unq(nm[1])))
    return res


def units(libid):
    sym = get_symbol(libid)
    us = set()
    for sub in sym:
        if isinstance(sub, list) and sub[0] == "symbol":
            us.add(int(re.search(r"_(\d+)_(\d+)$", unq(sub[1])).group(1)))
    return sorted(u for u in us if u > 0) or [1]


if __name__ == "__main__":
    import sys
    for lid in sys.argv[1:]:
        print("==", lid, "units", units(lid))
        for num, lst in sorted(pins(lid).items(), key=lambda kv: (kv[1][0][0], kv[0])):
            for (u, x, y, a, nm) in lst:
                print("  u%d pin %-4s %-14s at (%.2f, %.2f) ang %d" % (u, num, nm, x, y, a))
