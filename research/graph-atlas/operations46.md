# Following an operation across a generated service client

## Why a success log can accompany a failure

[STRATOS-956](https://github.com/apache/stratos/commit/37bfda451e73a746e167a17249a84d2a5f526b4d) has one recognized log line and no recognized stack coordinate. At the pinned parent the short static explanation is a normal return when the named service group is absent.

1. [The REST handler](https://github.com/apache/stratos/blob/a249362d8d1a09caf40f5278091ea1baecc38a6a/components/org.apache.stratos.rest.endpoint/src/main/java/org/apache/stratos/rest/endpoint/api/StratosApiV41Utils.java#L1491-L1502) logs success after the call completes. It wraps exceptions if they arrive.
2. [The manager](https://github.com/apache/stratos/blob/a249362d8d1a09caf40f5278091ea1baecc38a6a/components/org.apache.stratos.manager/src/main/java/org/apache/stratos/manager/grouping/manager/ServiceGroupingManager.java#L37-L58) selects the default deployer. [The deployer](https://github.com/apache/stratos/blob/a249362d8d1a09caf40f5278091ea1baecc38a6a/components/org.apache.stratos.manager/src/main/java/org/apache/stratos/manager/grouping/deployer/DefaultServiceGroupDeployer.java#L236-L256) passes the name to the autoscaler client.
3. [The client](https://github.com/apache/stratos/blob/a249362d8d1a09caf40f5278091ea1baecc38a6a/components/org.apache.stratos.manager/src/main/java/org/apache/stratos/manager/client/AutoscalerServiceClient.java#L89-L92) calls `stub.undeployServiceGroup(serviceGroupName)`. Among 2,516 regular Java paths there is no AutoScalerServiceStub.java. The checked-in [WSDL operation](https://github.com/apache/stratos/blob/a249362d8d1a09caf40f5278091ea1baecc38a6a/service-stubs/org.apache.stratos.autoscaler.service.stub/src/main/resources/AutoScalerService.wsdl#L1223) and [SOAP action](https://github.com/apache/stratos/blob/a249362d8d1a09caf40f5278091ea1baecc38a6a/service-stubs/org.apache.stratos.autoscaler.service.stub/src/main/resources/AutoScalerService.wsdl#L1507) give candidates for the missing link.
4. [The service method](https://github.com/apache/stratos/blob/a249362d8d1a09caf40f5278091ea1baecc38a6a/components/org.apache.stratos.autoscaler/src/main/java/org/apache/stratos/autoscaler/api/AutoScalerServiceImpl.java#L471-L479) forwards the name to [the registry](https://github.com/apache/stratos/blob/a249362d8d1a09caf40f5278091ea1baecc38a6a/components/org.apache.stratos.autoscaler/src/main/java/org/apache/stratos/autoscaler/registry/RegistryManager.java#L482-L495). A nonempty name can produce a missing resource. The existence guard then skips deletion and the method returns normally. The patch raises an exception on that branch and narrows the wrapper's catch.

The source supports this explanation. The deployment target, the actual input and the executed branch remain unknown. A shared operation name alone cannot establish dispatch. The [measured mixed call distances](whole/results/twentyfirst/evaluation/edits.csv) of 9 and 10 for IDs 398 and 1308 may traverse callers in either direction. They do not measure RPC depth. Neither direct method had a directed receiver witness even at unrestricted depth.

## Scope of the hypothesis

[Tree inventory](results/service-contracts.csv) covers 626 report snapshots in 121 repositories. It checks every parent against the original entry count, regular Java count and sorted Java path and object digest. The 1,544,269 entries include 784,627 regular Java files. There are 6,870 interface description paths by suffix or standard OpenAPI filename. Each file is counted per snapshot. This scan reads tree metadata, excludes links and keeps a separate count outside common fixture directories. Its scope is the host tree at each revision.

| Reports | Any interface file | Outside fixture directories | WSDL |
|---|---:|---:|---:|
| All 626 | 272 | 244 | 79 |
| Historical difficult 145 | 46 | 41 | 12 |
| Latest intake 178 | 55 | 44 | 32 |

The historical registered order already covers 39 of 145. Perfect recovery of every remaining case with a detected interface file would add 35 and reach only 74. Even on top of the [optimistic seven orders plus writers and receivers](writer-limits.md), files appear in only 9 of the 38 remaining reports. All nine would be needed for 116. Presence in the same project says little about whether an operation actually participates in a failure.

## Retrospective test

The hypothesis came from an opened result. None of the following comparisons can validate it independently. The primary variant `operation` uses only ordered method words and a fixed action dictionary. It can apply without an interface file. The inventory is used for stratification only.

For every log root in the complete graph, keep lower-initial method names with at least three tokens. Require an initial token of at least two characters and two distinct following tokens. Reject numbers in those positions. Compare with production methods in another file outside all observed roots. Require matching words after the verb, in order through the end of the shorter name. For example, the object words in undeployServiceGroup also occur in undeployServiceGroupDefinition. Promote matching action families ahead of the rest, preserving the registered order and worst ranks within ties.

Compare with identical verbs, ignoring verbs, rotating the promotion flags by half the eligible set, and protecting every group with registered worst rank at most eight. Every method remains in the pool. The last variant can move more than two places when a tie straddles the protected boundary. Score every variant before reading direct edit IDs. The independent table check compares the original rank of every edit and recomputes report hits, gains, losses and the optimistic ceiling of the operation signal. Zero-label cases remain misses.

## Reproduction on the cloud worker

From the atlas directory use the pinned Git object caches in W and the original method exports from the matching wave. Keep the published orders and receipts in the current checkout. Run once in a fresh output directory and repeat with `--verify` for each wave. A checkout with results already present uses verification only.

```sh
perl atlas/service_contracts.pl "$W" | cmp - results/service-contracts.csv
prove atlas/service_contracts.t atlas/operations46.t
export PYTHONPATH="$PWD:$PWD/whole"
python3 -Bm unittest whole.test_operations46
for v in ninth tenth eleventh twelfth thirteenth fourteenth fifteenth sixteenth twentieth twentyfirst
do
    python3 -Bm whole.replay46 "$v" "$EXPORTS/$v/methods.tsv.xz" --verify
done
perl atlas/operations46.pl | cmp - results/operations46-summary.csv
```

The check requires 445 reports, 5,550,772 candidates and 1,687 direct edits. The first eight waves have 228 reports. Waves 20 and 21 contribute 39 and 178. The older exports use the published candidate keys, order digests and complete registered rank vectors. Waves 20 and 21 also require the original archive digests. The replay makes no new graph or network requests.
