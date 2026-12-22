use strict;
use warnings FATAL => 'all';
use Test::More;
use FindBin;
use lib $FindBin::Bin;
use GithubProjection69 qw(projection sources);
use GithubVersion68 qw(fingerprint);
use ApacheFields qw(digest);
my $l={issue=>'GHDEMO-2',repo=>'demo',committed=>1704067200};
my $r={number=>2,title=>'Queue',body=>"INFO: send\n at x.M.run(M.java:1)\nWARN: \x{03c0} queued",
    created_at=>'2023-12-30T00:00:00Z',closed_at=>'2024-01-03T00:00:00Z',state=>'closed',state_reason=>'completed',
    url=>'https://api.github.com/repos/apache/demo/issues/2',user=>{login=>'unused'}};
my $v={issue=>$l->{issue},text=>fingerprint([@$r{qw(title body)}]),edited=>'null'};
my ($page,$stats)=projection($l,$v,$r);
is_deeply [sort keys %{$page->{fields}}],[qw(created description summary)];
is $page->{fields}{description},$r->{body};
is $stats->{fields_sha256},digest($page->{fields});
is $stats->{logs},2;
for my $delta ({number=>3},{title=>'edited'},{body=>''},{state=>'open'},{pull_request=>{}},{created_at=>'2024-01-02T00:00:00Z'}) {
    ok !eval {projection($l,$v,{%$r,%$delta});1};
}
ok !eval {projection($l,{%$v,edited=>'2024-01-01T00:00:00Z'},$r);1};
ok eval {projection($l,{%$v,edited=>'2023-12-31T23:59:59Z'},$r);1};
my ($a,$b)=('a'x40,'b'x40);
my $m=":100644 100755 $a $b M\0";
my $paths=join '',map {"$m$_\0"} ('src/Old.java','src/New Name.java','src/test/Old.java','src/it/A.java','a.md');
my $s=sources($paths);
is $s->{files},2;
is_deeply $s->{before},[$a];
is_deeply $s->{after},[$b];
is sources('')->{files},0;
ok !eval {sources($paths.$paths);1};
ok !eval {sources($m."a.java");1};
ok !eval {sources(":100644 120000 $a $b M\0src/A.java\0");1};
done_testing;
