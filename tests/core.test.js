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

test('short words match only at the start of a word', () => {
  assert.ok(!core.matchesQuery(core.fold('Battery storage'), 'RAG'));
  assert.ok(core.matchesQuery(core.fold('Search, RAG'), 'rag'));
});

test('other names for a topic find the same companies', () => {
  const text = core.fold('OnDeck VLM Computer vision');
  for (const query of ['VLM', 'vlms', 'vision language model', 'Vision-Language Models', 'machine vision'])
    assert.ok(core.matchesQuery(text, query), query);
  for (const query of ['self-driving', 'driverless cars', 'autonomous vehicles', 'autonomous truck'])
    assert.ok(core.matchesQuery(core.fold('NuPort Autonomous driving Trucks'), query), query);
  assert.ok(core.matchesQuery(core.fold('LocusX Gaming'), 'video games'));
  assert.ok(!core.matchesQuery(core.fold('Computer vision, language AI, foundation models'), 'vision language model'));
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

test('finance filters follow what a company does, not stray words', () => {
  const filters = (category, tags, description) => core.financeFilters({category, tags, description});
  assert.deepEqual(filters('Fintech', ['Tax credits'], 'Prepares research tax credit claims.'), ['Finance']);
  assert.deepEqual(filters('Fintech', ['Mortgages'], 'AI for lenders.'), ['Finance', 'Credit & lending']);
  assert.deepEqual(filters('Cybersecurity', ['Payments', 'Fraud'], 'Blocks payment fraud.'), ['Fraud detection']);
  assert.deepEqual(filters('Robotics', ['Drones'], 'Inspection robots.'), []);
});
