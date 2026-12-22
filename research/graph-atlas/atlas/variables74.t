use strict;
use warnings FATAL => 'all';
use Test::More;
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(index_by rows);
use List::Util qw(sum);

for my $arg ('','paths') {
    my $target=$arg ? 'results/variables74-paths.csv' : 'results/variables74.csv';
    open my $h,'-|',$^X,'atlas/variables74.pl',($arg ? ($arg) : ()) or die $!;
    my $data=do { local $/; <$h> };
    ok(close($h),'source checks');
    open my $f,'<:raw',$target or die $!;
    is($data,do {local $/; <$f>},$target);
    close $f or die $!;
}
my $r=index_by('results/variables74.csv','group');
is($r->{all}{n},1964,'all snapshots');
for my $key (keys %{$r->{all}}) {
    next if $key eq 'group';
    if ($key=~/^var/) {
        ok(!length($r->{all}{$key}) && !length($r->{legacy}{$key}) && length($r->{detailed}{$key}),"$key availability");
    } else {
        is($r->{all}{$key},$r->{legacy}{$key}+$r->{detailed}{$key},$key);
    }
}
my $s=index_by('results/variables74-paths.csv',qw(group unit));
for my $unit (qw(report edit)) {
    my $t=$s->{"all/$unit"};
    for my $key (keys %$t) {
        next if $key eq 'group' || $key eq 'unit';
        is(sum(map {$s->{"$_/$unit"}{$key}} qw(nineteenth twentieth twentyfirst)),$t->{$key},"$key $unit");
    }
}
is_deeply([@{$s->{'all/edit'}}{qw(n absent survives needsLocalGroup needsFieldGroup needsBoth alternatives)}],
          [801,519,181,51,18,28,4],'method partition');
is_deeply([@{$s->{'all/report'}}{qw(n absent survives needsLocalGroup needsFieldGroup needsBoth alternatives)}],
          [287,141,124,10,4,7,1],'report partition');
is_deeply([@{$s->{'difficult/report'}}{qw(n absent instanceLoss staticLoss)}],[10,7,3,0],'difficult reports');
my $e=index_by('whole/results/cuts43/nineteenth/edits.csv',qw(issue id));
is_deeply([@{$e->{'LUCENE-7538/15602'}}{qw(full fields localsAndParams variables)}],[3,8,3,-1],'alternative path');
done_testing();
