"use strict";

const data = JSON.parse(document.getElementById("data").textContent);
const get = id => document.getElementById(id);
const format = n => n.toLocaleString("en-US");
const esc = value => String(value).replace(/[&<>"']/g, c =>
  ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));
// Peak RSS values are dyadic. Match the report's round-to-even display.
const memory = n => {
  const scaled = n*100, low = Math.floor(scaled);
  if (scaled-low===0.5) return ((low+low%2)/100).toFixed(2);
  return n.toFixed(2);
};
const sum = values => values.reduce((a, b) => a + b, 0);
const median = values => {
  const sorted = [...values].sort((a, b) => a - b);
  const mid = Math.floor(values.length / 2);
  return sorted.length % 2 ? sorted[mid] : (sorted[mid - 1] + sorted[mid]) / 2;
};
const allRounds = Array.from({length: data.repeats}, (_, i) => i);
const solvers = data.solvers;
const selectedRows = () => get("round").value === "all" ? allRounds : [Number(get("round").value)];
const completed = (trial, cutoff) => (trial[0] === "SAT" || trial[0] === "UNSAT") && trial[1] <= cutoff;
const penalty = (trial, cutoff) => completed(trial, cutoff) ? trial[1] : 2 * cutoff;
const pageSize = 12;
let highlighted = null;
let page = 0, sortColumn = "name", ascending = true;
let subset = [], roundIds = [], limit = data.limit, statistics = [], entries = [];

function init() {
  const base = "https://github.com/PolloXDDD/K-SAT-SOLVER";
  get("revision").textContent = data.revision.slice(0, 9);
  get("source").href = base + "/tree/" + data.revision;
  get("protocol").href = base + "/blob/main/docs/protocol.md";
  get("suite").textContent = data.suite === "final" ? "Held-out evaluation" :
    (data.suite === "storage" ? "Storage experiment" : "Development experiment");
  get("description").textContent = format(data.cases.length) + " inputs · " + solvers.length +
    " configurations · " + format(data.cases.length * data.repeats * solvers.length) + " recorded trials";
  get("method").textContent = "One process at a time on " + data.processor + " with " + data.limit +
    " seconds and " + format(data.memory) + " MiB of address space per run. The score includes model output. " +
    "Memory is measured as peak resident set size (RSS) in MiB.";
  const families = [...new Set(data.cases.map(c => c.family))].sort((a,b) =>
    data.families[a].localeCompare(data.families[b]));
  get("family").add(new Option("All families", "all"));
  if (data.suite === "final") {
    get("family").add(new Option("All generated", "generated"));
    get("family").add(new Option("All SATLIB", "public"));
  }
  for (const f of families) get("family").add(new Option(data.families[f], f));
  if (data.cases.some(c => !c.expected)) get("answer").add(new Option("Undecided", "unknown"));
  for (const r of allRounds) get("round").add(new Option("Round " + (r + 1), r));
  get("legend").innerHTML = solvers.map(s =>
    '<button data-id="' + s.id + '" aria-pressed="false" title="Highlight ' + esc(s.name) +
    '"><i class="swatch" style="background:' + s.color + '"></i>' + esc(s.name) + '</button>').join("");
  for (const button of get("legend").querySelectorAll("button")) {
    button.onclick = () => {
      highlighted = highlighted===button.dataset.id ? null : button.dataset.id;
      chart();
    };
  }
  for (const name of ["family", "answer", "round"]) get(name).addEventListener("change", update);
  get("budget").addEventListener("input", update);
  get("reset").onclick = () => {
    for (const name of ["family", "answer", "round"]) get(name).value = "all";
    get("search").value = "";
    get("budget").value = "100";
    highlighted = null;
    sortColumn = "name";
    ascending = true;
    update();
  };
  get("search").oninput = () => { page = 0; renderCases(); };
  get("prev").onclick = () => { --page; renderCases(); };
  get("next").onclick = () => { ++page; renderCases(); };
  get("close").onclick = () => get("details").close();
  get("download").onclick = download;
  window.addEventListener("resize", chart);
  update();
}

function update() {
  const family = get("family").value, answer = get("answer").value;
  const fraction = Number(get("budget").value) / 100;
  limit = Math.round(1000 * data.limit * Math.pow(0.01 / data.limit, 1 - fraction)) / 1000;
  get("budgetValue").textContent = limit + " s";
  get("budget").setAttribute("aria-valuetext", limit + " seconds");
  roundIds = selectedRows();
  subset = data.cases.filter(c => {
    const fromArchive = ["flat", "uf", "uuf", "hole"].includes(c.family);
    return (family === "all" || c.family === family || (family === "public" && fromArchive) ||
            (family === "generated" && !fromArchive)) &&
      (answer === "all" || (c.expected || "unknown") === answer);
  });
  get("scenario").textContent = limit < data.limit ?
    "Rescored at " + limit + " s using observed times. Memory and the trial details still show the original runs." :
    "Original " + data.limit + " s limit. The slider estimates how reduced budgets would affect scores.";
  get("scenario").classList.toggle("rescore", limit < data.limit);
  get("count").textContent = format(subset.length) + " selected inputs";
  get("download").disabled = !subset.length;
  statistics = !subset.length ? [] : solvers.map((solver, index) => {
    const trials = subset.flatMap(c => roundIds.map(i => c.runs[index][i]));
    const times = trials.filter(t => completed(t, limit)).map(t => t[1]).sort((a,b) => a-b);
    const stable = subset.filter(c => roundIds.every(i => completed(c.runs[index][i], limit))).length;
    const scores = trials.map(t => penalty(t, limit));
    const rss = trials.map(t => t[2] / 1024);
    return {solver, times, stable, par: sum(scores) / trials.length, n: trials.length,
            med: median(rss), max: Math.max(...rss)};
  });
  const leaders = [...statistics].sort((a,b) => a.par - b.par);
  get("leaders").innerHTML = leaders.map(r =>
    '<tr><td><i class="swatch" style="background:' + r.solver.color + '"></i>' + esc(r.solver.name) +
    '</td><td>' + r.par.toFixed(4) + '</td><td>' + format(r.times.length) + ' / ' + format(r.n) +
    '</td><td>' + r.stable + ' / ' + subset.length + '</td><td>' + format(r.n-r.times.length) +
    '</td><td>' + memory(r.med) + '</td><td>' + memory(r.max) + '</td></tr>'
  ).join("") || '<tr><td colspan="7">No matching input. Try another filter.</td></tr>';
  entries = subset.map((c,index) => ({c,index, scores: solvers.map((_,s) =>
    sum(roundIds.map(r => penalty(c.runs[s][r],limit))) / roundIds.length)}));
  chart();
  page = 0;
  renderCases();
}

function chart() {
  const w = Math.max(290,get("curve").clientWidth), h = w < 550 ? 234 : 290;
  const left = 45, right = w - 24, top = 19, bottom = h - 43;
  const x = t => left + (right-left) * Math.log(Math.max(t,0.001)/0.001) / Math.log(limit/0.001);
  const y = solved => bottom - (bottom-top) * solved / Math.max(1,subset.length);
  let svg = '<svg role="img" aria-label="Solved inputs by wall time" viewBox="0 0 ' +
    w + ' ' + h + '" font-family="system-ui" font-size="12" fill="#53657a">';
  const count = Math.min(5,subset.length);
  for (let i=0; i<=count; i++) {
    const value = Math.round(i * subset.length / Math.max(1,count));
    svg += '<path d="M' + left + ',' + y(value) + 'H' + right + '" stroke="#e1e7ee"/>' +
      '<text x="' + (left-10) + '" y="' + (y(value)+4) + '" text-anchor="end">' + value + '</text>';
  }
  let prev = -100;
  const ticks = [0.001,0.003,0.01,0.03,0.1,0.3,1,2,3,5];
  for (const t of [...ticks.filter(t => t < limit), limit]) {
    const pos = x(t);
    if (t < limit && (pos - prev < 58 || right - pos < 56)) continue;
    prev = pos;
    svg += '<path d="M' + pos + ',' + top + 'V' + bottom + '" stroke="#edf0f5"/>' +
      '<text x="' + pos + '" y="' + (bottom+18) + '" text-anchor="middle">' + t + '</text>';
  }
  for (const button of get("legend").querySelectorAll("button"))
    button.setAttribute("aria-pressed", String(highlighted===button.dataset.id));
  const ordered = [...statistics].sort((a,b) =>
    Number(a.solver.id===highlighted)-Number(b.solver.id===highlighted));
  for (const item of ordered) {
    const opacity = !highlighted || highlighted===item.solver.id ? 0.95 : 0.13;
    let line = "M" + left + "," + bottom;
    item.times.forEach((t, i) => {
      line += "H" + x(t).toFixed(2) + "V" + y((i+1)/roundIds.length).toFixed(2);
    });
    svg += '<path d="' + line + 'H' + right + '" fill="none" stroke="' + item.solver.color +
      '" stroke-width="2" opacity="' + opacity + '"><title>' + esc(item.solver.name) + '</title></path>';
  }
  get("curve").innerHTML = svg + '<text x="' + ((left+right)/2) + '" y="' + (h-3) +
    '" text-anchor="middle">Wall time in seconds · log scale</text></svg>';
}

function renderCases() {
  const columns = [["name","Input"],["answer","Answer"],...solvers.map((s,i) => [String(i),s.name])];
  get("caseColumns").innerHTML = "<tr>" + columns.map(([key,label]) =>
    '<th aria-sort="' + (sortColumn===key ? (ascending ? "ascending" : "descending") : "none") +
    '"><button data-col="' + key + '">' + esc(label) +
    (sortColumn===key ? (ascending ? " ↑" : " ↓") : "") + "</button></th>").join("") + "</tr>";
  for (const button of get("caseColumns").querySelectorAll("button")) {
    button.onclick = () => {
      const key = button.dataset.col;
      ascending = key === sortColumn ? !ascending : key === "name";
      sortColumn = key;
      page = 0;
      renderCases();
      get("caseColumns").querySelector('[data-col="' + key + '"]').focus();
    };
  }
  const query = get("search").value.trim().toLowerCase();
  const selected = entries.filter(e => e.c.name.toLowerCase().includes(query));
  const numeric = new Intl.Collator("en", {numeric:true});
  selected.sort((a,b) => {
    let cmp;
    if (sortColumn === "name") cmp = numeric.compare(a.c.name,b.c.name);
    else if (sortColumn === "answer") cmp = numeric.compare(a.c.expected||"",b.c.expected||"");
    else cmp = a.scores[Number(sortColumn)] - b.scores[Number(sortColumn)];
    return (ascending ? cmp : -cmp) || numeric.compare(a.c.name,b.c.name);
  });
  const start = page * pageSize, end = Math.min(start+pageSize,selected.length);
  get("cases").innerHTML = selected.slice(start,end).map(e => {
    const best = Math.min(...e.scores);
    let html = '<tr><td><button class="link" data-row="' + e.index + '">' + esc(e.c.name) +
      '</button></td><td>' + (e.c.expected || "—") + "</td>";
    e.scores.forEach((score,i) => {
      const solved = roundIds.filter(r => completed(e.c.runs[i][r],limit)).length;
      const style = !solved ? "missed" : score === best ? "best" : "";
      html += '<td class="' + style + '" title="' + solved + ' of ' + roundIds.length +
        ' trials solved">' + (solved ? score.toFixed(4) : "—") + "</td>";
    });
    return html + "</tr>";
  }).join("") || '<tr><td colspan="' + columns.length + '">No matching input</td></tr>';
  for (const button of get("cases").querySelectorAll("button"))
    button.onclick = () => inspect(subset[Number(button.dataset.row)]);
  get("pageLabel").textContent = selected.length ?
    (start+1) + "–" + end + " of " + selected.length + " inputs · — means no solved trials" : "0 inputs";
  get("prev").disabled = page===0;
  get("next").disabled = end>=selected.length;
}

function inspect(c) {
  get("detailTitle").textContent = c.name;
  get("detailInfo").textContent = data.families[c.family] + " · " + format(c.n) + " variables · " +
    format(c.m) + " clauses · Original " + data.limit + " s limit";
  let html = "";
  solvers.forEach((s,index) => roundIds.forEach(r => {
    const [status, time, kib, cpu] = c.runs[index][r];
    html += "<tr><td>" + esc(s.name) + "</td><td>" + (r+1) + "</td><td>" +
      status + "</td><td>" + time.toFixed(5) + "</td><td>" + cpu.toFixed(5) +
      "</td><td>" + memory(kib/1024) + "</td></tr>";
  }));
  get("detailRows").innerHTML = html;
  get("detailProof").textContent = c.proofs.length ?
    "Verified UNSAT proofs for this input were generated by " + c.proofs.map(id =>
      solvers.find(s => s.id===id)?.name || id).join(", ") + "." :
    (c.runs.flat().some(run => run[0]==="SAT") ? "All reported SAT witnesses satisfied every clause." :
     "No solver finished this input within the measured limit.");
  get("details").showModal();
}

function download() {
  const header = "input,family,solver,round,observed_result,wall_s,cpu_s,peak_rss_kib,selected_limit_s,selected_par2_s";
  const lines = [header];
  for (const c of subset) solvers.forEach((s,i) => roundIds.forEach(r => {
    const t = c.runs[i][r];
    lines.push([c.name,c.family,s.id,r+1,t[0],t[1],t[3],t[2],limit,penalty(t,limit)].join(","));
  }));
  const blob = new Blob([lines.join("\n") + "\n"], {type:"text/csv;charset=utf-8"});
  const link = document.createElement("a");
  link.href = URL.createObjectURL(blob);
  link.download = "ksat-" + data.suite + "-trials.csv";
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 1000);
}

init();
