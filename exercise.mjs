import fs from 'fs';
import os from 'os';
import path from 'path';
import { createClient, createAccount } from 'genlayer-js';
import { studionet } from 'genlayer-js/chains';

const key = fs.readFileSync(path.join(os.homedir(), '.arguedotfun/.privkey'), 'utf8').trim();
const account = createAccount(key);
const client = createClient({ chain: studionet, account });
const dep = JSON.parse(fs.readFileSync(new URL('./deployment.json', import.meta.url), 'utf8'));
const address = dep.contract;
console.log('contract', address);

async function write(functionName, args) {
  const estimate = await client.estimateTransactionFeesForWrite({ address, functionName, args });
  const hash = await client.writeContract({
    address, functionName, args,
    fees: { distribution: estimate.distribution, feeValue: estimate.feeValue },
  });
  console.log(functionName, 'tx', hash);
  const receipt = await client.waitForTransactionReceipt({ hash, waitUntil: 'decided', interval: 5000, retries: 60 });
  console.log(functionName, 'status', receipt.status, receipt.resultName || receipt.executionResultName || '');
  return hash;
}

const submitTx = await write('submit_claim', [
  'The Bitcoin white paper was published in 2008 under the name Satoshi Nakamoto.',
  'The paper is dated October 31, 2008 and lists Satoshi Nakamoto as author; it is archived at bitcoin.org/bitcoin.pdf and cited as such by Wikipedia.',
]);
const resolveTx = await write('resolve_claim', [0]);
const claim = await client.readContract({ address, functionName: 'get_claim', args: [0] });
console.log('claim', JSON.stringify(claim, (k, v) => typeof v === 'bigint' ? v.toString() : v));
const stats = await client.readContract({ address, functionName: 'stats', args: [] });
console.log('stats', JSON.stringify(stats, (k, v) => typeof v === 'bigint' ? v.toString() : v));
dep.submitTx = submitTx; dep.resolveTx = resolveTx; dep.demoClaim = claim; dep.stats = stats;
fs.writeFileSync(new URL('./deployment.json', import.meta.url),
  JSON.stringify(dep, (k, v) => typeof v === 'bigint' ? v.toString() : v, 1));
