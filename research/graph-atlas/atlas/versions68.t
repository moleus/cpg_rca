use strict;
use warnings FATAL => 'all';
use Test::More;
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(index_by);
use Digest::SHA qw(sha256_hex);
use List::Util qw(sum);

my $v=index_by('results/twentythird-versions68.csv','repo');
my $d=index_by('results/twentythird-digests68.csv','repo');
my $p=index_by('results/twentythird-screen-full.csv','repo');
my $families=index_by('results/twentythird-families64.csv','repo');
my @steps=qw(pull not_completed not_bug excluded no_log chronology renamed reopened
             closure_missing closure_other closure_time edited candidate);

is(scalar keys %$p,18,'registered histories');
is_deeply([sort keys %$v],[sort keys %$p],'no history skipped or added');
is_deeply([sort keys %$d],[sort keys %$p],'all proofs present');
for my $repo (sort keys %$p) {
    my $r=$v->{$repo};
    my $c=$d->{$repo};
    ok($p->{$repo}{eligible} && $families->{$repo}{sample},"eligible $repo");
    is($r->{links},$p->{$repo}{unique},"link count $repo");
    is($r->{complete}+$r->{unknown},$r->{links},"accounted $repo");
    is(sum(@$r{@steps}),$r->{complete},"one outcome $repo");
    ok($r->{null}<=$r->{explicit} && $r->{explicit}+$r->{pull}<=$r->{links},"edit metadata $repo");
    ok($r->{candidate}<=$r->{events} && $r->{events}<=$r->{rest} && $r->{rest}<=$r->{links},"requests $repo");
    is($r->{candidate},$c->{candidates},"handoff $repo");
    like($r->{receipts},qr/^[a-f0-9]{64}$/,"input digest $repo");
    like($c->{sha256},qr/^[a-f0-9]{64}$/,"output digest $repo");
    is($c->{sha256} eq sha256_hex('') ? 0 : 1,$r->{candidate} ? 1 : 0,"empty proof $repo");
}
sub total {
    my ($k)=@_;
    return sum(map {$_->{$k}} values %$v);
}
is(total('links'),6625,'full population');
is(total('unknown'),2,'unavailable records retained');
is($v->{shardingsphere}{unknown},2,'two REST 404 responses');
is(total('pull')+total('explicit')+total('unknown'),6625,'all returned issues have an explicit edit field');
is(total('candidate'),11,'candidates for production checks');
is(total('events'),82,'event histories checked');
is(scalar(grep {$_->{candidate}} values %$v),7,'repositories with a candidate');
done_testing();
