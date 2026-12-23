"""Generate slash4000 symbol boundary cases as ASCII BSD sources."""
import argparse
from pathlib import Path


def variables(count, width=4):
    names = [f"V{i:0{width - 1}d}" for i in range(count)]
    decl = ["VAR " + ",".join(names[i:i + 6]) + ";" for i in range(0, count, 6)]
    chain = [names[0] + "=1;"]
    chain.extend(f"{b}={a}+1;" for a, b in zip(names, names[1:]))
    return decl, chain, names[-1]


def functions(count):
    return [f"F{i:03}() BEGIN RETURN 1; END;" for i in range(count)]


def finish(label, expr):
    return [f'PRINT("{label}=", {expr}, /);', "RETURN 0;", "END;"]


def main_case(kind, count):
    start = ["MAIN()", "BEGIN"]
    if kind == "FUNC":
        calls = [f"T=T+F{i:03}();" for i in range(count)]
        return (["VAR T;"] + start + ["T=0;"] + calls
                + finish(kind, "T") + functions(count))
    decl, chain, last = variables(count, 12 if kind == "LONG" else 4)
    body = (start + decl if kind == "LOCAL" else decl + start) + chain
    if kind == "BOTH":
        body.extend(f"V000=V000+F{i:03}();" for i in range(140))
        return body + finish(kind, "V000+" + last) + functions(140)
    return body + finish(kind, last)


def module_case(count=None):
    main = ["VAR T;", "MAIN()", "BEGIN", "T=0;"]
    modules = []
    for page in range(32):
        switch = f"IF MZ_MODULE({page})==0 THEN RETURN 1;"
        modules.append(f"#MODULE $C000 PAGE {page}")
        if count is None:
            main.append(switch + f" T=T+F{page:03}();")
            decl, chain, last = variables(32)
            modules.extend(decl + [f"F{page:03}()", "BEGIN"] + chain
                           + [f"RETURN {last};", "END;"])
        else:
            main.append(switch)
            for i in range(page, count, 32):
                main.append(f"T=T+F{i:03}();")
                modules.append(f"F{i:03}() BEGIN RETURN 1; END;")
        modules.append("#END")
    return main + finish("MIX" if count is None else "MODF", "T") + modules


def cases():
    for kind, good, bad, n in [
        ("GLOBAL", "GGOOD", "GBAD", 282),
        ("LONG", "LGOOD", "LBAD", 195),
        ("FUNC", "FOK", "FNO", 281),
        ("BOTH", "BOTH", "BOTX", 142),
        ("LOCAL", "LOC", "OVER", 120),
    ]:
        yield good, main_case(kind, n)
        yield bad, main_case(kind, n + 1)
    yield "MODF", module_case(256)
    yield "MODX", module_case(257)
    yield "MIX", module_case()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    args.directory.mkdir(parents=True, exist_ok=True)
    for name, lines in cases():
        (args.directory / (name + ".SL")).write_bytes(
            ("\r\n".join(lines) + "\r\n").encode("ascii"))
