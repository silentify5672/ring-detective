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

_bank = ('<path d="M95 58 L150 24 L205 58 z" fill="#1f5f8b"/>' + "".join(f'<rect x="{x}" y="64" width="13" height="44" fill="#d6e6f5" stroke="#2f6f9f" stroke-width="2"/>'
         for x in (105, 130, 157, 182)) + '<rect x="95" y="111" width="110" height="12" rx="2" fill="#1f5f8b"/>')
inside = _frame(_bank)
shortlist = _frame('<rect x="75" y="18" width="150" height="114" rx="8" fill="#fff" stroke="#cfd6dc" stroke-width="2"/>'
                   '<rect x="84" y="27" width="132" height="24" rx="5" fill="#fbdcc4" stroke="#c2611f" stroke-width="2"/>'
                   + "".join(f'<circle cx="99" cy="{y}" r="7" fill="{c}"/><rect x="114" y="{y - 3}" width="{w}" height="6" rx="3" fill="{c}"/>'
                             for y, w, c in ((39, 88, "#c2611f"), (65, 74, "#d99a6c"), (90, 60, "#b9c4cd"), (115, 46, "#b9c4cd"))))
person = _frame('<rect x="122" y="30" width="118" height="78" rx="7" fill="#fff" stroke="#1f5f8b" stroke-width="3"/><rect x="172" y="108" width="18" height="12" fill="#1f5f8b"/>'
                '<rect x="154" y="119" width="54" height="6" rx="3" fill="#1f5f8b"/>'
                + _arrow(152, 69, 196, 50) + _arrow(152, 69, 196, 88) + _account(146, 69, *SENDS, 10) + _account(210, 48, *GETS, 9) + _account(210, 90, *GETS, 9)
                + '<circle cx="78" cy="58" r="17" fill="#fbdcc4" stroke="#c2611f" stroke-width="2.5"/><path d="M46 124 a32 36 0 0 1 64 0 z" fill="#d6e6f5" stroke="#2f6f9f" stroke-width="2.5"/>')
action = _frame(_arrow(92, 75, 160, 45) + _arrow(92, 75, 160, 105) + _account(72, 75, *SENDS, 20)
                + '<text x="72" y="83" font-family="Arial" font-size="24" font-weight="700" text-anchor="middle" fill="#2f6f9f">?</text>'
                '<rect x="168" y="22" width="78" height="46" rx="8" fill="#fbdcc4" stroke="#c2611f" stroke-width="2.5"/><path d="M207 31 v17 M207 55 v4" stroke="#c2611f" stroke-width="5" stroke-linecap="round"/>'
                '<rect x="168" y="82" width="78" height="46" rx="8" fill="#d9eedb" stroke="#3d8547" stroke-width="2.5"/><path d="M194 105 l9 9 l18 -19" fill="none" stroke="#3d8547" stroke-width="5" stroke-linecap="round" stroke-linejoin="round"/>')

BANK_STEPS = [(inside, "1. It runs inside the bank", "The bank installs it on its own systems, where it reads the payments the bank already has. Customers never see it."),
              (shortlist, "2. It makes a shortlist", "A few times a day, it checks the latest payments and puts the most suspicious groups at the top."),
              (person, "3. A bank investigator opens a case", "This is their screen, and it's the part you can try here. They see who paid whom, and both sides of the story."),
              (action, "4. The bank acts", "If it looks wrong, staff dig deeper, and can report it to the authorities. If it looks fine, they close it.")]
