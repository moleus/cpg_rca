use strict;
use warnings FATAL => 'all';
use Test::More;
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
my $f='results/variable-returns.csv';
my $index=index_by($f,qw(issue id));
is scalar(keys %$index),382;
is $index->{'PIG-3552/10692'}{status},'passes';
is $index->{'PDFBOX-1595/2166'}{status},'passes';
is $index->{'DRILL-2590/7700'}{consistent},26;
is $index->{'DRILL-3554/8468'}{consistent},26;
my @main=grep {$_->{wave}!~/^(?:seventeenth|eighteenth)$/} values %$index;
is scalar(@main),350;
my @yes=grep {$_->{steps}>0} @main;
is scalar(@yes),82;
my @off=grep {!($_->{instance} || $_->{static}) && ($_->{local} || $_->{parameter})} @yes;
is scalar(grep {$_->{store} || $_->{load}} @off),0;
for my $pair ([\@yes,49,8,12,13],[\@off,5,4,3,11],
    [[grep {$_->{local}} @yes],8,4,8,1],
    [[grep {$_->{parameter}} @yes],32,8,12,13],
    [[grep {$_->{instance}} @yes],38,4,7,2],
    [[grep {$_->{static}} @yes],0,0,2,0]) {
    my ($list,@want)=@$pair;
    my %n;
    $n{$_->{status}}++ for @$list;
    is_deeply [map {$n{$_}//0} qw(passes restored longer no_alternative)],\@want;
}
my $p=index_by("whole/results/fourteenth/variable-census/paths.csv",qw(issue method view mode));
for my $r (values %$p) {
    next unless $r->{mode} eq "receiver" && $r->{view} eq "all";
    if ($r->{issue} eq "PIG-3552" && $r->{steps}==12) {
        like $r->{points},qr{UriUtil.java:40/literal/.*:113/guard/if .*:119/write/totalInputFileSize .*:126/op/SELECT .*:80/local/totalInputFileSize .*:82/call/info};
    }
    if ($r->{issue} eq "PDFBOX-1595" && $r->{steps}==4) {
        like $r->{points},qr{Parser.java:482/read/startXrefOffset .*:227/parameter/startxrefBytePosValue .*:244/call/warn};
    }
}
done_testing(16);
