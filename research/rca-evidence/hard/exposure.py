"""Diagnostic strata are constructed only after inputs are fixed. No scoring uses these labels."""

from common_h import TEMP, table, indexed, jsondata, write
import json, hashlib


def run():
    data = json.loads((TEMP / "input.json").read_bytes())
    answers = indexed(jsondata("answers"))
    expected = indexed(table("exact_methods.csv"))
    rows = []
    for d in jsondata("features"):
        key = d["issue"]
        obs = data[key]
        a = answers[key]
        files = {i: s.split("/")[-1] for i, s in a["files"]}
        goals = {(f, b) for f, b, lo, hi, name, flag in a["methods"] if flag}
        named = {(f, b): name for f, b, lo, hi, name, flag in a["methods"] if flag}
        base = {(files[f], name) for (f, b), name in named.items()}
        sites = {tuple(x["anchor"]) for x in d["sites"]}
        frames = {("".join(f.split()), m) for f, m, line in obs["frames"]}
        direct = bool(goals & sites)
        visible = bool(base & frames)
        site_file = bool({i for i, b in goals} & {i for i, b in sites})
        frame_file = bool({f for f, m in base} & {f for f, m in frames})
        # Conservative retrospective flag for a method token in any diagnostic line, ignoring short names.
        mentions = bool(
            {n for n in named.values() if len(n) >= 5} & set(obs["terms"][1].split())
        )
        symptom = hashlib.sha256(obs["terms"][0].lower().encode()).hexdigest()[:20]
        signatures = sorted({x["sig"] for x in d["sites"]})
        template = (
            hashlib.sha256("|".join(signatures).encode()).hexdigest()[:20]
            if signatures
            else symptom
        )
        assert int(expected[key]["code_targets"]) == len(goals)
        rows.append(
            dict(
                issue=key,
                code_logger=int(direct),
                code_stack=int(visible),
                log_file=int(site_file),
                frame_file=int(frame_file),
                mentioned=int(mentions),
                wrapped_frames=sum(len(f.split()) > 1 for f, m, line in obs["frames"]),
                log_group=symptom,
                template_group=template,
            )
        )
    write("exposure.csv", rows)


if __name__ == "__main__":
    run()
