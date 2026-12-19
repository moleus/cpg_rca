# A missed logger can make a case look harder than it is

The [frozen intake](whole/NINTH.md) depends on finding the right logger and frame methods. Some log lines name the class directly even when the matcher fails to recover the correct site. The following sensitivity check preserves the original rows. It removes reports with different levels of visible file evidence. A matched file can contain many methods and a logged class name can be a payload.

| Excluded if a modified production Java file is named | Historical first evaluations | Ninth initialized prior |
|---|---:|---:|
| Original cohorts | 81/341 | 11/32 |
| Class in logger position | 80/338 | 10/31 |
| Qualified class anywhere in the line | 75/331 | 10/31 |
| Simple file stem anywhere | 69/321 | 8/29 |

Additionally requiring the ninth methods to lie outside recognized frame files gives 7/24 under the stem rule. All three primary reports with a visible stem were prior hits. Only one has a qualified match. The [historical first-time results](results/through-eight.csv) include several previously frozen models. The [newer prior](whole/results/ninth/eligibility.csv) is fixed. Never pool these as one prospective score. The stricter counts are diagnostics after seeing outcomes.

## JSPWIKI-102

The report names two loggers. One line has the class com.ecyrd.jspwiki.util.MailUtil directly after ERROR. The [parent declaration](https://github.com/apache/jspwiki/blob/c3249de16ac37d31136cc167b2d530a80f6ca9bb/src/com/ecyrd/jspwiki/util/MailUtil.java#L201-L205) initializes a private static flag to false and binds the logger to MailUtil.class. The [five-argument method](https://github.com/apache/jspwiki/blob/c3249de16ac37d31136cc167b2d530a80f6ca9bb/src/com/ecyrd/jspwiki/util/MailUtil.java#L293-L343) contains both the edited assignment at 306 and the error logger at 340. This case passes the frozen remote test with prior rank four. It cannot support a claim about a different logging method based on that test alone.

The flag controls lookup at line 300. Its only ordinary assignment after initialization requires the flag to be true already. With ordinary Java execution from the declared default it cannot make the first transition to true. A static edge from 306 back to 300 would therefore be a poor explanation for the first failure. The branch selecting the service sets the local session variable. On a missing session the fallback creates another session, used by a message that reaches the transport. A thrown mail exception is logged and rethrown. The [patch](https://github.com/apache/jspwiki/commit/7ff0e70af9815f8e8b14b0f3bdf7949f0d5d0675) reverses both the field initializer and the assignment after a successful lookup. The initializer at 201 is outside the changed method. The method label alone misses that intervention. The report cannot establish which deployed configuration was present.

[The JVM probe](atlas/mail_probe.py) pins both source hashes, checks that only lines 201 and 306 differ and extracts the initializer and exact method independently. It combines all four pairs with presence or absence of the service and acceptance or rejection of the local session, then calls twice per process. [Substitute services](runtime/MailProbe.java.in) expose the chosen session, lookup count, flag before and after the call and logged exception count. The transport performs no network or mail operation. This checkpoint includes the experiment definition. Execution is pending. No probe or diagnosis enters scoring.

## Recovering logger sites without message literals

[The lexical pass](atlas/NamedLogs.pm) uses the reported severity and qualified category before looking at any patch or ranks. It searches the entire parent tree for matching Java file stems and package declarations. It masks comments, character literals and string contents. The same-line calls either use a conventional log or logger name or a receiver with a getLogger or getLog assignment for this class. Each [site](results/project-sites.tsv.gz) has a line and a one-based byte column. Bound means a lexical class assignment was found in the file. Unique means one candidate for that category and severity across the tree. Shadowing, aliases, multiline calls and custom facades can break these assumptions.

The [independent join](atlas/project_sites.pl) checks against the old matched method spans where available, then against the patch labels. Across 556 reports it finds 1,684 sites in 94 reports. Of those sites 1,204 have a class binding and 33 are also unique. The 341 historical reports have 404 sites, of which 155 overlap a previous logger method. The remaining 249 span 30 reports. Three new sites are both unique and class-bound. None of those three sits in a target method. The two file matches in RATIS-1418 include one target method, yet all four reported messages from GrpcLogAppender refer to sending a request. The [first site](https://github.com/apache/ratis/blob/0e380739f9eeb240c4ad2cf4ba5264cf03cf4b05/ratis-grpc/src/main/java/org/apache/ratis/grpc/server/GrpcLogAppender.java#L284) describes a received reply and [the other](https://github.com/apache/ratis/blob/0e380739f9eeb240c4ad2cf4ba5264cf03cf4b05/ratis-grpc/src/main/java/org/apache/ratis/grpc/server/GrpcLogAppender.java#L600) asks a follower to install a snapshot. This is a counterexample to trusting a category and severity alone.

Among the 32 primary ninth reports there are 226 sites in 13 reports and five unique bound sites in three reports. Only one intersects a target. JSPWIKI-102 has five possible UserManager calls and just one MailUtil error call at line 340, column 13. The latter is exactly the call missed by the literal matcher. The [site ledger](results/project-site-gate.csv) leaves comparison to historical logger spans blank for the ninth cohort. The site pass is diagnostic and leaves the original evaluation untouched.

## Audit and replay

[The check](atlas/NamedLogs.pm) rereads the pinned Jira fields and the modified production file names at every pre-fix parent. It counts matching files once per report. The broadest rule checks a case-sensitive stem token. The next requires the declared package plus stem. The narrowest requires that spelling after severity, with optional punctuation and up to three bracket fields. This is a conservative sensitivity analysis for named classes. A package abbreviation, a custom logger name or an unresolved implementation may evade all three. No author or log content is released. [Per-report flags](results/project-names.csv) include all 556 inputs. [The independent gate](atlas/ninth_gate.pl) reports the new subsets under review/no_*.

```sh
prove atlas/log_evidence.t atlas/named_logs.t &&
perl atlas/project_observations.pl "$W" 90 --names > "$W"/project-names.csv &&
diff -u results/project-names.csv "$W"/project-names.csv
perl atlas/project_observations.pl "$W" 90 --sites > "$W"/project-sites.tsv &&
gzip -dc results/project-sites.tsv.gz | cmp - "$W"/project-sites.tsv
perl atlas/project_sites.pl "$W" --ninth > "$W"/site-gate.csv &&
diff -u results/project-site-gate.csv "$W"/site-gate.csv
python3 -Bm atlas.mail_probe "$W" > "$RUN/mail-probe.csv"
```
