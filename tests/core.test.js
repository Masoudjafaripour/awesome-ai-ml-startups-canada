'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const core = require('../docs/core.js');

test('search ignores accents, case and word order', () => {
  const text = core.fold('Flare Montréal QC Cybersecurity');
  assert.ok(core.matchesQuery(text, 'montreal'));
  assert.ok(core.matchesQuery(text, ' cyber FLARE '));
  assert.ok(core.matchesQuery(text, ''));
  assert.ok(!core.matchesQuery(text, 'flare toronto'));
});

test('CSV cells are quoted and cannot run as formulas', () => {
  assert.equal(core.csvCell('a "b"'), '"a ""b"""');
  assert.equal(core.csvCell('=1+1'), '"\'=1+1"');
  assert.equal(core.csvCell(null), '""');
});

test('nearby points merge without losing any organizations', () => {
  const groups = core.clusterPoints([{x: 0, y: 0, count: 2}, {x: 5, y: 0, count: 9}, {x: 90, y: 0, count: 1}], 30);
  assert.deepEqual(groups.map(g => g.count), [11, 1]);
});
