/* Pure helpers shared by the site and tests/core.test.js. No DOM access here. */
'use strict';
const AtlasCore = {
  SYNONYMS: [
    [/\bvlms\b|\bvision[- ]language( models?)?\b/g, 'vlm'],
    [/\bllms\b|\blarge language models?\b/g, 'llm'],
    [/\bretrieval[- ]augmented( generation)?\b/g, 'rag'],
    [/\bnatural language processing\b/g, 'nlp'],
    [/\bmodel context protocol\b/g, 'mcp'],
    [/\boptical character recognition\b/g, 'ocr'],
    [/\bgen ?ai\b/g, 'generative ai'],
    [/\bcv\b|\bmachine vision\b/g, 'computer vision'],
    [/\brl\b/g, 'reinforcement learning'],
    [/\basr\b|\bspeech[- ]to[- ]text\b/g, 'speech recognition'],
    [/\btts\b|\btext-to-speech\b/g, 'text to speech'],
    [/\bneural networks?\b/g, 'deep learning'],
    [/\bxai\b/g, 'explainable ai'],
    [/\buavs?\b|\bdrones\b/g, 'drone'],
    [/\bagentic\b/g, 'agent'],
    [/\bself[- ]driving( cars?| vehicles?)?\b|\bdriverless( cars?| vehicles?)?\b|\bautonomous (cars?|vehicles?)\b/g, 'autonomous driving'],
    [/\b(video ?)?games?\b/g, 'gaming'],
  ],
  // Finance filters: matched on tags and description, since a word search for
  // "credit" would also return tax credits. Finance also covers all of Fintech.
  FINANCE_FILTERS: {
    'Finance': /\b(financ\w*|bank(s|ing)?|accounting|bookkeeping)\b/,
    'Trading & investing': /\b(trading|invest(ing|ments?|ors?)|stocks?|portfolio|wealth|capital markets|securiti[sz]ation)\b/,
    'Credit & lending': /(?<!tax )\bcredit\b(?! unions?)|\b(lend(ing|ers?)?|loans?|mortgages?)\b/,
    'Fraud detection': /\b(fraud\w*|money[- ]laundering|financial crimes?|manipulated|altered)\b/,
    'Insurance': /\b(insurance|insurers?|insurtech)\b/,
  },
  financeFilters(company) {
    const text = AtlasCore.fold([...(company.tags || []), company.description].join(' | '));
    return Object.entries(AtlasCore.FINANCE_FILTERS)
      .filter(([name, pattern]) => pattern.test(text) || (name === 'Finance' && company.category === 'Fintech'))
      .map(([name]) => name);
  },
  // Accent- and case-insensitive form, so "montreal" matches "Montréal".
  fold(text) {
    return String(text ?? '').normalize('NFD').replace(/\p{M}/gu, '').toLowerCase().trim();
  },
  // Rewrite other names for a topic to the one used in the data.
  canonical(foldedQuery) {
    return AtlasCore.SYNONYMS.reduce((q, [pattern, name]) => q.replace(pattern, name), foldedQuery);
  },
  // Every word must appear somewhere, in any order. Short words such as "rag"
  // must start a word, so they do not match inside "storage".
  matchesQuery(foldedText, query) {
    return AtlasCore.canonical(AtlasCore.fold(query)).split(/\s+/).every(word =>
      word.length > 3 ? foldedText.includes(word) : ` ${foldedText}`.replace(/[^\p{L}\p{N}]+/gu, ' ').includes(` ${word}`));
  },
  // Quote a CSV cell and stop spreadsheets from running it as a formula.
  csvCell(value) {
    const text = String(value ?? '');
    const safe = /^[=+\-@\t\r]/.test(text) ? `'${text}` : text;
    return `"${safe.replaceAll('"', '""')}"`;
  },
  // Greedily merge points whose on-screen distance is below `radius` pixels.
  clusterPoints(points, radius) {
    const clusters = [];
    for (const p of [...points].sort((a, b) => b.count - a.count)) {
      const near = clusters.find(c => Math.hypot(c.x - p.x, c.y - p.y) < radius);
      if (near) { near.count += p.count; near.members.push(p); }
      else clusters.push({x: p.x, y: p.y, count: p.count, members: [p]});
    }
    return clusters;
  },
};
if (typeof module !== 'undefined') module.exports = AtlasCore;
