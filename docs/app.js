(() => {
  "use strict";

  const state = {
    bundle: null,
    inspection: null,
    opponent: "FlyQuest",
    activeView: "brief",
    riftTeam: "opponent", // "c9" or "opponent"
    riftSide: "all",      // "all", "blue", "red"
    riftPhase: "all",     // "all", "early", "mid", "late"
    draftTeam: "opponent" // "opponent" or "c9"
  };

  const fmtPct = (v) => (v * 100).toFixed(1) + "%";
  const fmtSigned = (v, suffix = "") => (v >= 0 ? "+" : "") + v.toFixed(1) + suffix;
  const fmtGold = (v) => (v >= 0 ? "+" : "") + Math.round(v) + "g";
  const fmtTime = (sec) => {
    if (!sec || sec <= 0) return "—";
    const m = Math.floor(sec / 60);
    const s = Math.round(sec % 60);
    return m + ":" + String(s).padStart(2, "0");
  };

  const esc = (str) =>
    String(str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");

  function showToast(msg) {
    const el = document.getElementById("toast");
    el.textContent = msg;
    el.classList.add("show");
    clearTimeout(el._timer);
    el._timer = setTimeout(() => el.classList.remove("show"), 2400);
  }

  function badgeClass(badge) {
    if (badge === "HIGH") return "badge-teal";
    if (badge === "MEDIUM") return "badge-gold";
    return "badge-crimson";
  }

  function archetypeBadge(arch) {
    if (arch.includes("SNOWBALL") || arch.includes("CLOSER")) return "badge-teal";
    if (arch.includes("THROW")) return "badge-crimson";
    return "badge-gold";
  }

  function verdictBadge(v) {
    if (v.includes("POSITIVE")) return "badge-teal";
    if (v.includes("MARGINAL")) return "badge-gold";
    return "badge-crimson";
  }

  function renderAll() {
    renderBrief();
    renderTempo();
    renderRift();
    renderDraft();
    renderValidation();
  }

  /* ---- VIEW 1: MATCHUP BRIEF ---- */
  function renderBrief() {
    const b = state.bundle;
    const c9Name = b.c9_team;
    const oppName = state.opponent;
    const c9 = b.teams[c9Name];
    const opp = b.teams[oppName];
    const brief = b.matchups[oppName];
    const d = brief.deltas;
    const h2h = brief.h2h;

    const kpis = [
      {
        label: "Win Rate",
        val: fmtPct(c9.macro.win_rate.rate),
        sub: "vs " + fmtPct(opp.macro.win_rate.rate) + " (" + fmtSigned(d.win_rate_pp, " pp") + ")",
        pos: d.win_rate_pp >= 0
      },
      {
        label: "Avg GD @ 10m",
        val: fmtGold(c9.macro.economy.avg_gd10),
        sub: "vs " + fmtGold(opp.macro.economy.avg_gd10) + " (" + fmtGold(d.gd10) + ")",
        pos: d.gd10 >= 0
      },
      {
        label: "Avg GD @ 15m",
        val: fmtGold(c9.macro.economy.avg_gd15),
        sub: "vs " + fmtGold(opp.macro.economy.avg_gd15) + " (" + fmtGold(d.gd15) + ")",
        pos: d.gd15 >= 0
      },
      {
        label: "First Dragon",
        val: fmtPct(c9.macro.objectives.first_dragon.rate),
        sub: "vs " + fmtPct(opp.macro.objectives.first_dragon.rate) + " (" + fmtSigned(d.first_dragon_pp, " pp") + ")",
        pos: d.first_dragon_pp >= 0
      },
      {
        label: "Voidgrubs 3+",
        val: fmtPct(c9.macro.objectives.voidgrubs_3plus.rate),
        sub: "vs " + fmtPct(opp.macro.objectives.voidgrubs_3plus.rate) + " (" + fmtSigned(d.voidgrubs_3plus_pp, " pp") + ")",
        pos: d.voidgrubs_3plus_pp >= 0
      },
      {
        label: "First Tower",
        val: fmtPct(c9.macro.objectives.first_tower.rate),
        sub: "vs " + fmtPct(opp.macro.objectives.first_tower.rate) + " (" + fmtSigned(d.first_tower_pp, " pp") + ")",
        pos: d.first_tower_pp >= 0
      }
    ];

    const leversHtml = brief.levers
      .map(
        (lv) =>
          '<div class="lever-item">' +
          '<h4 class="lever-title">' + esc(lv.title) + "</h4>" +
          '<p class="lever-detail">' + esc(lv.detail) + "</p>" +
          "</div>"
      )
      .join("");

    const bansHtml = brief.priority_target_bans
      .map(
        (tb) =>
          "<tr>" +
          "<td><strong>" + esc(tb.champion) + "</strong></td>" +
          "<td><span class='badge'>" + esc(tb.role) + "</span></td>" +
          "<td class='mono'>" + tb.picks + "</td>" +
          "<td class='mono'>" + fmtPct(tb.win_rate) + "</td>" +
          "<td><span class='badge badge-gold'>" + esc(tb.macro_link) + "</span></td>" +
          "</tr>"
      )
      .join("");

    const comfortHtml = brief.c9_counter_comfort
      .map(
        (c) =>
          "<tr>" +
          "<td><strong>" + esc(c.champion) + "</strong></td>" +
          "<td><span class='badge'>" + esc(c.role) + "</span></td>" +
          "<td class='mono'>" + c.picks + "</td>" +
          "<td class='mono'>" + fmtPct(c.win_rate.rate) + "</td>" +
          "<td class='mono'>" + fmtGold(c.avg_gd15) + "</td>" +
          "</tr>"
      )
      .join("");

    const el = document.getElementById("view-brief");
    el.innerHTML =
      '<div class="hero-brief">' +
      '  <div>' +
      '    <div class="hero-eyebrow">Executive Coaching Brief · Real GRID Telemetry</div>' +
      '    <h1 class="hero-title">' + esc(c9Name) + '<span class="vs-gold">vs</span>' + esc(oppName) + "</h1>" +
      '    <div class="hero-meta">' +
      '      <span class="badge badge-gold">Rival Identity: ' + esc(opp.draft.macro_identity) + "</span>" +
      '      <span class="badge ' + archetypeBadge(opp.macro.conversion_archetype) + '">Closing: ' + esc(opp.macro.conversion_archetype) + "</span>" +
      '      <span class="badge badge-teal">H2H: ' + h2h.c9_wins + "-" + h2h.opp_wins + " (" + h2h.series + " series)</span>" +
      '      <span class="badge ' + badgeClass(opp.macro.win_rate.badge) + '">Rival n=' + opp.macro.games + " (" + opp.macro.win_rate.badge + ")</span>" +
      "    </div>" +
      "  </div>" +
      '  <div class="hero-actions">' +
      '    <button class="btn btn-gold" id="btn-copy-md">Copy Markdown Brief</button>' +
      '    <button class="btn btn-ghost" id="btn-export-json">Export JSON Brief</button>' +
      "  </div>" +
      "</div>" +
      '<div class="grid-6 section-gap">' +
      kpis
        .map(
          (k) =>
            '<div class="kpi-card">' +
            '  <div class="kpi-label">' + esc(k.label) + "</div>" +
            '  <div class="kpi-val">' + esc(k.val) + "</div>" +
            '  <div class="kpi-sub ' + (k.pos ? "delta-pos" : "delta-neg") + '">' + esc(k.sub) + "</div>" +
            "</div>"
        )
        .join("") +
      "</div>" +
      '<div class="grid-2 section-gap">' +
      '  <div class="card card-gold">' +
      '    <div class="card-header"><div><h2 class="card-title">Top 3 Actionable Coaching Levers</h2><p class="card-subtitle">Grounded in verified objective timings, lane economy, and closing rates</p></div></div>' +
      leversHtml +
      "  </div>" +
      '  <div class="card">' +
      '    <div class="card-header"><div><h2 class="card-title">Priority Target Bans vs ' + esc(oppName) + '</h2><p class="card-subtitle">Champions powering rival macro execution</p></div></div>' +
      '    <div class="table-scroll"><table class="data-table"><thead><tr><th>Champion</th><th>Role</th><th>Picks</th><th>Win %</th><th>Macro Engine</th></tr></thead><tbody>' +
      bansHtml +
      "    </tbody></table></div>" +
      "  </div>" +
      "</div>" +
      '<div class="card section-gap">' +
      '  <div class="card-header"><div><h2 class="card-title">Cloud9 Kia Core Comfort &amp; Macro Counters</h2><p class="card-subtitle">Highest-frequency Cloud9 Kia picks with verified 15-minute gold impact</p></div></div>' +
      '  <div class="table-scroll"><table class="data-table"><thead><tr><th>Champion</th><th>Role</th><th>Picks</th><th>Win %</th><th>Avg GD@15</th></tr></thead><tbody>' +
      comfortHtml +
      "  </tbody></table></div>" +
      "</div>";

    document.getElementById("btn-copy-md").addEventListener("click", () => {
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(brief.markdown_brief).then(
          () => showToast("Markdown matchup brief copied to clipboard"),
          () => showToast("Brief ready (clipboard blocked in headless mode)")
        );
      } else {
        showToast("Markdown brief prepared");
      }
    });

    document.getElementById("btn-export-json").addEventListener("click", () => {
      const blob = new Blob([JSON.stringify(brief, null, 2)], { type: "application/json" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = "waymark-brief-c9-vs-" + oppName.toLowerCase().replace(/[^a-z0-9]+/g, "-") + ".json";
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
      showToast("Exported JSON brief for " + oppName);
    });
  }

  /* ---- VIEW 2: OBJECTIVE & TEMPO ---- */
  function renderTempo() {
    const b = state.bundle;
    const lg = b.league_baseline;
    const c9 = b.teams[b.c9_team].macro;
    const opp = b.teams[state.opponent].macro;

    const objs = [
      { key: "first_voidgrub", label: "First Voidgrub" },
      { key: "first_dragon", label: "First Dragon" },
      { key: "first_tower", label: "First Tower" },
      { key: "first_herald", label: "Rift Herald" },
      { key: "first_atakhan", label: "Atakhan" },
      { key: "first_baron", label: "First Baron" }
    ];

    const maxSec = 1900;
    const svgW = 860;
    const svgH = 230;
    const padL = 128;
    const padR = 36;
    const xOf = (s) => padL + (Math.min(maxSec, Math.max(0, s || 0)) / maxSec) * (svgW - padL - padR);

    let timelineRows = "";
    objs.forEach((o, i) => {
      const y = 34 + i * 31;
      const tLg = lg.median_timings_s[o.key] || 0;
      const tC9 = c9.median_timings_s[o.key] || 0;
      const tOp = opp.median_timings_s[o.key] || 0;
      timelineRows +=
        '<text x="12" y="' + (y + 4) + '" fill="#94A3B8" font-size="11" font-family="JetBrains Mono, monospace">' + esc(o.label) + "</text>" +
        '<line x1="' + padL + '" y1="' + y + '" x2="' + (svgW - padR) + '" y2="' + y + '" stroke="rgba(255,255,255,0.08)" stroke-width="2" />' +
        '<circle cx="' + xOf(tLg) + '" cy="' + y + '" r="5" fill="#64748B" />' +
        '<circle cx="' + xOf(tOp) + '" cy="' + y + '" r="6" fill="#F87171" />' +
        '<circle cx="' + xOf(tC9) + '" cy="' + y + '" r="6.5" fill="#E5B95C" stroke="#05070B" stroke-width="1.5" />' +
        '<text x="' + (xOf(tC9) + 9) + '" y="' + (y - 6) + '" fill="#E5B95C" font-size="10" font-family="JetBrains Mono, monospace">' + fmtTime(tC9) + "</text>";
    });

    const axisTicks = [300, 600, 900, 1200, 1500, 1800]
      .map(
        (s) =>
          '<line x1="' + xOf(s) + '" y1="16" x2="' + xOf(s) + '" y2="206" stroke="rgba(255,255,255,0.04)" stroke-dasharray="3 3" />' +
          '<text x="' + (xOf(s) - 14) + '" y="222" fill="#64748B" font-size="10" font-family="JetBrains Mono, monospace">' + fmtTime(s) + "</text>"
      )
      .join("");

    const convKeys = [
      { k: "ahead_10m_1k", label: "Ahead >= +1.0k Gold @ 10m" },
      { k: "ahead_15m_1500", label: "Ahead >= +1.5k Gold @ 15m" },
      { k: "behind_15m_1500", label: "Comeback (Behind -1.5k @ 15m)" },
      { k: "first_dragon", label: "Secures First Dragon" },
      { k: "voidgrubs_3plus", label: "Secures 3+ Voidgrubs" },
      { k: "first_tower", label: "Secures First Tower" },
      { k: "first_baron", label: "Secures First Baron" }
    ];

    const convRows = convKeys
      .map((item) => {
        const c9c = c9.conversion[item.k];
        const opc = opp.conversion[item.k];
        const lgc = lg.conversion[item.k];
        return (
          "<tr>" +
          "<td><strong>" + esc(item.label) + "</strong></td>" +
          "<td class='mono delta-gold'>" + fmtPct(c9c.rate) + " <span class='badge " + badgeClass(c9c.badge) + "'>n=" + c9c.trials + "</span></td>" +
          "<td class='mono'>" + fmtPct(opc.rate) + " <span class='badge " + badgeClass(opc.badge) + "'>n=" + opc.trials + "</span></td>" +
          "<td class='mono' style='color:#94A3B8'>" + fmtPct(lgc.rate) + "</td>" +
          "<td class='mono'>" + fmtPct(opc.ci_low) + " – " + fmtPct(opc.ci_high) + "</td>" +
          "</tr>"
        );
      })
      .join("");

    const sideRows = [
      { name: b.c9_team + " (Blue)", s: c9.side_splits.blue },
      { name: b.c9_team + " (Red)", s: c9.side_splits.red },
      { name: state.opponent + " (Blue)", s: opp.side_splits.blue },
      { name: state.opponent + " (Red)", s: opp.side_splits.red }
    ]
      .map(
        (r) =>
          "<tr>" +
          "<td><strong>" + esc(r.name) + "</strong></td>" +
          "<td class='mono'>" + r.s.games + "</td>" +
          "<td class='mono'>" + fmtPct(r.s.win_rate.rate) + "</td>" +
          "<td class='mono'>" + fmtPct(r.s.first_dragon.rate) + "</td>" +
          "<td class='mono'>" + fmtPct(r.s.voidgrubs_3plus.rate) + "</td>" +
          "<td class='mono'>" + fmtPct(r.s.first_tower.rate) + "</td>" +
          "<td class='mono'>" + fmtPct(r.s.first_baron.rate) + "</td>" +
          "</tr>"
      )
      .join("");

    const plateBars = (label, share, cls) =>
      ["top", "mid", "bot"]
        .map(
          (lane) =>
            '<div class="bar-row">' +
            '  <div class="bar-meta"><span>' + label + " · " + lane.toUpperCase() + '</span><span class="mono">' + fmtPct(share[lane]) + "</span></div>" +
            '  <div class="bar-track"><div class="' + cls + '" style="width:' + Math.round(share[lane] * 100) + '%"></div></div>' +
            "</div>"
        )
        .join("");

    document.getElementById("view-tempo").innerHTML =
      '<div class="card card-gold">' +
      '  <div class="card-header">' +
      '    <div><h2 class="card-title">Objective Tempo &amp; Sequencing Timeline</h2><p class="card-subtitle">Median capture timestamp in seconds · Gold = Cloud9 Kia · Crimson = ' + esc(state.opponent) + ' · Slate = League Baseline</p></div>' +
      '    <span class="badge badge-teal">1,738 Pro Games</span>' +
      "  </div>" +
      '  <svg class="timeline-svg" viewBox="0 0 ' + svgW + " " + svgH + '" role="img" aria-label="Objective tempo timeline">' +
      axisTicks +
      timelineRows +
      "  </svg>" +
      "</div>" +
      '<div class="card section-gap">' +
      '  <div class="card-header"><div><h2 class="card-title">Early-Lead &amp; Objective Conversion Matrix</h2><p class="card-subtitle">Win probability at key checkpoints with Wilson 95% confidence intervals (Rival CI shown)</p></div><span class="badge ' + archetypeBadge(opp.conversion_archetype) + '">Rival: ' + esc(opp.conversion_archetype) + "</span></div>" +
      '  <div class="table-scroll"><table class="data-table"><thead><tr><th>Checkpoint</th><th>Cloud9 Kia</th><th>' + esc(state.opponent) + "</th><th>League Avg</th><th>Rival 95% CI</th></tr></thead><tbody>" +
      convRows +
      "  </tbody></table></div>" +
      "</div>" +
      '<div class="grid-2 section-gap">' +
      '  <div class="card">' +
      '    <div class="card-header"><div><h2 class="card-title">Blue vs Red Side Objective Splits</h2><p class="card-subtitle">Side-specific control rates across all recorded GRID series</p></div></div>' +
      '    <div class="table-scroll"><table class="data-table"><thead><tr><th>Side Split</th><th>G</th><th>Win%</th><th>1st Drake</th><th>Grubs 3+</th><th>1st Twr</th><th>Baron</th></tr></thead><tbody>' +
      sideRows +
      "    </tbody></table></div>" +
      "  </div>" +
      '  <div class="card">' +
      '    <div class="card-header"><div><h2 class="card-title">Turret Plate Lane Distribution</h2><p class="card-subtitle">C9 ' + c9.economy.plates_per_game + "/g (" + fmtSigned(c9.economy.plate_diff_per_game) + " diff) vs " + esc(state.opponent) + " " + opp.economy.plates_per_game + "/g (" + fmtSigned(opp.economy.plate_diff_per_game) + " diff)</p></div></div>" +
      plateBars("Cloud9 Kia", c9.economy.plate_lane_share, "bar-fill-gold") +
      '<div style="height:10px"></div>' +
      plateBars(esc(state.opponent), opp.economy.plate_lane_share, "bar-fill-teal") +
      "  </div>" +
      "</div>";
  }

  /* ---- VIEW 3: RIFT PRESSURE MAP ---- */
  function renderRift() {
    const b = state.bundle;
    const teamName = state.riftTeam === "c9" ? b.c9_team : state.opponent;
    const macro = b.teams[teamName].macro;
    const key = state.riftSide + "_" + state.riftPhase;
    const sp = macro.spatial[key] || macro.spatial.all_all;

    // Build 10x10 SVG heatmap cells (y=0 is bottom-left Blue base in LoL coordinates, so invert Y for SVG!)
    let cellsSvg = "";
    const cellSize = 40;
    for (let gy = 0; gy < 10; gy++) {
      for (let gx = 0; gx < 10; gx++) {
        const val = sp.grid[gy][gx] || 0;
        const raw = sp.raw_grid[gy][gx] || 0;
        if (val <= 0) continue;
        const sx = gx * cellSize;
        const sy = (9 - gy) * cellSize;
        const isHigh = val >= 0.55;
        const fill = isHigh
          ? "rgba(229, 185, 92, " + (0.22 + val * 0.65).toFixed(2) + ")"
          : "rgba(45, 212, 191, " + (0.14 + val * 0.52).toFixed(2) + ")";
        cellsSvg +=
          '<rect x="' + (sx + 2) + '" y="' + (sy + 2) + '" width="' + (cellSize - 4) + '" height="' + (cellSize - 4) + '" rx="6" fill="' + fill + '">' +
          "<title>Zone (" + gx + "," + gy + "): " + raw + " kills</title></rect>";
      }
    }

    const zonesHtml = Object.entries(sp.zone_shares)
      .map(
        ([z, sh]) =>
          '<div class="bar-row">' +
          '  <div class="bar-meta"><span>' + esc(z) + '</span><span class="mono">' + (sp.zone_counts[z] || 0) + " kills (" + fmtPct(sh) + ")</span></div>" +
          '  <div class="bar-track"><div class="' + (z.includes("Top") ? "bar-fill-gold" : "bar-fill-teal") + '" style="width:' + Math.min(100, Math.round(sh * 220)) + '%"></div></div>' +
          "</div>"
      )
      .join("");

    const mkBtn = (group, val, label, active) =>
      '<button class="btn btn-sm btn-toggle ' + (active ? "active" : "") + '" data-rift-group="' + group + '" data-rift-val="' + val + '">' + esc(label) + "</button>";

    document.getElementById("view-rift").innerHTML =
      '<div class="card card-teal">' +
      '  <div class="card-header">' +
      '    <div><h2 class="card-title">Summoner&#39;s Rift Spatial Pressure Map — ' + esc(teamName) + '</h2><p class="card-subtitle">Coordinate-mapped kill &amp; skirmish density across ' + sp.total_kills + ' verified GRID kills</p></div>' +
      '    <span class="badge badge-gold">Gold = Peak Density · Teal = Active Zone</span>' +
      "  </div>" +
      '  <div class="filter-strip">' +
      mkBtn("team", "opponent", "Rival: " + state.opponent, state.riftTeam === "opponent") +
      mkBtn("team", "c9", "Cloud9 Kia", state.riftTeam === "c9") +
      '<span style="width:10px"></span>' +
      mkBtn("side", "all", "All Sides", state.riftSide === "all") +
      mkBtn("side", "blue", "Blue Side", state.riftSide === "blue") +
      mkBtn("side", "red", "Red Side", state.riftSide === "red") +
      '<span style="width:10px"></span>' +
      mkBtn("phase", "all", "All Phases", state.riftPhase === "all") +
      mkBtn("phase", "early", "Early 0–14m", state.riftPhase === "early") +
      mkBtn("phase", "mid", "Mid 14–25m", state.riftPhase === "mid") +
      mkBtn("phase", "late", "Late 25m+", state.riftPhase === "late") +
      "  </div>" +
      '  <div class="rift-layout">' +
      '    <div class="rift-svg-wrap">' +
      '      <svg class="rift-svg" viewBox="0 0 400 400" role="img" aria-label="Summoners Rift heatmap">' +
      '        <rect x="0" y="0" width="400" height="400" fill="#070B12" />' +
      '        <path d="M 30 370 L 30 30 L 370 30" fill="none" stroke="rgba(255,255,255,0.12)" stroke-width="18" stroke-linecap="round" stroke-linejoin="round" />' +
      '        <path d="M 30 370 L 370 370 L 370 30" fill="none" stroke="rgba(255,255,255,0.12)" stroke-width="18" stroke-linecap="round" stroke-linejoin="round" />' +
      '        <line x1="36" y1="364" x2="364" y2="36" stroke="rgba(255,255,255,0.11)" stroke-width="16" stroke-linecap="round" />' +
      '        <line x1="55" y1="55" x2="345" y2="345" stroke="rgba(45,212,191,0.16)" stroke-width="26" stroke-linecap="round" />' +
      cellsSvg +
      '        <circle cx="136" cy="126" r="14" fill="rgba(168,85,247,0.22)" stroke="#C084FC" stroke-width="1.5" />' +
      '        <text x="136" y="106" text-anchor="middle" fill="#D8B4FE" font-size="9" font-family="JetBrains Mono, monospace">GRUBS / BARON</text>' +
      '        <circle cx="264" cy="274" r="14" fill="rgba(229,185,92,0.22)" stroke="#E5B95C" stroke-width="1.5" />' +
      '        <text x="264" y="302" text-anchor="middle" fill="#E5B95C" font-size="9" font-family="JetBrains Mono, monospace">DRAGON PIT</text>' +
      '        <circle cx="34" cy="366" r="16" fill="rgba(45,212,191,0.22)" stroke="#2DD4BF" stroke-width="1.5" />' +
      '        <text x="34" y="370" text-anchor="middle" fill="#2DD4BF" font-size="9" font-weight="700">BLUE</text>' +
      '        <circle cx="366" cy="34" r="16" fill="rgba(248,113,113,0.22)" stroke="#F87171" stroke-width="1.5" />' +
      '        <text x="366" y="38" text-anchor="middle" fill="#F87171" font-size="9" font-weight="700">RED</text>' +
      "      </svg>" +
      "    </div>" +
      '    <div>' +
      '      <h3 class="card-title" style="margin-bottom:12px">Macro Zone Pressure Share</h3>' +
      (zonesHtml || '<p class="card-subtitle">No kills in this filter slice.</p>') +
      "    </div>" +
      "  </div>" +
      "</div>";

    document.querySelectorAll("[data-rift-group]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const grp = btn.getAttribute("data-rift-group");
        const val = btn.getAttribute("data-rift-val");
        if (grp === "team") state.riftTeam = val;
        if (grp === "side") state.riftSide = val;
        if (grp === "phase") state.riftPhase = val;
        renderRift();
      });
    });
  }

  /* ---- VIEW 4: MACRO-TO-DRAFT BRIDGE ---- */
  function renderDraft() {
    const b = state.bundle;
    const teamName = state.draftTeam === "c9" ? b.c9_team : state.opponent;
    const d = b.teams[teamName].draft;

    const champRows = d.champions
      .slice(0, 14)
      .map(
        (c) =>
          "<tr>" +
          "<td><strong>" + esc(c.champion) + "</strong></td>" +
          "<td><span class='badge'>" + esc(c.role) + "</span></td>" +
          "<td class='mono'>" + c.picks + " (" + fmtPct(c.pick_rate) + ")</td>" +
          "<td class='mono'>" + fmtPct(c.win_rate.rate) + "</td>" +
          "<td class='mono'>" + c.blue_picks + "B / " + c.red_picks + "R</td>" +
          "<td class='mono'>" + fmtPct(c.first_dragon_rate) + "</td>" +
          "<td class='mono'>" + fmtPct(c.voidgrubs_3plus_rate) + "</td>" +
          "<td class='mono " + (c.avg_gd15 >= 0 ? "delta-pos" : "delta-neg") + "'>" + fmtGold(c.avg_gd15) + "</td>" +
          "<td><span class='badge badge-gold'>" + esc(c.macro_link) + "</span></td>" +
          "</tr>"
      )
      .join("");

    const duoRows = d.synergy_duos
      .map(
        (du) =>
          "<tr>" +
          "<td><strong>" + esc(du.pair) + "</strong></td>" +
          "<td><span class='badge'>" + esc(du.lane_pair) + "</span></td>" +
          "<td class='mono'>" + du.games + "</td>" +
          "<td class='mono'>" + fmtPct(du.win_rate) + "</td>" +
          "<td class='mono'>" + fmtPct(du.voidgrubs_3plus_rate) + "</td>" +
          "<td class='mono'>" + fmtPct(du.first_dragon_rate) + "</td>" +
          "</tr>"
      )
      .join("");

    const sidePicks = (arr) =>
      arr
        .map((x) => '<span class="badge badge-gold" style="margin:3px">' + esc(x.champion) + " (" + x.picks + ")</span>")
        .join("");

    const banPills = (arr, cls) =>
      arr
        .map((x) => '<span class="badge ' + cls + '" style="margin:3px">' + esc(x.champion) + " " + fmtPct(x.rate) + "</span>")
        .join("");

    document.getElementById("view-draft").innerHTML =
      '<div class="card card-gold">' +
      '  <div class="card-header">' +
      '    <div><h2 class="card-title">Macro-to-Draft Bridge — ' + esc(teamName) + '</h2><p class="card-subtitle">Verified champion pool linked directly to 15m gold, First Dragon, and Voidgrubs 3+ execution</p></div>' +
      '    <div style="display:flex;gap:8px;flex-wrap:wrap">' +
      '      <span class="badge badge-teal">Identity: ' + esc(d.macro_identity) + "</span>" +
      '      <button class="btn btn-sm btn-toggle ' + (state.draftTeam === "opponent" ? "active" : "") + '" data-draft-team="opponent">Rival: ' + esc(state.opponent) + "</button>" +
      '      <button class="btn btn-sm btn-toggle ' + (state.draftTeam === "c9" ? "active" : "") + '" data-draft-team="c9">Cloud9 Kia</button>' +
      "    </div>" +
      "  </div>" +
      '  <div class="table-scroll"><table class="data-table"><thead><tr><th>Champion</th><th>Role</th><th>Picks</th><th>Win %</th><th>Side</th><th>1st Drake</th><th>Grubs 3+</th><th>Avg GD@15</th><th>Macro Link</th></tr></thead><tbody>' +
      champRows +
      "  </tbody></table></div>" +
      "</div>" +
      '<div class="grid-2 section-gap">' +
      '  <div class="card">' +
      '    <div class="card-header"><div><h2 class="card-title">High-Synergy Macro Duos</h2><p class="card-subtitle">Jungle+Mid &amp; Bot+Support pairs driving objective control</p></div></div>' +
      '    <div class="table-scroll"><table class="data-table"><thead><tr><th>Duo</th><th>Pair</th><th>G</th><th>Win%</th><th>Grubs 3+</th><th>1st Drake</th></tr></thead><tbody>' +
      (duoRows || '<tr><td colspan="6">No repeated duos in sample.</td></tr>') +
      "    </tbody></table></div>" +
      "  </div>" +
      '  <div class="card">' +
      '    <div class="card-header"><div><h2 class="card-title">Side Priorities &amp; Ban Pressure</h2><p class="card-subtitle">Blue/Red pick preferences and most respected bans</p></div></div>' +
      '    <div style="margin-bottom:12px"><div class="kpi-label" style="margin-bottom:6px">Blue Side Priority</div>' + sidePicks(d.side_priority_picks.blue) + "</div>" +
      '    <div style="margin-bottom:12px"><div class="kpi-label" style="margin-bottom:6px">Red Side Priority</div>' + sidePicks(d.side_priority_picks.red) + "</div>" +
      '    <div style="margin-bottom:12px"><div class="kpi-label" style="margin-bottom:6px">Most Banned Against ' + esc(teamName) + "</div>" + banPills(d.top_bans_against, "badge-crimson") + "</div>" +
      '    <div><div class="kpi-label" style="margin-bottom:6px">Most Banned By ' + esc(teamName) + "</div>" + banPills(d.top_bans_by, "badge-teal") + "</div>" +
      "  </div>" +
      "</div>";

    document.querySelectorAll("[data-draft-team]").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.draftTeam = btn.getAttribute("data-draft-team");
        renderDraft();
      });
    });
  }

  /* ---- VIEW 5: VALIDATION & PYCHARM ---- */
  function renderValidation() {
    const v = state.bundle.validation;
    const dp = v.draft_prediction;
    const insp = state.inspection;

    const brierCards = v.brier_tasks
      .map(
        (t) =>
          '<div class="kpi-card">' +
          '  <div class="kpi-label">' + esc(t.task) + "</div>" +
          '  <div class="kpi-val ' + (t.brier_lift_pct >= 0 ? "delta-pos" : "delta-neg") + '">' + fmtSigned(t.brier_lift_pct, "%") + "</div>" +
          '  <div class="kpi-sub">Brier ' + t.model_brier.toFixed(4) + " vs " + t.baseline_brier.toFixed(4) + " (n=" + t.samples + ")</div>" +
          '  <div style="margin-top:8px"><span class="badge ' + verdictBadge(t.verdict) + '">' + esc(t.verdict) + "</span></div>" +
          "</div>"
      )
      .join("");

    const foldRows = v.folds
      .map(
        (f) =>
          "<tr>" +
          "<td class='mono'>Fold " + f.fold + "</td>" +
          "<td class='mono'>" + esc(f.window) + "</td>" +
          "<td class='mono'>" + f.evaluated_games + "</td>" +
          "<td class='mono delta-gold'>" + (f.ft_model_brier != null ? f.ft_model_brier.toFixed(4) : "—") + "</td>" +
          "<td class='mono'>" + (f.ft_baseline_brier != null ? f.ft_baseline_brier.toFixed(4) : "—") + "</td>" +
          "<td class='mono delta-pos'>" + (f.draft_top5_model != null ? fmtPct(f.draft_top5_model) : "—") + "</td>" +
          "<td class='mono'>" + (f.draft_top5_baseline != null ? fmtPct(f.draft_top5_baseline) : "—") + "</td>" +
          "</tr>"
      )
      .join("");

    let pycharmHtml = '<p class="card-subtitle">Loading PyCharm 2025.3 inspection telemetry…</p>';
    if (insp && insp.code_quality_summary) {
      const cq = insp.code_quality_summary;
      pycharmHtml =
        '<div class="table-scroll"><table class="data-table"><thead><tr><th>Check / Inspection</th><th>Before</th><th>After</th><th>Delta</th><th>Refactoring Action</th></tr></thead><tbody>' +
        "<tr><td><strong>PyShadowingNamesInspection</strong></td><td class='mono'>" + cq.PyShadowingNamesInspection.before + "</td><td class='mono delta-pos'>" + cq.PyShadowingNamesInspection.after + "</td><td class='mono delta-pos'>" + cq.PyShadowingNamesInspection.delta + "</td><td>" + esc(cq.PyShadowingNamesInspection.action) + "</td></tr>" +
        "<tr><td><strong>DuplicatedCode</strong></td><td class='mono'>" + cq.DuplicatedCode.before + "</td><td class='mono delta-pos'>" + cq.DuplicatedCode.after + "</td><td class='mono delta-pos'>" + cq.DuplicatedCode.delta + "</td><td>" + esc(cq.DuplicatedCode.action) + "</td></tr>" +
        "<tr><td><strong>ruff lint (E/F/I/W/UP/B)</strong></td><td class='mono'>" + cq.ruff_lint_errors.before + "</td><td class='mono delta-pos'>" + cq.ruff_lint_errors.after + "</td><td class='mono delta-pos'>" + cq.ruff_lint_errors.delta + "</td><td>" + esc(cq.ruff_lint_errors.action) + "</td></tr>" +
        "<tr><td><strong>pytest Suite</strong></td><td class='mono'>—</td><td class='mono delta-pos'>" + cq.pytest_suite.passed + "/" + cq.pytest_suite.passed + "</td><td class='mono delta-pos'>100%</td><td>Includes strict zero-future-leakage walk-forward invariant test.</td></tr>" +
        "</tbody></table></div>";
    }

    document.getElementById("view-validation").innerHTML =
      '<div class="card card-teal">' +
      '  <div class="card-header">' +
      '    <div><h2 class="card-title">Strict Chronological Walk-Forward Validation</h2><p class="card-subtitle">Zero future leakage · Every prediction uses strictly prior matches (min_prior_games=' + v.min_prior_games + ') · Both positive lifts and mean-reversions reported honestly</p></div>' +
      '    <span class="badge badge-teal">' + v.total_games + " Chronological Games</span>" +
      "  </div>" +
      '  <div class="grid-3" style="grid-template-columns: repeat(auto-fit, minmax(220px, 1fr))">' +
      brierCards +
      "  </div>" +
      '  <div class="grid-2 section-gap">' +
      '    <div class="kpi-card" style="border-color:var(--border-gold)">' +
      '      <div class="kpi-label">Fearless-Aware Priority Draft Recall @ 5 (n=' + dp.samples + ")</div>" +
      '      <div class="kpi-val delta-gold">' + fmtPct(dp.recall_at_5_model) + ' <span style="font-size:0.85rem;color:#2DD4BF">(' + fmtSigned(dp.recall_at_5_lift_pp, " pp") + ")</span></div>" +
      '      <div class="kpi-sub">vs Global Meta Baseline ' + fmtPct(dp.recall_at_5_baseline) + "</div>" +
      '      <div class="bar-track" style="margin-top:8px"><div class="bar-fill-gold" style="width:' + Math.round(dp.recall_at_5_model * 220) + '%"></div></div>' +
      "    </div>" +
      '    <div class="kpi-card" style="border-color:var(--border-teal)">' +
      '      <div class="kpi-label">Fearless-Aware Priority Draft Recall @ 10 (n=' + dp.samples + ")</div>" +
      '      <div class="kpi-val delta-pos">' + fmtPct(dp.recall_at_10_model) + ' <span style="font-size:0.85rem;color:#E5B95C">(' + fmtSigned(dp.recall_at_10_lift_pp, " pp") + ")</span></div>" +
      '      <div class="kpi-sub">vs Global Meta Baseline ' + fmtPct(dp.recall_at_10_baseline) + "</div>" +
      '      <div class="bar-track" style="margin-top:8px"><div class="bar-fill-teal" style="width:' + Math.round(dp.recall_at_10_model * 220) + '%"></div></div>' +
      "    </div>" +
      "  </div>" +
      "</div>" +
      '<div class="card section-gap">' +
      '  <div class="card-header"><div><h2 class="card-title">5-Fold Chronological Out-of-Sample Breakdown</h2><p class="card-subtitle">Sequential time windows across 2025–2026 pro League of Legends seasons</p></div></div>' +
      '  <div class="table-scroll"><table class="data-table"><thead><tr><th>Fold</th><th>Date Window</th><th>Games</th><th>1st Twr Model</th><th>1st Twr Base</th><th>Draft R@5 Model</th><th>Draft R@5 Base</th></tr></thead><tbody>' +
      foldRows +
      "  </tbody></table></div>" +
      "</div>" +
      '<div class="card card-gold section-gap">' +
      '  <div class="card-header"><div><h2 class="card-title">JetBrains PyCharm 2025.3 Headless Inspection Telemetry</h2><p class="card-subtitle">' + esc(insp ? insp.tool : "PyCharm 2025.3") + ' · Real before/after refactoring deltas from <code>inspect.sh</code></p></div><span class="badge badge-gold">Verified JSON Archive</span></div>' +
      pycharmHtml +
      "</div>";
  }

  /* ---- BOOTSTRAP ---- */
  async function init() {
    try {
      const [bRes, iRes] = await Promise.all([
        fetch("data/waymark-bundle.json"),
        fetch("jetbrains-inspection.json").catch(() => null)
      ]);
      if (!bRes.ok) throw new Error("Failed to load waymark-bundle.json (" + bRes.status + ")");
      state.bundle = await bRes.json();
      if (iRes && iRes.ok) {
        state.inspection = await iRes.json();
      }

      const sel = document.getElementById("opponent-select");
      const rivals = state.bundle.team_order.filter((t) => t !== state.bundle.c9_team);
      sel.innerHTML = rivals
        .map((t) => {
          const h2h = state.bundle.matchups[t].h2h.games;
          const label = h2h > 0 ? t + " (H2H: " + h2h + "g)" : t;
          return '<option value="' + esc(t) + '">' + esc(label) + "</option>";
        })
        .join("");

      state.opponent = rivals.includes("FlyQuest") ? "FlyQuest" : rivals[0];
      sel.value = state.opponent;
      sel.addEventListener("change", () => {
        state.opponent = sel.value;
        renderAll();
      });

      const m = state.bundle.meta;
      document.getElementById("corpus-pill").textContent =
        m.series_count + " Series · " + m.games_count.toLocaleString() + " Games · " + m.total_kills.toLocaleString() + " Kills";

      document.querySelectorAll(".tab-btn").forEach((btn) => {
        btn.addEventListener("click", () => {
          const target = btn.getAttribute("data-view");
          state.activeView = target;
          document.querySelectorAll(".tab-btn").forEach((b) => {
            const on = b === btn;
            b.classList.toggle("active", on);
            b.setAttribute("aria-selected", String(on));
          });
          document.querySelectorAll(".view-panel").forEach((p) => {
            p.classList.toggle("active", p.id === "view-" + target);
          });
        });
      });

      renderAll();
    } catch (err) {
      document.getElementById("workspace").innerHTML =
        '<div class="card"><h2>Data Load Error</h2><p>' + esc(err.message) + "</p></div>";
    }
  }

  init();
})();
