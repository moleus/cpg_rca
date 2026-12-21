# Candidate projects for an unseen evaluation

[17 upstream revisions](results/prospective-projects.json) pass an identity check before reading new reports. None has an exact match on project key, repository name or commit ID in the comparison below. No incident or model outcome is implied. These projects remain reserved while candidate rules are tested for transfer.

The [previous screen](atlas/check_pins.pl) covers the original archives, historical project selections including empty projects, 4,846 historical pairs and the [peer data](peer-ledger.md) with 9,066 reports including the 3,356 in the casebook. The [extended check](atlas/prospective_pins.pl) adds the 11 project selections and 81 pairs in intake 17. It rejects duplicates inside the proposal. [Regression tests](atlas/seventeenth_inputs.t) substitute known keys, repositories, branch tips, parents and fixes.

The selection is a convenience sample of Apache projects with possible Java reports. I read repository metadata and pinned the canonical default branch heads. The repository lookup for `apache/portals-jetspeed-2` returned no repository and has no pin. Do not silently substitute another repository for a missing one.

Six projects have a separate identity at the umbrella level in this screen. These are ACE, BigTop, CloudStack, FOP, HTrace and Tuscany. Ten are Commons components and one belongs to Maven. Earlier work used other components of Commons and Maven. Keep those eleven in a separate transfer analysis. Screen any eventual primary population for shared history and repeated incident material, including reports copied between repositories. Report zero eligible cases as such. A project with zero eligible cases cannot supply evidence of improvement.

Before opening incident data, freeze the ranker, eligibility and checksums. Require a complete Java tree for each parent, score all declarations and keep errors in the audit. Before measuring hits seal score vectors, including ties. Keep evaluations on the current ten reports and older cohorts separate from a prospective result.

Reproduce from the atlas directory with the [peer projections](peer-ledger.md#replay-the-audit) under W.

```sh
perl atlas/prospective_pins.pl results/prospective-projects.json "$W/peer-hard-audit.csv" "$W/casebook-peer.txt"
ARCHIVE_INPUTS="$W" prove atlas/seventeenth_inputs.t
```
