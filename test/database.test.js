'use strict';

const test = require('node:test');
const assert = require('node:assert');
const fs = require('fs');
const os = require('os');
const path = require('path');

const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'catalog-'));
const lib = path.join(dir, 'BookCatalog', 'lib'); // the folder above has an excluded name on purpose
const catalog = path.join(dir, 'catalog.json');
const electron = require.resolve('electron');
require.cache[electron] = { id: electron, filename: electron, loaded: true, exports: { app: { getPath: () => dir } } };
const db = require('../src/main/database');
const { toCSV } = require('../src/main/exporter');

const none = new Set(['BookCatalog']);
const add = (name, extra) => {
  const file = path.join(lib, name).replace(/\\/g, '/');
  fs.mkdirSync(path.dirname(file), { recursive: true });
  fs.writeFileSync(file, 'x');
  return db.upsertBook({ file_path: file, format: 'epub', title: name, file_size: 1, modified_at: 5, ...extra });
};
const names = () => db.getAllBooks().map(b => b.title);

test.beforeEach(() => {
  fs.rmSync(lib, { recursive: true, force: true });
  fs.rmSync(catalog, { force: true });
  db.initDatabase();
});
test.after(() => { db.saveNow(); setTimeout(() => fs.rmSync(dir, { recursive: true, force: true }), 400); });

test('an unavailable library changes nothing', () => {
  add('a');
  fs.renameSync(lib, lib + '-off');
  assert.strictEqual(db.refreshMissing(lib, none), 0);
  assert.deepStrictEqual(names(), ['a']);
  fs.renameSync(lib + '-off', lib);
});

test('a missing book comes back with its notes', () => {
  const book = add('a');
  db.setNotes(book.id, 'note');
  fs.renameSync(book.file_path, book.file_path + '.off');
  assert.strictEqual(db.refreshMissing(lib, none), 1);
  assert.deepStrictEqual([names(), db.getStats().total, db.searchBooks('a')], [[], 0, []]);
  fs.renameSync(book.file_path + '.off', book.file_path);
  db.refreshMissing(lib, none);
  assert.strictEqual(db.getAllBooks()[0].notes, 'note');
});

test('a renamed file keeps its notes, an ambiguous one is not guessed', () => {
  const book = add('a', { modified_at: 7 });
  db.setNotes(book.id, 'note');
  fs.unlinkSync(book.file_path);
  db.refreshMissing(lib, none);
  assert.strictEqual(add('b', { modified_at: 7 }).notes, 'note');
  assert.strictEqual(db.getAllBooks().length, 1);
  for (const name of ['c', 'd']) fs.unlinkSync(add(name).file_path);
  db.refreshMissing(lib, none);
  assert.strictEqual(add('e').notes, null);
});

test('excluded folders count only below the library', () => {
  add('a');
  add('skip/b');
  db.refreshMissing(lib, new Set(['BookCatalog', 'skip']));
  assert.deepStrictEqual(names(), ['a']);
});

test('a damaged catalog is kept aside and restored from the backup', () => {
  db.setNotes(add('a').id, 'note');
  db.saveNow();
  db.initDatabase(); // a good start makes the backup
  fs.writeFileSync(catalog, '{"books":[{trunc');
  db.initDatabase();
  assert.strictEqual(db.getAllBooks()[0].notes, 'note');
  assert.ok(fs.readdirSync(dir).some(name => name.startsWith('catalog.damaged-')));
});

test('covers from older catalogs move to their own files', () => {
  const old = { id: 1, file_path: 'x', cover_mime: 'image/png', cover_data: Buffer.from('picture').toString('base64') };
  fs.writeFileSync(catalog, JSON.stringify({ books: [old] }));
  db.initDatabase();
  const [book] = db.getAllBooks();
  assert.strictEqual(fs.readFileSync(new URL(book.cover_file), 'utf8'), 'picture');
  assert.ok(!('cover_data' in book));
});

test('CSV does not run formulas', () => {
  add('a', { title: '=1+1' });
  toCSV(path.join(dir, 'x.csv'));
  assert.match(fs.readFileSync(path.join(dir, 'x.csv'), 'utf8'), /\n'=1\+1,/);
});
