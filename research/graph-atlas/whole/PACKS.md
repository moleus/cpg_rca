# Historical method records

The [inventory](results/past-methods/inventory.csv) lists every currently published snapshot. A project bundle is a sequence of K records containing issue, repository and parent, each followed by P0, R, S-methods and D records copied from that case. Its SHA-256 column covers each uncompressed projection from the first P0 or R through D inclusive, excluding K. The digest column named graph identifies the full graph. The public projection omits unrelated streams. XZ compresses shared paths and method names across parents. No tar member is extracted. Only validated issue IDs are used in output paths.

Check the bundles offline with Python 3.11 or later. To feed the independent ranking, use a fresh destination. The three Tika projections were also read back and compared byte for byte with the compiler streams.

```sh
python3 -B pack.py
python3 -B pack.py --unpack "$RUN/historical-methods" --projects tika
```

Omit --projects to unpack everything in the inventory. To build from compiler output, use --build with a fresh --folder and the same RUN as run.py. Repeated runs reuse finished bundles. --partial includes only repositories with every case completed and can be used to stage work while other builds are running. The first release holds 183 cases with 1,930,632 declared methods.
