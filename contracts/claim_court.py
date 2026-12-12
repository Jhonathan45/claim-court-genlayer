# { "Depends": "py-genlayer:1jb45aa8ynh2a9c9xn3b7qqh8sm5q93hwfp7jqmwsfhh8jpz09h6" }
from genlayer import *
from dataclasses import dataclass
import typing


@allow_storage
@dataclass
class Claim:
    author: str
    statement: str
    evidence: str
    status: str  # open | challenged | resolved | appealed | finalized
    verdict: str  # "" | supported | refuted | inconclusive
    rationale: str
    challenger: str
    counter_evidence: str
    rounds: u32


class ClaimCourt(gl.Contract):
    """
    ClaimCourt — an on-chain fact-check registry with adjudication.

    Anyone can register a factual claim together with supporting evidence.
    Anyone else can challenge it with counter-evidence. Resolution is not
    done by an admin: validators independently weigh claim + evidence +
    counter-evidence with an LLM and must agree on the verdict under the
    equivalence principle. A resolved claim can be appealed once with new
    evidence, which triggers a fresh adjudication round; after that the
    verdict is finalized. Author reputation tracks supported vs refuted
    claims, so the registry doubles as a public track record.

    Lifecycle: open -> challenged -> resolved -> appealed -> finalized
               open -> resolved (unchallenged claims can also be judged)
    """

    claims: TreeMap[u32, Claim]
    next_id: u32
    supported_count: TreeMap[str, u32]
    refuted_count: TreeMap[str, u32]
    total_resolved: u32

    def __init__(self):
        self.next_id = u32(0)
        self.total_resolved = u32(0)

    # ---------- helpers ----------
    def _sender(self) -> str:
        return str(gl.message.sender_address)

    def _adjudicate(self, claim: Claim) -> typing.Any:
        statement = claim.statement
        evidence = claim.evidence
        counter = claim.counter_evidence

        def judge() -> str:
            prompt = f"""You are an impartial fact-checking judge. Weigh the claim
against the evidence provided. Do not use outside knowledge beyond basic
reasoning about whether the evidence actually supports the claim.

CLAIM: {statement}

SUPPORTING EVIDENCE: {evidence}

COUNTER-EVIDENCE (may be empty): {counter}

Decide exactly one verdict:
- supported: the evidence substantiates the claim and counter-evidence does not defeat it
- refuted: the evidence fails to substantiate the claim, or counter-evidence defeats it
- inconclusive: the evidence is genuinely insufficient or evenly balanced

Reply with ONLY the verdict word, nothing else."""
            answer = gl.nondet.exec_prompt(prompt)
            word = answer.strip().lower().strip(".")
            if word not in ("supported", "refuted", "inconclusive"):
                # Normalize verbose answers defensively.
                for candidate in ("supported", "refuted", "inconclusive"):
                    if candidate in word:
                        return candidate
                return "inconclusive"
            return word

        return gl.eq_principle.prompt_comparative(
            judge,
            principle=(
                "The result is exactly one of: supported, refuted, inconclusive. "
                "It must be the verdict that a careful impartial judge would reach "
                "from the claim and evidence in the prompt — not just any allowed word."
            ),
        )

    def _apply_verdict(self, claim_id: u32, claim: Claim, verdict: str) -> None:
        claim.verdict = verdict
        claim.rounds = u32(claim.rounds + 1)
        self.claims[claim_id] = claim
        self.total_resolved = u32(self.total_resolved + 1)
        if verdict == "supported":
            self.supported_count[claim.author] = u32(
                self.supported_count.get(claim.author, u32(0)) + 1
            )
        elif verdict == "refuted":
            self.refuted_count[claim.author] = u32(
                self.refuted_count.get(claim.author, u32(0)) + 1
            )

    # ---------- writes ----------
    @gl.public.write
    def submit_claim(self, statement: str, evidence: str) -> u32:
        if len(statement.strip()) < 10:
            raise Exception("statement too short")
        if len(evidence.strip()) < 20:
            raise Exception("evidence too short: cite sources or reasoning")
        claim_id = self.next_id
        self.claims[claim_id] = Claim(
            author=self._sender(),
            statement=statement,
            evidence=evidence,
            status="open",
            verdict="",
            rationale="",
            challenger="",
            counter_evidence="",
            rounds=u32(0),
        )
        self.next_id = u32(self.next_id + 1)
        return claim_id

    @gl.public.write
    def challenge_claim(self, claim_id: u32, counter_evidence: str) -> None:
        claim = self.claims.get(claim_id)
        if claim is None:
            raise Exception("claim not found")
        if claim.status != "open":
            raise Exception("only open claims can be challenged")
        if claim.author == self._sender():
            raise Exception("author cannot challenge own claim")
        if len(counter_evidence.strip()) < 20:
            raise Exception("counter-evidence too short")
        claim.challenger = self._sender()
        claim.counter_evidence = counter_evidence
        claim.status = "challenged"
        self.claims[claim_id] = claim

    @gl.public.write
    def resolve_claim(self, claim_id: u32) -> str:
        claim = self.claims.get(claim_id)
        if claim is None:
            raise Exception("claim not found")
        if claim.status not in ("open", "challenged"):
            raise Exception("claim is not awaiting resolution")
        verdict = self._adjudicate(claim)
        claim.status = "resolved"
        self._apply_verdict(claim_id, claim, verdict)
        return verdict

    @gl.public.write
    def appeal_claim(self, claim_id: u32, new_evidence: str) -> str:
        claim = self.claims.get(claim_id)
        if claim is None:
            raise Exception("claim not found")
        if claim.status != "resolved":
            raise Exception("only resolved claims can be appealed, once")
        if len(new_evidence.strip()) < 20:
            raise Exception("new evidence too short")
        # New evidence joins the side of whoever appeals.
        if self._sender() == claim.author:
            claim.evidence = claim.evidence + "\n[appeal] " + new_evidence
        else:
            claim.counter_evidence = (
                claim.counter_evidence + "\n[appeal] " + new_evidence
            )
        claim.status = "appealed"
        verdict = self._adjudicate(claim)
        claim.status = "finalized"
        self._apply_verdict(claim_id, claim, verdict)
        return verdict

    # ---------- views ----------
    @gl.public.view
    def get_claim(self, claim_id: u32) -> typing.Any:
        claim = self.claims.get(claim_id)
        if claim is None:
            return None
        return {
            "author": claim.author,
            "statement": claim.statement,
            "evidence": claim.evidence,
            "status": claim.status,
            "verdict": claim.verdict,
            "challenger": claim.challenger,
            "counter_evidence": claim.counter_evidence,
            "rounds": int(claim.rounds),
        }

    @gl.public.view
    def reputation(self, author: str) -> typing.Any:
        return {
            "supported": int(self.supported_count.get(author, u32(0))),
            "refuted": int(self.refuted_count.get(author, u32(0))),
        }

    @gl.public.view
    def stats(self) -> typing.Any:
        return {
            "claims": int(self.next_id),
            "resolutions": int(self.total_resolved),
        }
