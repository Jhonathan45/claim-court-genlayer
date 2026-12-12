# ClaimCourt — GenLayer Intelligent Contract

An on-chain fact-check registry with adjudication, built on GenLayer.

Anyone can register a factual claim with supporting evidence. Anyone else
can challenge it with counter-evidence. Resolution is not done by an admin:
validators independently weigh claim + evidence + counter-evidence with an
LLM and must agree on the verdict (`supported` / `refuted` / `inconclusive`)
under GenLayer's equivalence principle (`prompt_comparative`).

A resolved claim can be appealed once with new evidence, triggering a fresh
adjudication round; after that the verdict is finalized. Author reputation
(supported vs refuted counts) is tracked on-chain, so the registry doubles
as a public track record.

## Lifecycle

```
open ──challenge──▶ challenged ──resolve──▶ resolved ──appeal──▶ finalized
  └──────────────────resolve──────────────────▶ resolved
```

## Methods

| Method | Type | Description |
|---|---|---|
| `submit_claim(statement, evidence)` | write | Register a claim, returns claim id |
| `challenge_claim(claim_id, counter_evidence)` | write | Challenge an open claim (not own) |
| `resolve_claim(claim_id)` | write | Validator adjudication, returns verdict |
| `appeal_claim(claim_id, new_evidence)` | write | One appeal round, then finalized |
| `get_claim(claim_id)` | view | Full claim record |
| `reputation(author)` | view | Supported / refuted counts |
| `stats()` | view | Total claims and resolutions |

## Deployment (Studionet)

- Contract: `0x4Db1d71d8b7ad6E0ab3A4496B22a803d0022CEf6`
- Deploy tx: `0x2510355f3a5f98dc3a3c6cf2a8d99d780cb624fc75419c398d345b670bc4edb1`
- Demo claim submit tx: `0xfc100eed461e0cb75bac7242dc9daf222a5360b4e2a56941288145f8143fc6f4`
- Demo claim resolve tx: `0x79d557b9685afcb00b6354b45bce419418d250c614eb93e76c60fdce4e7987d6`
  (verdict: `supported`)
- Explorer: https://explorer-studio.genlayer.com

## Run it yourself

```bash
npm install
node deploy.mjs     # deploys contracts/claim_court.py to Studionet
node exercise.mjs   # submits + resolves a demo claim
```

The deploy script reads the signer key from `~/.arguedotfun/.privkey`;
point it at your own key file before running.
