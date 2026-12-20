#!/usr/bin/env node
// Runs every screen test and prints one line per check.
//   node tests/screen/run.mjs            everything
//   node tests/screen/run.mjs update     only tests whose name contains "update"
// Needs Node 20 or newer and Google Chrome or Chromium; nothing to install.
import './tests-stage.mjs';
import './tests-update.mjs';
import './tests-real.mjs';
import './tests-protocol.mjs';
import { runAll } from './harness.mjs';

const failed = await runAll();
process.exit(failed ? 1 : 0);
