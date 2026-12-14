"""The code of a SLANG source without its comments, to show that a copy whose
comments were rewritten has the original's code byte for byte. The X1's and
the MSX's editors show ASCII only, so samples-x1/ and samples-msx/ have their
comments in English."""


def code_only(data):
    """The bytes outside comments, line ends as LF: // to the line's end and
    /* */ (SLANG), ; to the line's end between #ASM and #END; quoted text kept.
    A comment leaves its marks (//, /**/ without its lines, ;): a comment
    put inside a token still shows."""
    out = bytearray()
    in_block = in_asm = False
    for line in data.replace(b"\r\n", b"\n").split(b"\n"):
        head = line.strip().upper()
        if not in_block and head.startswith(b"#ASM"):
            in_asm = True
        elif in_asm and head.startswith(b"#END"):
            in_asm = False
            out += line + b"\n"
            continue
        i, n, quote = 0, len(line), None
        while i < n:
            c = line[i:i + 1]
            if in_block:
                if line[i:i + 2] == b"*/":
                    in_block = False
                    out += b"*/"
                    i += 2
                else:
                    i += 1
                continue
            if quote:
                out += c
                if c == quote:
                    quote = None
                i += 1
                continue
            if c in (b'"', b"'"):
                quote = c
                out += c
                i += 1
                continue
            if in_asm and c == b";":
                out += b";"
                break
            if not in_asm and line[i:i + 2] == b"//":
                out += b"//"
                break
            if not in_asm and line[i:i + 2] == b"/*":
                in_block = True
                out += b"/*"
                i += 2
                continue
            out += c
            i += 1
        if not in_block:
            out += b"\n"
    return bytes(out)
