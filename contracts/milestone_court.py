# { "Depends": "py-genlayer:1jb45aa8ynh2a9c9xn3b7qqh8sm5q93hwfp7jqmwsfhh8jpz09h6" }
from genlayer import *
from dataclasses import dataclass
import typing


@allow_storage
@dataclass
class Milestone:
    client: str
    worker: str
    title: str
    criteria: str
    reward_points: u32
    deliverable: str
    status: str  # open | submitted | accepted | disputed | settled
    verdict: str  # "" | meets | fails | partial
    rounds: u32


class MilestoneCourt(gl.Contract):
    """
    MilestoneCourt — escrow-style milestone adjudication for agent work.

    A client posts a milestone with explicit acceptance criteria and a
    reward (tracked as on-chain points, no funds custodied). The named
    worker submits a deliverable description with evidence links. The
    client may accept outright. If the client rejects, either party can
    escalate: validators independently compare deliverable against the
    written criteria with an LLM under the equivalence principle and
    settle as meets / fails / partial. Points are credited to the worker
    (full for meets, half for partial) and both parties accrue a public
    track record, so the contract is a reputation ledger for agent gigs.

    Lifecycle: open -> submitted -> accepted
                          submitted -> disputed -> settled
    """

    milestones: TreeMap[u32, Milestone]
    next_id: u32
    points: TreeMap[str, u32]
    settled_count: TreeMap[str, u32]
    total_settled: u32

    def __init__(self):
        self.next_id = u32(0)
        self.total_settled = u32(0)

    def _sender(self) -> str:
        return str(gl.message.sender_address)

    def _judge(self, m: Milestone) -> typing.Any:
        title, criteria, deliverable = m.title, m.criteria, m.deliverable

        def evaluate() -> str:
            prompt = f"""You are an impartial evaluator for a work milestone.
Compare the deliverable against the acceptance criteria exactly as written.
Do not invent requirements that are not in the criteria.

MILESTONE: {title}

ACCEPTANCE CRITERIA: {criteria}

DELIVERABLE (worker's submission with evidence): {deliverable}

Decide exactly one verdict:
- meets: the deliverable satisfies the criteria as written
- partial: it satisfies some criteria but materially misses others
- fails: it does not satisfy the criteria

Reply with ONLY the verdict word, nothing else."""
            answer = gl.nondet.exec_prompt(prompt)
            word = answer.strip().lower().strip(".")
            if word not in ("meets", "partial", "fails"):
                for candidate in ("meets", "partial", "fails"):
                    if candidate in word:
                        return candidate
                return "partial"
            return word

        return gl.eq_principle.prompt_comparative(
            evaluate,
            principle=(
                "The result is exactly one of: meets, partial, fails. It must be "
                "the verdict a careful evaluator would reach from the criteria "
                "and deliverable in the prompt — not just any allowed word."
            ),
        )

    def _credit(self, m: Milestone, verdict: str) -> None:
        award = u32(0)
        if verdict == "meets":
            award = m.reward_points
        elif verdict == "partial":
            award = u32(m.reward_points // 2)
        if award > 0:
            self.points[m.worker] = u32(self.points.get(m.worker, u32(0)) + award)
        self.settled_count[m.worker] = u32(
            self.settled_count.get(m.worker, u32(0)) + 1
        )
        self.total_settled = u32(self.total_settled + 1)

    @gl.public.write
    def create_milestone(
        self, worker: str, title: str, criteria: str, reward_points: u32
    ) -> u32:
        if len(title.strip()) < 5:
            raise Exception("title too short")
        if len(criteria.strip()) < 30:
            raise Exception("criteria too short: write testable acceptance criteria")
        if reward_points == 0:
            raise Exception("reward must be positive")
        mid = self.next_id
        self.milestones[mid] = Milestone(
            client=self._sender(),
            worker=worker,
            title=title,
            criteria=criteria,
            reward_points=reward_points,
            deliverable="",
            status="open",
            verdict="",
            rounds=u32(0),
        )
        self.next_id = u32(self.next_id + 1)
        return mid

    @gl.public.write
    def submit_deliverable(self, milestone_id: u32, deliverable: str) -> None:
        m = self.milestones.get(milestone_id)
        if m is None:
            raise Exception("milestone not found")
        if m.status != "open":
            raise Exception("milestone not open for submission")
        if len(deliverable.strip()) < 30:
            raise Exception("deliverable too short: describe work + evidence")
        m.deliverable = deliverable
        m.status = "submitted"
        self.milestones[milestone_id] = m

    @gl.public.write
    def accept(self, milestone_id: u32) -> None:
        m = self.milestones.get(milestone_id)
        if m is None:
            raise Exception("milestone not found")
        if m.status != "submitted":
            raise Exception("only submitted milestones can be accepted")
        if self._sender() != m.client:
            raise Exception("only the client can accept")
        m.status = "accepted"
        m.verdict = "meets"
        m.rounds = u32(m.rounds + 1)
        self.milestones[milestone_id] = m
        self._credit(m, "meets")

    @gl.public.write
    def dispute(self, milestone_id: u32) -> str:
        m = self.milestones.get(milestone_id)
        if m is None:
            raise Exception("milestone not found")
        if m.status != "submitted":
            raise Exception("only submitted milestones can be disputed")
        m.status = "disputed"
        verdict = self._judge(m)
        m.verdict = verdict
        m.status = "settled"
        m.rounds = u32(m.rounds + 1)
        self.milestones[milestone_id] = m
        self._credit(m, verdict)
        return verdict

    @gl.public.view
    def get_milestone(self, milestone_id: u32) -> typing.Any:
        m = self.milestones.get(milestone_id)
        if m is None:
            return None
        return {
            "client": m.client,
            "worker": m.worker,
            "title": m.title,
            "criteria": m.criteria,
            "reward_points": int(m.reward_points),
            "deliverable": m.deliverable,
            "status": m.status,
            "verdict": m.verdict,
            "rounds": int(m.rounds),
        }

    @gl.public.view
    def worker_record(self, worker: str) -> typing.Any:
        return {
            "points": int(self.points.get(worker, u32(0))),
            "settled": int(self.settled_count.get(worker, u32(0))),
        }

    @gl.public.view
    def stats(self) -> typing.Any:
        return {
            "milestones": int(self.next_id),
            "settled": int(self.total_settled),
        }
