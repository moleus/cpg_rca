use strict;
use warnings FATAL => 'all';
use Test::More;
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);

my $path='results/synapse-effects.csv';
my $index=index_by($path,qw(issue method));
my $cases=index_by('results/strict-depth.csv','issue');
my %expected;
for my $t (rows('whole/results/eleventh/targets.tsv.gz')) {
    my $k=$t->{issue};
    next unless $k=~/^SYNAPSE-/ && exists($cases->{$k}) && $cases->{$k}{group} ne 'near';
    my ($coord)=$t->{method}=~/:([^:]+)$/;
    $expected{"$k/$coord"}=1;
}
is_deeply([sort keys %$index],[sort keys %expected],"every distant patch method");
is(scalar keys %expected,6,"six edits");
for my $r (values %$index) {
    my $s=$cases->{$r->{issue}};
    is_deeply([@$r{qw(group case_registered case_agreement)}],[@$s{qw(group registered agreement)}],"original ranks");
    isnt($r->{before},$r->{after},"changed file");
}
is_deeply([map {$_->{matched_lines}} rows($path)],[0,0,1,1,0,2],"matching lines under frozen input parser");
SKIP: {
    skip "set ELEVENTH_INPUTS to verify original objects", 2 unless $ENV{ELEVENTH_INPUTS};
    open my $h,'-|',$^X,"$FindBin::Bin/synapse_effects.pl",$ENV{ELEVENTH_INPUTS} or die $!;
    open my $saved,'<',$path or die $!;
    local $/;
    is(scalar <$h>,scalar <$saved>,"recovered effects");
    ok(close($h),"replay status");
}
done_testing;
