# Coordinates of previously opened direct edit IDs

[Methods](results/roles57/methods.csv) contains exactly the four direct IDs for GUACAMOLE-942 and HAWQ-1215 and the nine for SENTRY-169, SENTRY-1265, STRATOS-362, STRATOS-849 and STRATOS-956. IDs are local to the pre-fix snapshot. Each coordinate gives a repository-relative path, inclusive line interval and method name. No interpretation of the edit is assigned here.

From research/graph-atlas verify the public ID sets, parent, export and order digests against the evaluation and body tables, then recompute each selected-row digest from the published coordinates.

```sh
python3 -Bm whole.roles57 --public
```

[The seven receipts](results/roles57/proofs.csv) retain the original compressed export digest and the complete ordered candidate digest. Rebuilding the latter requires the verified private exports. With ST20 and ST21 set to the corresponding stage roots, in a fresh checkout without the output directory run the first command, then verify. In a checkout containing the tables run just the second.

```sh
m20="$ST20/whole/results/twentieth/methods.tsv.xz"
m21="$ST21/whole/results/twentyfirst/methods.tsv.xz"
python3 -Bm whole.roles57 "$m20" "$m21"
python3 -Bm whole.roles57 "$m20" "$m21" --verify
```

[The extractor](roles57.py) streams both exports, checks each compressed SHA-256, then hashes UTF-8 issue, ID and coordinate separated by tabs with a final LF for every candidate in order. All 217 snapshot orders and sizes matched their registered receipts and body inventories. Each selected ID was at its numeric position, with matching role and production flags. Selection uses only the seven named reports and direct IDs. A preliminary public checker used literal escape sequences in the digest string. Switching it to the same tab and LF bytes as the generator reconciled the receipts without changing any coordinates. Both CSVs matched fresh serializations and the public check passed.
