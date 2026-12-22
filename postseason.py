"""Playoff edition of This Week's Paper (user, 2026-12-22: "Adjust the paper tab for playoffs ... leave all other tabs alone").

Switches itself on for every edition after the regular season when league.json has "playoff_paper": true, and off again
in week 1. Only the paper tab changes; League & Teams, Player Stats, Rule Changes and Betting keep their layout.

  state(sched, W, REG, POT)  the bracket from the weekly raw file's own schedule rows (scores included): seeds, rounds,
                             who is alive, who went out this week. Used by facts.py and render.py.
  odds(...)                  each surviving team's chance to win its next game and the title (exact, not simulated),
                             with the same scoring model as Playoff Odds: season average pulled slightly to the league's.
  bracket(...)               Road to the Title: the bracket, then the title-odds bars.
  breaking(...)              Breaking News items after week REG: teams knocked out this week, and the champion.
  games/forecast/radar       playoff games first, the rest under "Playing for pride"; Roster Radar opens on the teams
                             still alive and folds the others.
"""
import html, math, re

esc = html.escape
E = "–"


def state(sched, W, REG, POT):
    """None during the regular season. sched rows: dict(wk, home, hp, away, ap, winner); byes have away == 0."""
    if W <= REG or POT < 2:
        return None
    w, pf = {}, {}
    for g in sched:
        if g["wk"] <= REG and g["away"]:
            for me, a, b in ((g["home"], g["hp"], g["ap"]), (g["away"], g["ap"], g["hp"])):
                w[me] = w.get(me, 0) + (1 if a > b else .5 if a == b else 0); pf[me] = pf.get(me, 0) + a
    order = sorted(w, key=lambda t: (-w[t], -pf[t]))
    seed = {t: i + 1 for i, t in enumerate(order[:POT])}
    n = math.ceil(math.log2(POT))
    names = {1: "Championship", 2: "Semifinal", 3: "Quarterfinal"}
    alive, rounds, out_wk = set(seed), [], {}
    for i in range(n):
        wk = REG + 1 + i
        gs = [g for g in sched if g["wk"] == wk and g["away"] and g["home"] in alive and g["away"] in alive]
        done = wk <= W
        games = []
        for g in gs:
            a, b = sorted((g["home"], g["away"]), key=lambda t: seed[t])
            s = {g["home"]: g["hp"], g["away"]: g["ap"]}
            win = None
            if done:
                win = g["home"] if g["winner"] == "HOME" else g["away"] if g["winner"] == "AWAY" else max((a, b), key=lambda t: s[t])
            games.append(dict(a=a, b=b, sa=s[a], sb=s[b], win=win, lose=(b if win == a else a) if win else None))
        playing = {t for g in games for t in (g["a"], g["b"])}
        byes = [t for t in sorted(alive, key=seed.get) if t not in playing] if i == 0 else []
        rounds.append(dict(wk=wk, name=names.get(n - i, f"Round {i + 1}"), games=games, byes=byes, done=done))
        for g in games:
            if g["lose"]:
                alive.discard(g["lose"]); out_wk[g["lose"]] = wk
    this = next((r for r in rounds if r["wk"] == W), None)
    nxt = next((r for r in rounds if r["wk"] == W + 1), None)
    last = rounds[-1]
    return dict(seed=seed, rounds=rounds, alive=sorted(alive, key=seed.get), out=out_wk, this=this, next=nxt, reg=REG,
                wins={t: w[t] for t in w}, champion=last["games"][0]["win"] if last["done"] and last["games"] else None)


def _phi(x): return .5 * (1 + math.erf(x / math.sqrt(2)))


def odds(P, mu, sig):
    """(chance to win the next game, chance to win the title) per surviving team; needs next week's pairings."""
    nx = P["next"]
    if not nx or not nx["games"]:
        return {}, {}
    beat = lambda a, b: _phi((mu[a] - mu[b]) / (sig * math.sqrt(2)))
    game = {}
    for g in nx["games"]:
        game[g["a"]] = beat(g["a"], g["b"]); game[g["b"]] = 1 - game[g["a"]]
    if len(nx["games"]) == 1:
        return game, dict(game)
    title = {}
    if len(nx["games"]) == 2:
        s1, s2 = [(g["a"], g["b"]) for g in nx["games"]]
        for mine, other in ((s1, s2), (s2, s1)):
            for t in mine:
                title[t] = game[t] * sum(game[o] * beat(t, o) for o in other)
    return game, title


CUP = ('<svg class="bk-cup" viewBox="0 0 64 64" aria-hidden="true"><path d="M18 6h28v14c0 10-6 17-14 17S18 30 18 20z" fill="currentColor"/>'
       '<path d="M18 11H8c0 10 4 16 12 17M46 11h10c0 10-4 16-12 17" fill="none" stroke="currentColor" stroke-width="4"/>'
       '<path d="M29 36h6v11h-6zM21 47h22v9H21z" fill="currentColor"/></svg>')

CSS = """<style>
.bk{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr) minmax(0,.86fr);column-gap:36px;row-gap:22px}
.bk-hd{font-family:var(--mono);font-size:.68rem;letter-spacing:.12em;text-transform:uppercase;color:var(--muted);border-bottom:2px solid var(--rule);padding-bottom:5px;margin-bottom:-8px}
.bk-hd b{color:var(--ink);font-weight:600}
.bk-col{display:grid;gap:10px;align-content:center;position:relative;min-width:0}
.bk-g{border:2px solid var(--rule);background:var(--sheet);position:relative;min-width:0}
.bk-g.next{border-color:var(--honolulu);border-top-width:6px}
.bk-r .bk-g::after,.bk-s .bk-g::after{content:"";position:absolute;left:100%;top:50%;width:38px;border-top:2px solid var(--silver)}
.bk-t{display:grid;grid-template-columns:18px 30px minmax(0,1fr) auto;gap:8px;align-items:center;padding:8px 10px;min-height:48px}
.bk-t+.bk-t{border-top:1px solid var(--line)}
.bk-t .lg{width:28px;height:28px}
.bk-t i.sd-n{font:600 .72rem/1 var(--mono);color:var(--muted);text-align:center}
.bk-t b{font-family:var(--display);font-weight:800;font-size:1.12rem;line-height:1;text-transform:uppercase;overflow-wrap:anywhere}
.bk-t em{font:600 .92rem/1 var(--mono);font-style:normal}
.bk-t.w em{color:var(--blue)}
.bk-t.x{color:var(--muted)}.bk-t.x .lg{filter:grayscale(1);opacity:.55}.bk-t.x b{text-decoration:line-through;text-decoration-color:var(--red);text-decoration-thickness:2px}
.bk-by{border-style:dashed;border-color:var(--silver)}.bk-by em{font-size:.66rem;letter-spacing:.1em;text-transform:uppercase;color:var(--muted)}
.bk-f{grid-column:3;grid-row:2/span 2;align-self:center;background:var(--honolulu);color:#fff;border-bottom:6px solid var(--silver);padding:20px 14px;display:grid;gap:8px;justify-items:center;text-align:center;background-image:radial-gradient(rgba(255,255,255,.13) 1.4px,transparent 1.6px);background-size:9px 9px}
.bk-cup{width:68px;height:68px;color:var(--hi)}
.bk-f>b{font-family:var(--display);font-weight:900;font-size:1.7rem;line-height:.95;text-transform:uppercase}
.bk-f>span{font:400 .72rem/1.4 var(--mono)}
.bk-f .bk-g{width:100%;color:var(--ink);text-align:left}
.bk-f .bk-g::after{display:none}
.to{display:grid;gap:8px;margin-top:6px}
.to-r{display:grid;grid-template-columns:150px minmax(0,1fr) 56px;gap:10px;align-items:center}
.to-t{height:24px;background:var(--paper)}.to-t i{display:block;height:100%;background:var(--blue)}
.to-r>b{font-size:1.05rem;text-align:right}
.to-r:first-of-type .to-t i{background:var(--honolulu)}
.po-sub{grid-column:1/-1;display:flex;align-items:center;gap:12px;font-family:var(--display);font-weight:900;font-size:1.35rem;line-height:1;text-transform:uppercase;margin-top:4px}
.po-sub::after{content:"";flex:1;border-top:2px solid var(--line)}
.po-sub.pride{color:var(--muted)}
.stamp.el-st{color:var(--red);transform:rotate(3deg)}.stamp.ch-st{color:var(--blue);transform:rotate(3deg)}
.bn-champion .bn-st{color:var(--blue)}
.fc.po{border-top-width:8px;padding:18px}.fc.po .fc-vs span{font-size:1.05rem}.fc.po .fc-split{height:28px}.fc.po .fc-split i{font-size:.8rem}
.ups-card.solo{grid-column:1/-1}
.forecast.pof{grid-template-columns:repeat(2,minmax(0,1fr))}
.lead .minibars{margin:4px 0 6px}
.rd-out>summary{cursor:pointer;font-family:var(--mono);font-size:.78rem;font-weight:600;letter-spacing:.06em;text-transform:uppercase;color:var(--blue);padding:10px 0;border-top:1px solid var(--line)}
.rd-out[open]>summary{margin-bottom:8px}
.rd-out .rd-card{opacity:.8}
@media (max-width:760px){
 .bk{grid-template-columns:minmax(0,1fr) minmax(0,1fr);column-gap:18px;row-gap:16px}
 .bk-hd.fin{display:none}.bk-f{grid-column:1/-1;grid-row:auto;order:1;padding:16px 12px}
 .bk-r .bk-g::after{width:20px}.bk-s .bk-g::after{display:none}
 .bk-t{grid-template-columns:12px 24px minmax(0,1fr) auto;gap:5px;padding:7px 6px;min-height:44px}
 .bk-t .lg{width:24px;height:24px}.bk-t b{font-size:.95rem;letter-spacing:0;overflow-wrap:break-word}.bk-t em{font-size:.7rem;letter-spacing:-.03em}
 .bk-by .bk-t{grid-template-columns:12px 24px minmax(0,1fr) auto}.bk-by em{font-size:.6rem;letter-spacing:.04em}
 .to-r{grid-template-columns:118px minmax(0,1fr) 44px;gap:8px}
 .fc.po{padding:14px}.forecast.pof{grid-template-columns:minmax(0,1fr)}
}
</style>"""


def pct(p): return "&lt;1%" if p < .005 else "&gt;99%" if p > .995 else f"{p * 100:.0f}%"


def bracket(P, mu, sig, SHORT, lg, W, lmean):
    seed = P["seed"]; rounds = P["rounds"]
    game_p, title_p = odds(P, mu, sig)

    def team(t, val="", cls=""):
        if t is None:
            return '<div class="bk-t x tbd"><i class="sd-n"></i><i></i><b>To be decided</b><em></em></div>'
        return f'<div class="bk-t {cls}" data-team="{t}"><i class="sd-n">{seed[t]}</i>{lg(t)}<b>{esc(SHORT[t])}</b><em>{val}</em></div>'

    def box(g, r, extra=""):
        if g["win"]:
            ts = "".join(team(t, f"{s:.2f}", "w" if t == g["win"] else "x") for t, s in ((g["a"], g["sa"]), (g["b"], g["sb"])))
            return f'<div class="bk-g{extra}">{ts}</div>'
        ts = "".join(team(t, pct(game_p[t]) if t in game_p else "") for t in (g["a"], g["b"]))
        return f'<div class="bk-g next{extra}">{ts}</div>'

    # six teams (three rounds): each half = the round-one entries that feed one semifinal
    if len(rounds) != 3 or len(rounds[1]["games"]) != 2:
        return "", game_p, title_p
    r1, semi, fin = rounds
    halves = []
    for i, s in enumerate(sorted(semi["games"], key=lambda g: min(seed[g["a"]], seed[g["b"]]))):
        pair = {s["a"], s["b"]}
        by = "".join(f'<div class="bk-g bk-by">{team(t, "Bye")}</div>' for t in r1["byes"] if t in pair)
        ga = "".join(box(g, r1) for g in r1["games"] if g["win"] in pair)
        halves.append(f'<div class="bk-col bk-r">{by}{ga}</div><div class="bk-col bk-s">{box(s, semi)}</div>')
    champ = P["champion"]
    if champ:
        f = fin["games"][0]
        final = f'<div class="bk-f">{CUP}<b>{esc(SHORT[champ])}</b><span>League champion</span>{box(f, fin)}</div>'
    else:
        g = fin["games"][0] if fin["games"] else None
        final = (f'<div class="bk-f">{CUP}<b>The Championship</b><span>Week {fin["wk"]} · winner takes the league</span>' + (box(g, fin) if g else "") + '</div>')
    hd = lambda r, c="": f'<div class="bk-hd {c}"><b>{r["name"]}{"" if r is fin else "s"}</b> · wk {r["wk"]}</div>'
    bars = ""
    if title_p:
        mx = max(title_p.values())
        bars = ('<div class="to" role="group" aria-label="Chance to win the title"><span class="kicker">Chance to win it all</span>'
                + "".join(f'<div class="to-r"><span class="br-name">{lg(t)}<span>{esc(SHORT[t])}</span></span><span class="to-t"><i style="width:{title_p[t] / mx * 100:.1f}%"></i></span><b class="num">{pct(title_p[t])}</b></div>'
                          for t in sorted(title_p, key=lambda t: -title_p[t])) + '</div>')
    note = (f'<p class="note-s">Seeds are the final regular-season standings. Percentages in the bracket are the chance to win that game. Each team is expected to score around its season average '
            f'(pulled slightly toward the league average of {lmean:.1f}) with the league&#39;s typical week-to-week swing of ±{sig:.1f}, the same model as Playoff Odds.</p>') if title_p else ""
    kick = (f'{len(P["alive"])} teams left · {P["next"]["name"].lower()}{"s" if len(P["next"]["games"]) > 1 else ""} in week {W + 1}' if P["next"] and P["next"]["games"] else f'Final · {esc(SHORT[champ])} is your champion' if champ else "")
    h = (f'<section class="sec" id="bracket">{CSS}<div class="sec-head"><h2>Road to the Title</h2><span class="kicker">{kick}</span></div>'
         f'<div class="bk">{hd(r1)}{hd(semi)}{hd(fin, "fin")}{halves[0]}{final}{halves[1]}</div>{bars}{note}</section>')
    return h, game_p, title_p


def breaking(P, W, SHORT, lg, copy, fill):
    """Same box as playoffs.section: this week's knocked-out playoff teams, and the champion after the final."""
    r = P["this"]
    items = ([(P["champion"], "champion")] if P["champion"] else []) + [(g["lose"], "eliminated") for g in (r["games"] if r else [])]
    rows, plain, missing = [], [], []
    for t, kind in items:
        c = copy.get(str(t)) or {}
        if not (c.get("headline") and c.get("text")):
            missing.append(t)
            c = dict(headline=f"{SHORT[t]} {'wins the title' if kind == 'champion' else 'is out'}", text=f"No. {P['seed'][t]} seed {{S{t}}}: " + ("champion." if kind == "champion" else f"season over in the {r['name'].lower()}s."))
        plain.append((t, kind, c["headline"], c["text"]))
        rows.append(f'<article class="bn-i bn-{kind}">{lg(t, "lg-md")}<div><span class="bn-st">{"Champion" if kind == "champion" else "Eliminated"}</span>'
                    f'<h3>{esc(c["headline"])}</h3><p>{fill(esc(c["text"]))}</p></div></article>')
    return rows, plain, missing


def radar(h, alive):
    """Teams still alive first; the other charts stay on the page, folded."""
    cards = re.findall(r'<article class="rd-card">.*?</article>', h, re.S)
    if len(cards) < 2:
        return h
    tid = lambda c: int(re.search(r'\blg-(\d+)\b', c).group(1))
    live = sorted((c for c in cards if tid(c) in alive), key=lambda c: alive.index(tid(c)))
    rest = [c for c in cards if tid(c) not in alive]
    a, b = h.index(cards[0]), h.index(cards[-1]) + len(cards[-1])
    head, tail = h[:a], h[b:]                       # head ends inside <div class="rd-grid">, tail starts with its </div>
    assert tail.startswith("</div>")
    return (head + "".join(live) + f'</div><details class="rd-out"><summary>Show the {len(rest)} teams already out</summary><div class="rd-grid">'
            + "".join(rest) + "</div></details>" + tail[6:])
