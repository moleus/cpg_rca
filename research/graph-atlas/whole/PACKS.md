# Historical method records

The [inventory](results/past-methods/inventory.csv) lists every currently published snapshot. A project bundle is a sequence of K records containing issue, repository and parent, each followed by P0, R, S-methods and D records copied from that case. Its SHA-256 column covers each uncompressed projection from the first P0 or R through D inclusive, excluding K. The digest column named graph identifies the full graph. The public projection omits unrelated streams. XZ compresses shared paths and method names across parents. No tar member is extracted. Only validated issue IDs are used in output paths.

Check the bundles offline with Python 3.11 or later. To feed the independent ranking, use a fresh destination. The three Tika projections were also read back and compared byte for byte with the compiler streams.

```sh
python3 -B pack.py
python3 -B pack.py --unpack "$RUN/historical-methods" --projects tika
```

Omit --projects to unpack everything in the inventory. To build from compiler output, use --build with a fresh --folder and the same RUN as run.py. Repeated runs reuse finished bundles. --partial includes only repositories with every case completed and can be used to stage work while other builds are running. The first release holds 183 cases with 1,930,632 declared methods.

The final inventory covers all 313 reports, 34 repositories and 6,223,720 methods. Two writers once collided on a temporary James archive during a retry. The failing temporary stream was rejected. All final XZ archives were read back, unpacked and rechecked against the original compiler projections, including James. Builds now isolate each temporary directory and atomically replace the inventory. To recheck the complete inventory directly with the original RUN, execute the command below. It recomputes all 313 projections from the original full streams and compares the build table and the hashes of the uncompressed records.

```sh
python3 -B pack.py --compare results/past-build.csv
```
