'use strict';

const fs = require('fs');
const path = require('path');
const { getScanRoot, SUPPORTED_EXT, getEffectiveExclusions } = require('./scanner');
const { hideBookByPath } = require('./database');

let activeWatcher = null;

function startWatcher(db, win) {
  const scanRoot = getScanRoot();
  if (!scanRoot) return { close: () => {} };

  let chokidar;
  try {
    chokidar = require('chokidar');
  } catch (e) {
    console.warn('chokidar not available, file watching disabled');
    return { close: () => {} };
  }

  const allExcluded = getEffectiveExclusions();

  const watcher = chokidar.watch(scanRoot, {
    ignored: [
      (filePath) => {
        // Only below the library: the folders above it may have any name
        const parts = path.relative(scanRoot, filePath).split(/[\\/]/);
        for (const part of parts) {
          if (allExcluded.has(part)) return true;
          if (part.startsWith('.') && part.length > 1) return true;
        }
        return false;
      }
    ],
    persistent: true,
    ignoreInitial: true,
    awaitWriteFinish: {
      stabilityThreshold: 2000,
      pollInterval: 500,
    },
    depth: 10,
  });

  watcher.on('add', async (filePath) => {
    const normalized = filePath.replace(/\\/g, '/');
    const ext = path.extname(normalized).toLowerCase();
    if (!SUPPORTED_EXT.has(ext)) return;
    try {
      const { scanSingleFile } = require('./scanner');
      const book = await scanSingleFile(normalized);
      if (book && win && !win.isDestroyed()) {
        win.webContents.send('watch:added', book);
      }
    } catch (e) {}
  });

  watcher.on('change', async (filePath) => {
    const normalized = filePath.replace(/\\/g, '/');
    const ext = path.extname(normalized).toLowerCase();
    if (!SUPPORTED_EXT.has(ext)) return;
    try {
      const { scanSingleFile } = require('./scanner');
      const book = await scanSingleFile(normalized);
      if (book && win && !win.isDestroyed()) {
        win.webContents.send('watch:added', book);
      }
    } catch (e) {}
  });

  watcher.on('unlink', (filePath) => {
    const normalized = filePath.replace(/\\/g, '/');
    if (!fs.existsSync(scanRoot)) return; // the disk is gone, not the book
    try {
      const id = hideBookByPath(normalized);
      if (id && win && !win.isDestroyed()) {
        win.webContents.send('watch:removed', id);
      }
    } catch (e) {}
  });

  watcher.on('error', (err) => {
    console.error('Watcher error:', err);
  });

  activeWatcher = watcher;
  return watcher;
}

function restartWatcher(db, win) {
  if (activeWatcher) {
    activeWatcher.close();
    activeWatcher = null;
  }
  return startWatcher(db, win);
}

module.exports = { startWatcher, restartWatcher };
