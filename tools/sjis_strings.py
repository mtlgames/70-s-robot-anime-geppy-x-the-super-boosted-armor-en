"""List Shift-JIS / ASCII strings in a binary: python -X utf8 tools/sjis_strings.py FILE [--ascii]."""
import re
import sys

PAT = re.compile(rb"(?:[\x81-\x9f\xe0-\xea][\x40-\xfc]|[\x20-\x7e\n])+")


def strings(data, ascii_too=False):
    for m in PAT.finditer(data):
        try:
            text = m.group().decode("cp932")
        except UnicodeDecodeError:
            continue
        japanese = sum("ぁ" <= c <= "鿿" for c in text)
        if japanese >= 2 or (ascii_too and len(text) >= 5):
            yield m.start(), text


if __name__ == "__main__":
    data = open(sys.argv[1], "rb").read()
    for offset, text in strings(data, "--ascii" in sys.argv):
        print(f"{offset:06x} {text!r}")
