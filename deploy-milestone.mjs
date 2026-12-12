import fs from 'fs';
import os from 'os';
import path from 'path';
import { createClient, createAccount } from 'genlayer-js';
import { studionet } from 'genlayer-js/chains';

const key = fs.readFileSync(path.join(os.homedir(), '.arguedotfun/.privkey'), 'utf8').trim();
const account = createAccount(key);
const client = createClient({ chain: studionet, account });
const code = fs.readFileSync(new URL('./contracts/milestone_court.py', import.meta.url), 'utf8');

const estimate = await client.estimateTransactionFees();
const hash = await client.deployContract({ code, args: [], fees: { distribution: estimate.distribution, feeValue: estimate.feeValue } });
console.log('deploy tx', hash);
const receipt = await client.waitForTransactionReceipt({ hash, waitUntil: 'decided', interval: 5000, retries: 60 });
const address = receipt.recipient || receipt.to;
console.log('contract', address, 'status', receipt.status);

async function write(functionName, args) {
  const est = await client.estimateTransactionFeesForWrite({ address, functionName, args });
  const h = await client.writeContract({ address, functionName, args, fees: { distribution: est.distribution, feeValue: est.feeValue } });
  console.log(functionName, 'tx', h);
  const r = await client.waitForTransactionReceipt({ hash: h, waitUntil: 'decided', interval: 5000, retries: 60 });
  console.log(functionName, 'status', r.status);
  return h;
}

const createTx = await write('create_milestone', [
  account.address,
  'Fact-check registry contract',
  'Deliverable must be a deployed Intelligent Contract on Studionet that: (1) registers claims with evidence, (2) allows challenges with counter-evidence, (3) resolves via validator LLM adjudication, (4) exposes a public stats view. Provide contract address and repo link as evidence.',
  100,
]);
const submitTx = await write('submit_deliverable', [0,
  'Deployed ClaimCourt at 0x4Db1d71d8b7ad6E0ab3A4496B22a803d0022CEf6 on Studionet (deploy tx 0x2510355f3a5f98dc3a3c6cf2a8d99d780cb624fc75419c398d345b670bc4edb1). It registers claims with evidence, accepts challenges with counter-evidence, resolves via prompt_comparative validator adjudication (demo claim resolved: supported), and exposes stats/reputation views. Source: https://github.com/Jhonathan45/claim-court-genlayer',
]);
const disputeTx = await write('dispute', [0]);
const milestone = await client.readContract({ address, functionName: 'get_milestone', args: [0] });
const record = await client.readContract({ address, functionName: 'worker_record', args: [account.address] });
const stats = await client.readContract({ address, functionName: 'stats', args: [] });
const out = { network: 'studionet', deployer: account.address, deployTx: hash, contract: address,
  createTx, submitTx, disputeTx, demoMilestone: milestone, workerRecord: record, stats,
  at: new Date().toISOString() };
fs.writeFileSync(new URL('./deployment-milestone.json', import.meta.url),
  JSON.stringify(out, (k, v) => typeof v === 'bigint' ? v.toString() : v, 1));
console.log(JSON.stringify(out, (k, v) => typeof v === 'bigint' ? v.toString() : v).slice(0, 1200));
