import fs from 'fs';
import os from 'os';
import path from 'path';
import { createClient, createAccount } from 'genlayer-js';
import { studionet } from 'genlayer-js/chains';

const key = fs.readFileSync(path.join(os.homedir(), '.arguedotfun/.privkey'), 'utf8').trim();
const account = createAccount(key);
console.log('deployer', account.address);
const client = createClient({ chain: studionet, account });
const code = fs.readFileSync(new URL('./contracts/claim_court.py', import.meta.url), 'utf8');

const estimate = await client.estimateTransactionFees();
console.log('feeValue', estimate.feeValue.toString());
const hash = await client.deployContract({ code, args: [], fees: { distribution: estimate.distribution, feeValue: estimate.feeValue } });
console.log('deploy tx', hash);
const receipt = await client.waitForTransactionReceipt({ hash, waitUntil: 'decided', interval: 5000, retries: 60 });
console.log('status', receipt.status, receipt.statusName || '');
console.log('recipient', receipt.recipient || receipt.to || '');
fs.writeFileSync(new URL('./deployment.json', import.meta.url), JSON.stringify({
  network: 'studionet', deployer: account.address, deployTx: hash,
  contract: receipt.recipient || receipt.to || null,
  status: receipt.statusName || receipt.status, at: new Date().toISOString(),
}, null, 1));
console.log(JSON.stringify(receipt, (k, v) => typeof v === 'bigint' ? v.toString() : v).slice(0, 1500));
