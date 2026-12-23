import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const at = path => readFileSync(new URL(`../public/${path}`, import.meta.url), 'utf8');
const html = at('index.html'), dialog = html.match(/<dialog id="credits"[\s\S]*<\/dialog>/)?.[0] ?? '', licences = at('licences.txt');
const BODYPARTS = 'BodyParts3D, © The Database Center for Life Science licensed under CC Attribution 4.0 International'; // the wording its owner asks for

test('each work of others is named with its source and its licence', () => {
  assert.ok(html.includes(BODYPARTS) && dialog.includes(BODYPARTS) && licences.includes(BODYPARTS));
  for (const link of ['https://creativecommons.org/licenses/by/4.0/', 'https://creativecommons.org/licenses/by/3.0/', 'https://doi.org/10.5281/zenodo.10069289', 'https://doi.org/10.7937/K9/TCIA.2015.LO9QL9SX',
    'https://doi.org/10.1183/23120541.00377-2025', 'https://github.com/miscelllaneous/MucusPlugDetector', 'https://github.com/wasserth/TotalSegmentator', 'https://github.com/JoHof/lungmask', 'https://threejs.org/']) {
    assert.ok(dialog.includes(`href="${link}"`), `page: ${link}`);
    assert.ok(licences.includes(link), `file: ${link}`);
  }
});

test('changes and the thanks that LIDC-IDRI asks for are on the page', () => {
  assert.ok(dialog.match(/Changed:/g).length >= 4);
  for (const text of [dialog, licences]) assert.match(text, /acknowledge the National Cancer Institute and the Foundation for the National Institutes of Health, and their critical role in the creation of the free publicly available LIDC\/IDRI Database/);
});

test('the MIT licences are there in full', () => {
  const flat = s => s.replace(/\s+/g, ' ').trim(), all = flat(licences);
  assert.ok(all.includes(flat(at('vendor/three/LICENSE'))));
  assert.ok(all.includes('Copyright (c) 2026 Yuki Sonoda'));
  assert.equal(all.match(/Permission is hereby granted, free of charge/g).length, 2);
  assert.equal(all.match(/THE SOFTWARE IS PROVIDED "AS IS"/g).length, 2);
});
