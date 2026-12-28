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

test('technical terms match as whole phrases', () => {
  const phrases = core.phrases([{keywords: {'Image generation': 'x', 'Fine-tuning': 'x', 'Post-training': 'x', 'CNN': 'x'}}, {}]);
  assert.deepEqual(phrases, ['image generation', 'post training', 'fine tuning']);
  const has = (text, query) => core.matchesQuery(core.fold(text), query, phrases);
  assert.ok(!has('Medical image analysis | Lead generation', 'image generation'));
  assert.ok(has('Ideogram | Toronto | Image generation', 'toronto text-to-image'));
  for (const query of ['fine-tuning', 'fine tuning', 'finetuning', 'LoRA']) assert.ok(has('Cohere | Fine-tuning', query), query);
  assert.ok(has('Cohere | Post-training', 'posttraining'));
  assert.ok(has('Skinopathy | CNN', 'convolutional neural networks'));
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
  assert.deepEqual(filters('Cybersecurity', ['Payments', 'Fraud'], 'Blocks payment fraud.'), ['Finance', 'Fraud detection']);
  assert.deepEqual(filters('Robotics', ['Drones'], 'Inspection robots.'), []);
});

test('crowded pins are spread apart around their spot', () => {
  const same = Array.from({length: 12}, () => ({x: 100, y: 100}));
  const out = core.spreadPoints([{x: 100, y: 100, fixed: true}, ...same], 40);
  assert.deepEqual([out[0].x, out[0].y], [100, 100]);
  for (let i = 0; i < out.length; i++) for (let j = i + 1; j < out.length; j++)
    assert.ok(Math.hypot(out[i].x - out[j].x, out[i].y - out[j].y) > 36);
  for (const p of out) assert.ok(Math.hypot(p.x - 100, p.y - 100) < 130);
  assert.deepEqual(core.spreadPoints([{x: 1, y: 1, fixed: true}], 40), [{x: 1, y: 1, fixed: true}]);
});

test('topics fall back to tags', () => {
  assert.deepEqual(core.topics({tags: ['Robotics'], topics: ['Robotics', 'LiDAR']}), ['Robotics', 'LiDAR']);
  assert.deepEqual(core.topics({tags: ['Robotics']}), ['Robotics']);
});

test('early listings have only a government record', () => {
  const grant = [{type: 'government listing'}];
  assert.equal(core.isEarly({evidence: grant}), true);
  assert.equal(core.isEarly({evidence: grant, website: 'https://a.test'}), false);
  assert.equal(core.isEarly({evidence: [...grant, {type: 'news report'}]}), false);
});

test('map labels never overlap markers or each other', () => {
  const label = (name, x, y) => ({name, x, y, w: 40, h: 14, gap: 6});
  const out = core.placeLabels([label('A', 100, 100), label('B', 104, 100), {...label('C', 50, 50), centred: true}], [[30, 40, 70, 60]]);
  assert.deepEqual(out.map(l => l.name), ['A', 'B']);
  const [a, b] = out;
  assert.ok(b.left + 40 <= a.left || b.left >= a.left + 40 || b.top + 14 <= a.top || b.top >= a.top + 14);
});
