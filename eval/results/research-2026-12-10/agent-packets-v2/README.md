# Selection v2: targeted input regression

This is a post-hoc correction to packet selection. It is not a new estimate of
agent accuracy. The frozen v1 packets and responses remain unchanged.

The v1 union missed an existing error when routine messages were more frequent.
In `case_0045`, the frontend service had 1 error row before the boundary and 485
after it. V1 exposed those totals but omitted the text `request error`.

V2 adds top two error messages after the boundary, whether new or old, and top
two messages with positive count growth. The packet records each ordered list,
its scores, its filters, and its limit. The prompt and static matching rules stay
the same. Use the explicit `--selection-policy v2` flag. The default is still v1.

## Checks

| Check | Result |
|---|---:|
| V1 packet files regenerated with identical bytes | 120 / 120 |
| V2 packet files generated | 120 |
| V2 pairs with identical base evidence | 60 / 60 |
| Selected messages, v1 | 1,534 |
| Selected messages, v2 | 1,842 |
| Total packet bytes, v1 | 3,429,437 |
| Total packet bytes, v2 | 5,269,154 |
| Packet unit tests passed | 7 |

The regression test covers an existing error that grows from 1 to 485 while
request start and complete messages each occur 670 times after the boundary.
V1 omits the error. V2 keeps it in both the error-after and positive-growth lists.
The test also keeps a growing non-error message through the growth list alone.

In the real targeted packet, `log_1beed8d231900855e30a` now exposes
`request error`, with counts 1 and 485. This is observed message frequency.
It does not establish a cause, a path, or a request link.

The manifest records all 60 pairs. The two detailed `case_0045` packets are
included here for the targeted agent check. The full generated set is separate
from v1. The source manifest, static artifact hashes, and exact prompt bytes are
unchanged. No agent response or accuracy result is included in this correction.

The run coordinator can now use fresh isolated agents for the two `case_0045`
conditions. Report those responses separately from the primary pilot. Do not
change the primary denominator or accuracy numbers.

See `eval/ranking/agent_protocol_v2.md` for the fixed protocol and command.
See `summary.json` for counts, hashes, and the added frontend messages.
