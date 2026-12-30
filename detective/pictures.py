"""Small drawings for the start page."""


def _account(x, y, fill, line, size=15):
    return f'<circle cx="{x}" cy="{y}" r="{size}" fill="{fill}" stroke="{line}" stroke-width="2.5"/>'


def _arrow(x1, y1, x2, y2):
    return f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="#8a97a3" stroke-width="2.5" marker-end="url(#a)"/>'


def _coin(x, y, size=9):
    return (f'<circle cx="{x}" cy="{y}" r="{size}" fill="#f4c542" stroke="#b98a12" stroke-width="2"/>'
            f'<text x="{x}" y="{y + size * 0.42}" font-family="Arial" font-size="{size * 1.25}" font-weight="700" text-anchor="middle" fill="#7a5a08">$</text>')


def _frame(inside):
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 300 150" width="600" height="300"><defs><marker id="a" viewBox="0 0 10 10" '
            'refX="8" refY="5" markerWidth="5" markerHeight="5" orient="auto"><path d="M0 0 L10 5 L0 10 z" fill="#8a97a3"/></marker></defs>'
            f'<rect width="300" height="150" rx="10" fill="#f2f5f8"/>{inside}</svg>')


SENDS, PASSES, GETS = ("#d6e6f5", "#2f6f9f"), ("#fbdcc4", "#c2611f"), ("#d9eedb", "#3d8547")
ROWS = (30, 60, 90, 120)

stolen = _frame(_account(150, 78, *SENDS, 42) + "".join(_coin(x, y, 13) for x, y in ((132, 72), (166, 66), (150, 96))))
split = _frame("".join(_arrow(82, 75, 196, y) for y in ROWS) + _account(58, 75, *SENDS, 24)
               + "".join(_account(214, y, *PASSES, 13) for y in ROWS) + _coin(58, 75, 12)
               + "".join(_coin(140, 75 + (y - 75) * 0.52, 7) for y in ROWS))
together = _frame("".join(_arrow(74, y, 204, 75) for y in ROWS) + "".join(_account(56, y, *PASSES, 13) for y in ROWS)
                  + _account(232, 75, *GETS, 26) + _coin(232, 75, 13)
                  + '<rect x="24" y="8" width="252" height="134" rx="24" fill="none" stroke="#1f5f8b" stroke-width="4" stroke-dasharray="9 6"/>')

STEPS = [(stolen, "1. Someone has stolen money", "Spending it straight away would raise questions."),
         (split, "2. They split it up", "Lots of smaller payments to different accounts. Each one looks normal."),
         (together, "3. It ends up somewhere new", "Now it's hard to trace, unless you look at the whole group. That's what Ring Detective does.")]
