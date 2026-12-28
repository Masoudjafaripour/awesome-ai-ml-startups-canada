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
    [/(?<!\b(graph|convolutional) )\bneural networks?\b/g, 'deep learning'],
    [/\bxai\b/g, 'explainable ai'],
    [/\buavs?\b|\bdrones\b/g, 'drone'],
    [/\bagentic\b/g, 'agent'],
    [/\bself[- ]driving( cars?| vehicles?)?\b|\bdriverless( cars?| vehicles?)?\b|\bautonomous (cars?|vehicles?)\b/g, 'autonomous driving'],
    [/\b(video ?)?games?\b/g, 'gaming'],
    [/\btext[- ]to[- ]image\b|\bimage (generators?|synthesis)\b/g, 'image generation'],
    [/\b(text|image)[- ]to[- ]video\b|\bvideo (generators?|synthesis)\b/g, 'video generation'],
    [/\btext[- ]to[- ]3d\b/g, '3d generation'],
    [/\b(music|sound) generat(ion|ors?)\b|\btext[- ]to[- ]music\b/g, 'audio generation'],
    [/\b(ai coding|coding (agent|assistant)s?|vibe coding)\b/g, 'code generation'],
    [/\bfine[- ]?tun(e|ed|ing)\b|\bq?lora\b/g, 'fine tuning'],
    [/\bpost[- ]?train(ed|ing)\b/g, 'post training'],
    [/\bpre[- ]?train(ed|ing)\b/g, 'pre training'],
    [/\b(knowledge |model )?distill(ation|ed|ing)\b/g, 'distillation'],
    [/\b(model )?quanti[sz](ation|ed|ing)\b/g, 'quantization'],
    [/\b(model )?pruning\b/g, 'model compression'],
    [/\b(dpo|grpo)\b/g, 'preference optimization'],
    [/\bzero[- ]shot( learning)?\b/g, 'few shot learning'],
    [/\bcontrastive learning\b/g, 'self supervised learning'],
    [/\bmoe\b/g, 'mixture of experts'],
    [/\bgnns?\b|\bgraph neural (nets?|networks?)\b/g, 'graph neural networks'],
    [/\bgans\b|\bgenerative adversarial( networks?)?\b/g, 'gan'],
    [/\bcnns\b|\bconvolutional( neural)?( networks?)?\b/g, 'cnn'],
    [/\bfunction calling\b|\btool use\b/g, 'tool calling'],
    [/\bmulti[- ]?agents?( systems?)?\b/g, 'multi agent systems'],
    [/\bchain[- ]of[- ]thought\b/g, 'reasoning models'],
    [/\bprompt injections?\b|\bred[- ]teaming\b/g, 'llm security'],
    [/\bllm evals?\b/g, 'llm evaluation'],
    [/\bvector (db|search|store)s?\b/g, 'vector database'],
    [/\bembodied ai\b/g, 'physical ai'],
    [/\bnpus?\b|\bai accelerators?\b/g, 'ai chips'],
    [/\bremote sensing\b|\bearth observation\b/g, 'satellite imagery'],
    [/\bdeep ?fakes?\b/g, 'synthetic media'],
    [/\bcobots?\b/g, 'collaborative robots'],
    [/\bbci\b/g, 'brain computer interface'],
    [/\bner\b|\bnamed entity recognition\b/g, 'entity extraction'],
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
    const names = Object.entries(AtlasCore.FINANCE_FILTERS)
      .filter(([name, pattern]) => name !== 'Finance' && pattern.test(text)).map(([name]) => name);
    // "Finance" is the broad label: any specific finance term, or a fintech company.
    if (names.length || company.category === 'Fintech' || AtlasCore.FINANCE_FILTERS.Finance.test(text)) names.unshift('Finance');
    return names;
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
  // Known technical terms (`phrases`, plain form) must appear whole, so "image
  // generation" does not match "medical imaging" plus "lead generation".
  matchesQuery(foldedText, query, phrases = []) {
    const plain = ` ${AtlasCore.plain(foldedText)} `;
    let q = ` ${AtlasCore.plain(AtlasCore.canonical(AtlasCore.fold(query)))} `;
    for (const phrase of phrases) {
      if (!q.includes(` ${phrase} `)) continue;
      if (!plain.includes(` ${phrase}`)) return false;
      q = q.replace(` ${phrase} `, ' ');
    }
    return q.trim().split(' ').every(word => word.length > 3 ? plain.includes(word) : plain.includes(` ${word}`));
  },
  // Letters and digits only, so "fine-tuning" and "fine tuning" are the same.
  plain(foldedText) {
    return foldedText.replace(/[^\p{L}\p{N}]+/gu, ' ').trim();
  },
  // Every multi-word keyword in the data, longest first.
  phrases(companies) {
    const all = companies.flatMap(c => Object.keys(c.keywords || {})).map(k => AtlasCore.plain(AtlasCore.fold(k)));
    return [...new Set(all)].filter(k => k.includes(' ')).sort((a, b) => b.length - a.length);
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
  // Choose a free spot for each label, most important first; drop those with none.
  // Boxes are [left, top, right, bottom]: stay clear of `taken` and inside `view`.
  // A label may carry a `short` version to try when the full one does not fit.
  placeLabels(labels, taken, view) {
    const used = [...taken], placed = [];
    const free = (a, b, w, h) => (!view || (a >= view[0] && b >= view[1] && a + w <= view[2] && b + h <= view[3]))
      && used.every(u => a >= u[2] || a + w <= u[0] || b >= u[3] || b + h <= u[1]);
    for (const label of labels) for (const l of label.short ? [label, {...label, ...label.short}] : [label]) {
      const {x, y, w, h, gap = 0} = l, d = gap * .75;
      const spots = l.centred ? [[x - w / 2, y - h / 2]] : [[x + gap, y - h / 2], [x - gap - w, y - h / 2], [x - w / 2, y - gap - h], [x - w / 2, y + gap],
        [x + d, y - d - h], [x + d, y + d], [x - d - w, y - d - h], [x - d - w, y + d],
        [x - 8, y + gap], [x + 8 - w, y + gap], [x - 8, y - gap - h], [x + 8 - w, y - gap - h]];
      const spot = spots.find(([a, b]) => free(a, b, w, h));
      if (!spot) continue;
      used.push([spot[0], spot[1], spot[0] + w, spot[1] + h]);
      placed.push({...l, left: spot[0], top: spot[1]});
      break;
    }
    return placed;
  },
  // The few topics that describe a company's main work. Its other keywords stay searchable.
  topics(c) { return c.topics || c.tags || []; },
  // Known only from a government record, with no website or news coverage found.
  isEarly(c) { return !c.website && (c.evidence || []).every(e => e.type === 'government listing'); },
  // Push points apart until each pair is `gap` pixels away. Fixed points stay put.
  spreadPoints(points, gap) {
    const out = points.map((p, i) => p.fixed ? {...p} : {...p, x: p.x + Math.cos(i * 2.4) * .5, y: p.y + Math.sin(i * 2.4) * .5});
    for (let round = 0, moved = true; moved && round < 300; round++) {
      moved = false;
      for (let i = 0; i < out.length; i++) for (let j = i + 1; j < out.length; j++) {
        const a = out[i], b = out[j], dx = b.x - a.x, dy = b.y - a.y, d = Math.hypot(dx, dy) || .01;
        if (d >= gap - .5 || (a.fixed && b.fixed)) continue;
        moved = true;
        const push = (gap - d) / d / (a.fixed || b.fixed ? 1 : 2);
        if (!a.fixed) { a.x -= dx * push; a.y -= dy * push; }
        if (!b.fixed) { b.x += dx * push; b.y += dy * push; }
      }
    }
    return out;
  },
};
if (typeof module !== 'undefined') module.exports = AtlasCore;
