#!/usr/bin/env node
// Sign or verify the screen (app/index.html) for self-update.
//
// The screen only installs an update whose signature checks out against the
// public key built into the copy that is already running. The private key
// never goes in the repository: it lives on the release machine only.
//
//   node tools/sign-update.mjs keygen [keyfile]        make a new key pair (refuses to overwrite)
//   node tools/sign-update.mjs pubkey [keyfile]        print the public key to paste into app/index.html
//   node tools/sign-update.mjs sign [keyfile]          write app/index.html.sig
//   node tools/sign-update.mjs verify [pubkey-base64]  check app/index.html.sig (default: the key inside app/index.html)
//
// Key: ECDSA P-256. Signature: SHA-256, raw r||s (what browsers' WebCrypto takes), base64.
import crypto from 'node:crypto';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const PAGE = path.join(ROOT, 'app', 'index.html');
const SIG = PAGE + '.sig';
const DEFAULT_KEY = path.join(os.homedir(), '.autooptics', 'update-signing-key.pem');

const [cmd, arg] = process.argv.slice(2);
const keyFile = arg || process.env.AUTOOPTICS_SIGNING_KEY || DEFAULT_KEY;

function publicKeyBase64(privatePem) {
  return crypto.createPublicKey(privatePem).export({ type: 'spki', format: 'der' }).toString('base64');
}
function embeddedPublicKey() {
  const m = fs.readFileSync(PAGE, 'utf8').match(/UPDATE_PUBLIC_KEY = '([A-Za-z0-9+/=]+)'/);
  if (!m) throw new Error('no UPDATE_PUBLIC_KEY found in app/index.html');
  return m[1];
}

if (cmd === 'keygen') {
  if (fs.existsSync(keyFile)) { console.error(`${keyFile} already exists; not overwriting`); process.exit(1); }
  fs.mkdirSync(path.dirname(keyFile), { recursive: true, mode: 0o700 });
  const { privateKey } = crypto.generateKeyPairSync('ec', { namedCurve: 'P-256' });
  fs.writeFileSync(keyFile, privateKey.export({ type: 'pkcs8', format: 'pem' }), { mode: 0o600 });
  console.log(`wrote ${keyFile}`);
  console.log(publicKeyBase64(fs.readFileSync(keyFile)));
} else if (cmd === 'pubkey') {
  console.log(publicKeyBase64(fs.readFileSync(keyFile)));
} else if (cmd === 'sign') {
  const key = fs.readFileSync(keyFile);
  if (publicKeyBase64(key) !== embeddedPublicKey()) {
    console.error('the signing key does not match UPDATE_PUBLIC_KEY in app/index.html');
    process.exit(1);
  }
  const sig = crypto.sign('sha256', fs.readFileSync(PAGE), { key, dsaEncoding: 'ieee-p1363' });
  fs.writeFileSync(SIG, sig.toString('base64') + '\n');
  console.log(`wrote ${path.relative(ROOT, SIG)}`);
} else if (cmd === 'verify') {
  const pub = crypto.createPublicKey({ key: Buffer.from(arg || embeddedPublicKey(), 'base64'), type: 'spki', format: 'der' });
  const sig = Buffer.from(fs.readFileSync(SIG, 'utf8').trim(), 'base64');
  const ok = crypto.verify('sha256', fs.readFileSync(PAGE), { key: pub, dsaEncoding: 'ieee-p1363' }, sig);
  console.log(ok ? 'signature OK' : 'SIGNATURE DOES NOT MATCH');
  process.exit(ok ? 0 : 1);
} else {
  console.error('usage: sign-update.mjs keygen|pubkey|sign|verify [keyfile|pubkey]');
  process.exit(2);
}
