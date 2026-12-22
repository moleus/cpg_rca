# Is there a declared operation behind a name match?

Promoting a matching operation on 445 known reports [gained one hit and lost seven](results/operations46-summary.csv). The gain was STRATOS-956. [Its client](operations46.md) calls a generated stub. A second test requires a declaration in the pre-fix project's WSDL. Selecting the ten reports that have both an operation candidate and a WSDL file already retains one gain and one loss under the original operation rule. The other 435 orders are unchanged by the proposed filter relative to registered. The full denominator is 445. This is exploratory and the motivating example is in the evaluation.

## Source inventory

For each of those ten parents, read every regular file with a case-insensitive WSDL extension from the Git tree. Validate path count against the prior inventory, then byte length, object ID and a manifest of sorted paths with object IDs. Read each distinct object once per snapshot. Select direct child operations of WSDL 1.1 port types or WSDL 2.0 interfaces by namespace. Exclude bindings, comments and imports. Skip documents with a document type, null bytes or unsuccessful XML parsing and count the rejects. Keep test interfaces visible. No case or candidate is dropped.

There are **529 paths, 487 distinct objects counted per snapshot, 22 rejects, 1,368 declarations and 864 distinct names counted per snapshot**. The [inventory](results/wsdl50.csv) stores SHA-256 of exact UTF-8 names. It includes `undeployServiceGroup` in STRATOS-956. The names alone cannot determine a receiver, deployment, executed branch or argument. A conflicting declaration in a fixture can produce a false match.

An initial fetch with a blob exclusion filter left both requested objects missing in NPANDAY-343. The reader now uses the existing direct object recipe with explicit IDs and no filter. It checks which IDs remain unavailable before any fetch. A second pass with lazy fetching disabled reproduced all bytes of the inventory. The reader owns this check on every refresh.

## Orders and verification

Recreate the registered order, candidate identity and operation mask from the verified exports. Promote an operation only if its exact candidate method name occurs in the interface set, preserving its registered position within the promoted group. Rotate the surviving mask by half the eligible set as a control. Preserve the last rank of each tie. Evaluate direct edits after scoring. In the ten reports the prior mask marked 125 of 532,239 candidates and two of 26 edits. No newly promoted method is possible in the 435 others. Compare all 445 rows with the unchanged recorded orders where appropriate. Separate gains and losses and report source rejects even if ranks agree.

```sh
perl atlas/wsdl50.pl "$W" --fetch | cmp - results/wsdl50.csv
ARCHIVE_INPUTS="$W" prove atlas/wsdl50.t
export PYTHONPATH="$PWD:$PWD/whole"
python3 -Bm unittest whole.test_binding50
prove atlas/binding50.t
for v in ninth eleventh twentieth twentyfirst
do
    f="$EXPORTS/$v/methods.tsv.xz"
    python3 -Bm whole.replay50 "$v" "$f"
    python3 -Bm whole.replay50 "$v" "$f" --verify
done
perl atlas/binding50.pl > results/binding50-summary.csv
```

The Python runs use private exports in the cloud. The Perl replay needs XML::LibXML, the original project mirrors and the published service inventory.
