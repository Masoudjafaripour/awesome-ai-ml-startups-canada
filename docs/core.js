/* Pure helpers shared by the site and tests/core.test.js. No DOM access here. */
'use strict';
const AtlasCore = {
  // Accent- and case-insensitive form, so "montreal" matches "Montréal".
  fold(text) {
    return String(text ?? '').normalize('NFD').replace(/\p{M}/gu, '').toLowerCase().trim();
  },
  // Every word must appear somewhere, in any order.
  matchesQuery(foldedText, query) {
    return AtlasCore.fold(query).split(/\s+/).every(word => foldedText.includes(word));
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
