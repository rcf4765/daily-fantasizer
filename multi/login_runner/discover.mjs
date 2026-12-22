// Find every football league on a signed-in ESPN account, from inside a real browser on fantasy.espn.com: the same
// requests ESPN's own site makes, with the account's cookies. (Asked from a server instead, ESPN may answer with
// nothing.) Returns { leagues: [{ id, name, teams, team, commissioner, season }], notes: [lines for the trace] }.
// Notes hold counts, statuses and league ids only: no names of people, cookies or emails.
// swids: every account id the login saw. ESPN hands each visitor a throwaway SWID before login, so each candidate is
// tried against ESPN's fan profile and the one ESPN knows (HTTP 200) is the account's; it comes back as `swid`.

export async function discoverLeagues(chromium, launchOptions, { s2, swid, swids, known = [], season, startUrl }) {
  const notes = [];
  const browser = await chromium.launch(launchOptions);
  try {
    const ctx = await browser.newContext({ locale: 'en-US',
      userAgent: 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/138.0.0.0 Safari/537.36' });
    const host = startUrl ? new URL(startUrl).hostname : 'fantasy.espn.com';
    const domain = startUrl ? host : '.espn.com';
    const cookie = (name, value) => ({ name, value, domain, path: '/', secure: !startUrl, sameSite: 'Lax' });
    await ctx.addCookies([cookie('espn_s2', s2), cookie('SWID', swid)]);
    const page = await ctx.newPage();
    await page.goto(startUrl || 'https://fantasy.espn.com/football/', { waitUntil: 'domcontentloaded', timeout: 30000 }).catch(() => notes.push('fantasy page slow to load'));
    const api = startUrl ? { fan: new URL(startUrl).origin, lm: new URL(startUrl).origin } : { fan: 'https://fan.api.espn.com', lm: 'https://lm-api-reads.fantasy.espn.com' };
    // which candidate is the account? ESPN's fan profile answers 404 for a throwaway visitor id. Any other answer but
    // 200 is a hiccup, so it's asked again before the next candidate gets a turn.
    const cands = [...new Set([...(swids || []), swid].filter(Boolean).map((x) => `{${String(x).toUpperCase().replace(/[{}]/g, '')}}`))];
    let sure = false;
    if (cands.length > 1) {
      for (const [i, c] of cands.entries()) {
        await ctx.addCookies([cookie('SWID', c)]);
        const st = await page.evaluate(async ({ c, fan }) => {
          let st = 0;
          for (let n = 0; n < 3; n++) {
            if (n) await new Promise((r) => setTimeout(r, 1000 * n));
            try { st = (await fetch(`${fan}/apis/v2/fans/${encodeURIComponent(c)}?displayHiddenPrefs=true&context=fantasy&useCookieAuth=true&source=fantasyapp-ios&featureFlags=challengeEntries`, { credentials: 'include' })).status; }
            catch (e) { st = 0; }
            if (st === 200 || st === 404) break;
          }
          return st;
        }, { c, fan: api.fan });
        notes.push(`account id ${i + 1} of ${cands.length}: fan profile HTTP ${st}`);
        if (st === 200) { swid = c; sure = true; break; }
      }
      if (!sure) swid = cands[0];
      await ctx.addCookies([cookie('SWID', swid)]);
    }
    const out = await page.evaluate(async ({ swid, cands, sure, known, season, api }) => {
      const res = { notes: [], leagues: [], swid };
      const norm = (s) => String(s || '').toUpperCase().replace(/[{}]/g, '');
      // asks up to 3 times: a busy or dropped answer must not cost anyone their league (401/403/404 are real answers)
      const ask = async (url) => {
        let status = 0;
        for (let n = 0; n < 3; n++) {
          if (n) await new Promise((r) => setTimeout(r, 1000 * n));
          try {
            const r = await fetch(url, { credentials: 'include' });
            status = r.status;
            if (r.ok) { const j = await r.json().catch(() => null); if (j) return { status, j }; }
            if ([401, 403, 404].includes(status)) break;
          } catch (e) { status = 0; }
        }
        return { status, j: null };
      };
      const ids = new Set();
      // 1) ESPN's fan profile: one entry per fantasy team the account has, with its league ("group"). Both versions
      //    are read and added together: one can list a league the other leaves out.
      for (const q of ['?displayHiddenPrefs=true&context=fantasy&useCookieAuth=true&source=fantasyapp-ios&featureFlags=challengeEntries',
                       '?displayEvents=true&displayNow=true&displayRecs=false&displayHiddenPrefs=true&featureFlags=challengeEntries&platform=web&source=fantasy']) {
        const { status, j } = await ask(`${api.fan}/apis/v2/fans/${encodeURIComponent('{' + norm(swid) + '}')}${q}`);
        const prefs = (j && j.preferences) || [];
        const seen = [];
        for (const p of prefs) {
          const e = p && p.metaData && p.metaData.entry;
          if (!e) continue;
          const gs = (e.groups || []).map((g) => g && g.groupId).filter(Boolean);
          seen.push(`${e.abbrev || '?'}/${e.gameId ?? '?'}/${e.seasonId ?? '?'}:${gs.join(',')}`);
          const football = e.abbrev === 'FFL' || e.gameId === 1 || /football|ffl/i.test(String(e.entryURL || e.name || ''));
          if (football && (!e.seasonId || +e.seasonId === +season)) gs.forEach((g) => ids.add(String(g)));
        }
        res.notes.push(`fan profile: HTTP ${status}, ${prefs.length} preference(s), fantasy entries ${seen.join(' ') || 'none'}`);
      }
      // 2) football league links on the signed-in fantasy page itself
      const links = new Set();
      for (const a of document.querySelectorAll('a[href*="leagueId="]')) {
        const m = /\/football\//.test(a.href) && a.href.match(/leagueId=(\d{3,12})/);
        if (m) links.add(m[1]);
      }
      if (links.size) res.notes.push(`league links on the fantasy page: ${[...links].slice(0, 20).join(',')}`);
      [...links].slice(0, 20).forEach((id) => ids.add(id));
      // 3) leagues that already have a paper here: a league mate's login finds its league even if ESPN lists nothing
      const listed = new Set(ids);
      (known || []).map(String).filter((id) => /^\d{3,12}$/.test(id)).slice(0, 60).forEach((id) => ids.add(id));
      // each one is only a guess until the league itself, read with the account's cookies, has the account as a member.
      // When the fan profile couldn't say which id is the account's, the member list does.
      let mine = sure ? [norm(swid)] : [...new Set([norm(swid), ...cands.map(norm)])];
      for (const id of ids) {
        const { status, j } = await ask(`${api.lm}/apis/v3/games/ffl/seasons/${season}/segments/0/leagues/${id}?view=mSettings&view=mTeam`);
        if (!j) { if (listed.has(id)) res.notes.push(`league ${id}: HTTP ${status}`); continue; }
        const who = mine.find((c) => (j.members || []).some((m) => norm(m.id) === c));
        if (!who) { if (listed.has(id)) res.notes.push(`league ${id}: account not in member list`); continue; }
        mine = [who]; res.swid = `{${who}}`;
        const me = j.members.find((m) => norm(m.id) === who);
        const t = (j.teams || []).find((x) => (x.owners || []).some((o) => norm(o) === who) || norm(x.primaryOwner) === who);
        res.leagues.push({ id: String(id), season: +season, name: (j.settings && j.settings.name) || `League ${id}`, teams: (j.teams || []).length,
          commissioner: !!me.isLeagueManager, team: t ? (t.name || [t.location, t.nickname].filter(Boolean).join(' ')) : '' });
        res.notes.push(`league ${id}: member${me.isLeagueManager ? ', commissioner' : ''}, ${(j.teams || []).length} teams${listed.has(id) ? '' : ' (ESPN didn’t list it; found among this site’s leagues)'}`);
      }
      return res;
    }, { swid, cands, sure, known, season, api });
    swid = out.swid;
    notes.push(...out.notes);
    return { leagues: out.leagues, notes, swid };
  } catch (e) {
    notes.push(`league lookup failed: ${String(e.message || e).slice(0, 120)}`);
    return { leagues: null, notes, swid };
  } finally {
    await browser.close().catch(() => {});
  }
}
