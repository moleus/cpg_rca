use strict;
use warnings FATAL => 'all';
use Test::More;
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use List::Util qw(sum0);
require "$FindBin::Bin/sites58.pl";

my $g=index_by('whole/results/nineteenth/graphs.csv',qw(issue view));
my $s=index_by('whole/results/arrow_sites/sites.csv','issue');
for my $k (sort keys %$s) {
    my $graph=$g->{"$k/all"};
    my $r=$s->{$k};
    is(account($graph,$r),'template',$k);
    ok(!eval {account($graph,undef)},"$k missing witness");
    for my $bad ([path=>'src/Main.java'],[entered=>1],[attached=>0],[differentIdentity=>1],
                 [owner=>3],[sameSpan=>0],[graph=>'stale'],[directive=>'ordinary'],[branch=>'rhs']) {
        ok(!eval {account($graph,{%$r,$bad->[0]=>$bad->[1]})},"$k $bad->[0]");
    }
}
my $file='results/sites58.csv';
open my $run,'-|',$^X,"$FindBin::Bin/sites58.pl" or die $!;
open my $f,'<',$file or die $!;
{
    local $/;
    is(<$run>,<$f>,'all paired snapshots');
}
close $run or die;
my @data=rows($file);
is(@data,287);
for my $col (qw(sourceInvocations siteSource siteOther siteUncertain unvisitedSites)) {
    my $source=$col eq 'sourceInvocations'?'explicit':$col;
    is(sum0(map {$_->{$col}} @data),sum0(map {$_->{$source}} grep {$_->{panel} eq 'all'} rows('results/cuts43-calls.csv')),$col);
}
is(sum0(map {$_->{template}} @data),3);
is(sum0(map {$_->{remaining}} @data),0);
done_testing;
