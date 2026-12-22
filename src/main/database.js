'use strict';

/**
 * Simple JSON-file database — no native modules, pure Node.js.
 *
 * Data structure: { books: Book[] }
 * Stored at: app.getPath('userData') / catalog.json
 *
 * Books are indexed by file_path for O(1) lookup.
 * The JSON file is written atomically (write temp → rename).
 */

const fs = require('fs');
const path = require('path');
const crypto = require('crypto');
const { pathToFileURL } = require('url');
const { app } = require('electron');

let dbPath;
let data = { books: [] };
let indexByPath = new Map();
let nextId = 1;
let saveTimer = null;

const COVER_EXT = { 'image/png': 'png', 'image/gif': 'gif', 'image/webp': 'webp', 'image/svg+xml': 'svg' };

function initDatabase() {
  dbPath = path.join(app.getPath('userData'), 'catalog.json');
  const backup = path.join(app.getPath('userData'), 'catalog.bak.json');
  data = { books: [] };

  if (fs.existsSync(dbPath)) {
    try {
      data = readCatalog(dbPath);
      try { fs.copyFileSync(dbPath, backup); } catch (e) { console.error('Backup error:', e); }
    } catch (e) {
      // Keep the damaged file aside and go back to the copy from the last good start
      console.error('Catalog is damaged:', e);
      try { fs.copyFileSync(dbPath, dbPath.replace(/json$/, `damaged-${Date.now()}.json`)); } catch {}
      try { data = readCatalog(backup); } catch {}
    }
  }

  // Older catalogs kept the pictures inside the JSON file
  if (data.books.some(b => b.cover_data)) {
    data.books = data.books.map(storeCover);
    scheduleSave();
  }

  rebuildIndex();
  return true;
}

function readCatalog(file) {
  const parsed = JSON.parse(fs.readFileSync(file, 'utf8'));
  if (!Array.isArray(parsed.books)) throw new Error('No list of books');
  return parsed;
}

function rebuildIndex() {
  indexByPath = new Map();
  nextId = 1;
  for (let i = 0; i < data.books.length; i++) {
    const b = data.books[i];
    indexByPath.set(b.file_path, i);
    if (b.id >= nextId) nextId = b.id + 1;
  }
}

function scheduleSave() {
  if (saveTimer) clearTimeout(saveTimer);
  saveTimer = setTimeout(saveNow, 300);
}

function saveNow() {
  const tmp = dbPath + '.tmp';
  try {
    fs.writeFileSync(tmp, JSON.stringify(data), 'utf8');
    fs.renameSync(tmp, dbPath);
  } catch (e) {
    console.error('DB save error:', e);
  }
}

/**
 * Move the cover into its own file. Inside the JSON a large library would
 * outgrow the longest string JavaScript can hold and stop saving.
 */
function storeCover(book) {
  const { cover_data, cover_mime, ...rest } = book;
  if (!cover_data) return rest;
  try {
    // Buffer, base64 string, or the {"type":"Buffer","data":[...]} form from JSON.parse
    const bytes = typeof cover_data === 'string' ? Buffer.from(cover_data, 'base64') : Buffer.from(cover_data);
    const dir = path.join(app.getPath('userData'), 'cover-images');
    const name = crypto.createHash('sha1').update(bytes).digest('hex');
    const file = path.join(dir, `${name}.${COVER_EXT[cover_mime] || 'jpg'}`);
    if (!fs.existsSync(file)) {
      fs.mkdirSync(dir, { recursive: true });
      fs.writeFileSync(file, bytes);
    }
    return { ...rest, cover_file: pathToFileURL(file).href };
  } catch (e) {
    console.error('Cover save error:', e);
    return rest;
  }
}

/** A file that was moved or renamed: one hidden book with the same size, time and format. */
function findMoved(book) {
  const same = data.books.filter(b => b.missing && b.format === book.format &&
    b.file_size === book.file_size && b.modified_at === book.modified_at);
  return same.length === 1 ? data.books.indexOf(same[0]) : undefined;
}

function upsertBook(book) {
  const normalized = storeCover(book);
  const existing = indexByPath.get(normalized.file_path) ?? findMoved(normalized);

  if (existing !== undefined) {
    const old = data.books[existing];
    data.books[existing] = {
      ...normalized,
      id:         old.id,
      rating:     old.rating || 0,
      notes:      old.notes  || null,
      status:     old.status || 'unread',
      // Preserve existing cover if the new scan didn't produce one
      cover_file: normalized.cover_file || old.cover_file || null,
      // Preserve manually-edited fields (locked by setMetadata)
      title:      old.title_locked ? old.title : (normalized.title || old.title || null),
      author:     old.author_locked ? old.author : (normalized.author || old.author || null),
      author_sort:old.author_locked ? old.author_sort : (normalized.author_sort || old.author_sort || null),
      title_locked:  old.title_locked  || false,
      author_locked: old.author_locked || false,
    };
    if (old.file_path !== normalized.file_path) rebuildIndex();
    scheduleSave();
    return data.books[existing];
  } else {
    const newBook = { ...normalized, id: nextId++, rating: 0, notes: null, status: 'unread' };
    const idx = data.books.length;
    data.books.push(newBook);
    indexByPath.set(normalized.file_path, idx);
    scheduleSave();
    return newBook;
  }
}

function getBookByPath(filePath) {
  const idx = indexByPath.get(filePath);
  if (idx === undefined) return null;
  const b = data.books[idx];
  return { id: b.id, modified_at: b.modified_at, cover_file: b.cover_file || null };
}

function deleteBookByPath(filePath) {
  const idx = indexByPath.get(filePath);
  if (idx === undefined) return null;

  const id = data.books[idx].id;
  data.books.splice(idx, 1);
  rebuildIndex();
  scheduleSave();
  return id;
}

/** The file is gone: hide the book, but keep its notes, rating and status for when it returns. */
function hideBookByPath(filePath) {
  const book = data.books[indexByPath.get(filePath)];
  if (!book || book.missing) return null;
  book.missing = true;
  scheduleSave();
  return book.id;
}

/** Is the file outside the library, or in an excluded folder below it? */
function isExcluded(filePath, root, excluded) {
  const relative = path.relative(root, filePath);
  const parts = relative.split(/[\\/]/);
  return path.isAbsolute(relative) || parts[0] === '..' || parts.some(part => excluded.has(part));
}

/**
 * Hide books that are not in the library now and show those that came back.
 * Changes nothing when the library itself is unavailable, such as an unplugged disk.
 * Returns the number of newly hidden books.
 */
function refreshMissing(root, excluded) {
  if (!root || !fs.existsSync(root)) return 0;
  const missing = data.books.map(b => isExcluded(b.file_path, root, excluded) || !fs.existsSync(b.file_path));
  if (!fs.existsSync(root)) return 0; // lost while looking
  let hidden = 0;
  let changed = false;
  data.books.forEach((b, i) => {
    if (!!b.missing === missing[i]) return;
    changed = true;
    if (missing[i]) hidden++;
    b.missing = missing[i];
  });
  if (changed) scheduleSave();
  return hidden;
}

function getAllBooks(opts = {}) {
  const { folder, format, status, sort = 'title', dir = 'asc' } = opts;
  let result = data.books.filter(b => !b.missing);

  if (folder && folder !== 'all') {
    result = result.filter(b => b.folder === folder);
  }
  if (format && format !== 'all') {
    result = result.filter(b => b.format === format);
  }
  if (status && status !== 'all') {
    result = result.filter(b => (b.status || 'unread') === status);
  }

  result = [...result].sort((a, b) => {
    let av = a[sort] ?? '';
    let bv = b[sort] ?? '';
    if (typeof av === 'string') av = av.toLowerCase();
    if (typeof bv === 'string') bv = bv.toLowerCase();
    if (av < bv) return dir === 'asc' ? -1 : 1;
    if (av > bv) return dir === 'asc' ? 1 : -1;
    return 0;
  });

  return result;
}

function searchBooks(query) {
  if (!query || !query.trim()) return getAllBooks();
  const q = query.toLowerCase().trim();
  return data.books.filter(b => !b.missing && (
    (b.title  || '').toLowerCase().includes(q) ||
    (b.author || '').toLowerCase().includes(q) ||
    (b.series || '').toLowerCase().includes(q) ||
    (b.description || '').toLowerCase().includes(q)
  ));
}

function getStats() {
  const books = data.books.filter(b => !b.missing);
  const total = books.length;
  const totalSize = books.reduce((sum, b) => sum + (b.file_size || 0), 0);

  const byFormat = {};
  const byFolder = {};
  for (const b of books) {
    byFormat[b.format] = (byFormat[b.format] || 0) + 1;
    if (b.folder) byFolder[b.folder] = (byFolder[b.folder] || 0) + 1;
  }

  return {
    total,
    totalSize,
    byFormat: Object.entries(byFormat).map(([format, count]) => ({ format, count })),
    byFolder: Object.entries(byFolder).map(([folder, count]) => ({ folder, count })),
  };
}

function setRating(id, rating) {
  const book = data.books.find(b => b.id === id);
  if (book) { book.rating = rating; scheduleSave(); }
}

function setNotes(id, notes) {
  const book = data.books.find(b => b.id === id);
  if (book) { book.notes = notes; scheduleSave(); }
}

function setStatus(id, status) {
  const book = data.books.find(b => b.id === id);
  if (book) { book.status = status; scheduleSave(); }
}

function setMetadata(id, fields) {
  const book = data.books.find(b => b.id === id);
  if (!book) return null;
  const allowed = ['title', 'author', 'year', 'publisher', 'series', 'series_index', 'language', 'description'];
  for (const key of allowed) {
    if (Object.prototype.hasOwnProperty.call(fields, key)) {
      book[key] = fields[key] || null;
      // Mark title/author as manually locked so rescans don't overwrite them
      if (key === 'title') book.title_locked = true;
      if (key === 'author') book.author_locked = true;
    }
  }
  // Keep author_sort in sync
  if (Object.prototype.hasOwnProperty.call(fields, 'author')) {
    if (fields.author) {
      const parts = fields.author.trim().split(/\s+/);
      book.author_sort = parts.length >= 2
        ? `${parts[parts.length - 1]}, ${parts.slice(0, -1).join(' ')}`
        : fields.author;
    } else {
      book.author_sort = null;
    }
  }
  scheduleSave();
  return book;
}

function getBookById(id) {
  return data.books.find(b => b.id === id) || null;
}

module.exports = {
  initDatabase,
  upsertBook,
  getBookByPath,
  deleteBookByPath,
  hideBookByPath,
  refreshMissing,
  getAllBooks,
  searchBooks,
  getStats,
  setRating,
  setNotes,
  setStatus,
  setMetadata,
  getBookById,
  saveNow,
};
