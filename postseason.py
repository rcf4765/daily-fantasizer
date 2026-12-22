"""Playoff edition of This Week's Paper (user, 2026-12-22: "Adjust the paper tab for playoffs ... leave all other tabs alone").

Switches itself on for every edition after the regular season when league.json has "playoff_paper": true, and off again
in week 1. Only the paper tab changes; League & Teams, Player Stats, Rule Changes and Betting keep their layout.

  state(sched, W, REG, POT)  the bracket from the weekly raw file's own schedule rows (scores included): seeds, rounds,
                             who is alive, who went out this week. Used by facts.py and render.py.
  odds(...)                  each surviving team's chance to win its next game and the title (exact, not simulated),
                             with the same scoring model as Playoff Odds: season average pulled slightly to the league's.
  bracket(...)               Road to the Title: the bracket, then the title-odds bars.
  breaking(...)              Breaking News items after week REG: teams knocked out this week, and the champion.
  ahead(...)                 the next round: win chance per game, one line each.
  rest(...)                  How It's Shaking Out: the teams no longer playing for the title, in finishing order.
  trim(...)                  takes the data-heavy sections out of the paper tab (user, 2026-12-22: "Reduce the amount of
                             data significantly because people don't care about it as much this late into the season").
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
.forecast.pof.one{grid-template-columns:minmax(0,1fr)}
.fc.po .fc-vs em{color:var(--muted);font-weight:400}.fc.po .dog{color:var(--ink)}
.po-front{display:block}.po-front .lead{max-width:760px}
.po-crime{display:block}.po-crime .blotter{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:18px 28px}
.rl{display:grid}
.rl .po-sub{margin:10px 0 4px}
.rl-r{display:grid;grid-template-columns:34px 38px minmax(0,1fr) 34px 56px 190px;gap:12px;align-items:center;padding:9px 0;border-bottom:1px solid var(--line)}
.rl-n{font-family:var(--display);font-weight:900;font-size:1.9rem;line-height:1;text-align:center;color:var(--honolulu)}
.rl-t{display:grid;gap:1px;min-width:0}.rl-t b{font-family:var(--display);font-weight:800;font-size:1.25rem;line-height:1.05;text-transform:uppercase}
.rl-t small{font-size:.84rem;color:var(--muted)}
.rl-w{font-weight:600;text-align:right}
.rl-x{font-size:.92rem;text-align:right}.rl-x small{font:400 .64rem/1 var(--mono);letter-spacing:.1em;text-transform:uppercase;color:var(--muted);margin-right:4px}
.rs-mv{font:600 .78rem/1 var(--mono);text-align:center}.rs-mv.up{color:var(--blue)}.rs-mv.dn{color:var(--red)}
@media (max-width:760px){
 .bk{grid-template-columns:minmax(0,1fr) minmax(0,1fr);column-gap:18px;row-gap:16px}
 .bk-hd.fin{display:none}.bk-f{grid-column:1/-1;grid-row:auto;order:1;padding:16px 12px}
 .bk-r .bk-g::after{width:20px}.bk-s .bk-g::after{display:none}
 .bk-t{grid-template-columns:12px 24px minmax(0,1fr) auto;gap:5px;padding:7px 6px;min-height:44px}
 .bk-t .lg{width:24px;height:24px}.bk-t b{font-size:.95rem;letter-spacing:0;overflow-wrap:break-word}.bk-t em{font-size:.7rem;letter-spacing:-.03em}
 .bk-by .bk-t{grid-template-columns:12px 24px minmax(0,1fr) auto}.bk-by em{font-size:.6rem;letter-spacing:.04em}
 .to-r{grid-template-columns:140px minmax(0,1fr) 44px;gap:8px}
 .po-crime .blotter{grid-template-columns:minmax(0,1fr)}
 .rl-r{grid-template-columns:26px 34px minmax(0,1fr) 26px 42px;gap:4px 9px}.rl-r .lg{width:34px;height:34px}.rl-n{font-size:1.6rem}
 .rl-x{grid-column:3/-1;text-align:left;font-size:.84rem}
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
        ts = "".join(team(t) for t in (g["a"], g["b"]))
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
    note = (f'<p class="note-s">Seeds are the final regular-season standings. Each team is expected to score around its season average '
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


def ahead(P, W, game_p, SHORT, lg, blurbs, fill):
    """The next round: one card per game with each team's chance to win, nothing else."""
    nx = P["next"]
    if not nx or not nx["games"]:
        return ""
    one = len(nx["games"]) == 1
    cards = []
    for g in nx["games"]:
        a, b = sorted((g["a"], g["b"]), key=lambda t: -game_p[t])
        b_ = blurbs.get(f"{a}-{b}") or blurbs.get(f"{b}-{a}") or ""
        pa = round(game_p[a] * 100)
        cards.append(f'<div class="fc po"><div class="fc-vs"><span>{lg(a, "lg-md")}<b>{esc(SHORT[a])}</b></span><em>vs</em><span class="dog"><b>{esc(SHORT[b])}</b>{lg(b, "lg-md")}</span></div>'
                     f'<div class="fc-split"><span style="width:{pa}%"><i class="num">{pa}%</i></span><span><i class="num">{100 - pa}%</i></span></div>' + (f"<p>{fill(b_)}</p>" if b_ else "") + "</div>")
    return (f'<section class="sec" id="forecast"><div class="sec-head"><h2>{"The Championship" if one else "The " + nx["name"] + "s"}</h2>'
            f'<span class="kicker">Week {W + 1} · {"winner takes the league" if one else "winners play for the title"}</span></div>'
            f'<div class="forecast pof{" one" if one else ""}">{"".join(cards)}</div><p class="note-s">The bar is each team&#39;s chance to win, from season averages.</p></section>')


def rest(P, sched, W, SHORT, lg):
    """How It's Shaking Out: everyone no longer playing for the title, in finishing order. Teams out later finish higher;
    within a playoff round, wins since going out, then seed; teams that missed the playoffs go by record through this
    week, then points for. After the final it lists all 12."""
    teams = sorted({t for g in sched for t in (g["home"], g["away"]) if t})
    def table(upto):
        w, l, pf, since = ({t: 0 for t in teams} for _ in range(4))
        for g in sched:
            if g["wk"] <= upto and g["away"]:
                for me, x, y in ((g["home"], g["hp"], g["ap"]), (g["away"], g["ap"], g["hp"])):
                    pf[me] += x; w[me] += x > y; l[me] += x < y
                    if x > y and me in P["out"] and g["wk"] > P["out"][me]: since[me] += 1
        def key(t):
            if t in P["seed"]:
                o = P["out"].get(t, 999)
                return (0, -(o if o <= upto else 999), -since[t], P["seed"][t])
            return (1, -w[t], -pf[t], 0)
        return sorted(teams, key=key), w, l
    order, w, l = table(W)
    before = table(W - 1)[0]
    done = P["champion"] is not None
    skip = set() if done else set(P["alive"])
    rows, grp = "", None
    names = {r["wk"]: r["name"] for r in P["rounds"]}
    for i, t in enumerate(order, 1):
        if t in skip:
            continue
        g_ = ("Champion" if t == P["champion"] else f'Out in the {names[P["out"][t]].lower()}{"" if names[P["out"][t]] == "Championship" else "s"}') if t in P["seed"] else "Missed the playoffs"
        if g_ != grp:
            grp = g_; rows += f'<div class="po-sub{"" if t in P["seed"] else " pride"}">{g_}</div>'
        def opp(wk):
            g = next((g for g in sched if g["wk"] == wk and g["away"] and t in (g["home"], g["away"])), None)
            if not g: return None
            return (g["away"], g["hp"], g["ap"]) if g["home"] == t else (g["home"], g["ap"], g["hp"])
        now, nx = opp(W), opp(W + 1)
        res = f'{"Beat" if now[1] > now[2] else "Lost to"} {esc(SHORT[now[0]])} by {abs(now[1] - now[2]):.2f}' if now else ""
        mv = before.index(t) + 1 - i if t not in P["seed"] else 0
        arrow = f'<em class="rs-mv {"up" if mv > 0 else "dn"}">{"▲" if mv > 0 else "▼"}{abs(mv)}</em>' if mv else '<em class="rs-mv"></em>'
        rows += (f'<div class="rl-r"><b class="rl-n">{i}</b>{lg(t, "lg-md")}<span class="rl-t"><b>{esc(SHORT[t])}</b><small>{res}</small></span>'
                 f'{arrow}<span class="rl-w num">{w[t]}{E}{l[t]}</span><span class="rl-x">{"<small>Next</small> " + esc(SHORT[nx[0]]) if nx else ""}</span></div>')
    head, kick = ("Final Standings", "All 12 teams") if done else ("How It&#39;s Shaking Out", f"The other {len(teams) - len(skip)} teams after week {W}")
    return (f'<section class="sec" id="shakeout"><div class="sec-head"><h2>{head}</h2><span class="kicker">{kick}</span></div><div class="rl">{rows}</div>'
            f'<p class="note-s">Playoff teams rank by how far they got. Teams that missed rank by record through week {W}, then points for. Arrows show places moved since last week.</p></section>')


def trim(out):
    """Take the data-heavy blocks out of the template's paper tab (user: "Reduce the amount of data significantly")."""
    def cut(pat):
        nonlocal out
        out, n = re.subn(pat, "", out, count=1, flags=re.S)
        assert n == 1, pat
    cut(r'<div class="tiles" aria-label.*?<!--TILES--></div>')
    cut(r'<section class="sec" id="games">.*?</section>')
    cut(r'<section class="sec" id="positions">.*?</section>')
    cut(r'<aside class="side-col"><!--SIDEBAR--></aside>')
    cut(r'<!--HONOR-->')
    cut(r'<div class="crime-side">.*?<!--MISSING--></div>\s*</div>\s*</div>')
    cut(r'<!--MATCHUP-->'); cut(r'<!--STRENGTH-->')
    out = out.replace('<section class="front">', '<section class="front po-front">', 1).replace('<section class="crime" id="blotter">', '<section class="crime po-crime" id="blotter">', 1)
    out = out.replace("<!--FORECAST-->", "", 1)
    i = out.index('<section class="crime po-crime"')
    return out[:i] + "<!--FORECAST-->\n\n<!--SHAKEOUT-->\n\n" + out[i:]
