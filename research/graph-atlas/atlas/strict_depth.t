use strict;
use warnings FATAL => 'all';
use Test::More;
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use List::Util qw(sum min);
my $s=index_by("results/depth-summary.csv","group");
for my $panel (
    [qw(history 228 183 75 76 90 411)],
    [qw(near 83 67 36 38 47 87)],
    [qw(distant 123 99 33 32 37 584)],
    [qw(unreached 22 18 6 6 6 1380)],
    [qw(remote 145 116 39 38 43 599)],
    [qw(remote_disjoint 101 81 29 29 33 643)]
) {
    my ($k,@v)=@$panel;
    is_deeply([@{$s->{$k}}{qw(n need registered agreement both86 minimum_width)}],\@v,$k);
}
my @families=grep {/^by_/} keys %$s;
for my $c (qw(n gold parsed mapped hard_targets retained registered agreement wins losses both86)) {
    is(sum(map {$s->{$_}{$c}} @families),$s->{remote}{$c},"$c exhaustive");
}
my $d=index_by('results/strict-depth.csv','issue');
my $f=index_by('results/rank-frontier.csv',qw(issue model));
my %bad;
for my $k (sort keys %$d) {
    my $r=$d->{$k};
    my @v=map {delete $f->{"$k/$_"}} qw(registered initialized);
    my $m=$r->{nearest};
    $bad{$k}++ unless $r->{group} eq ($m==-1?'unreached':$m>2?'distant':'near')
        && $r->{first43}==$v[0]{best} && $r->{both86}==min(map {$_->{best}} @v)
        && ($r->{both86}<=10)==!!sum(map {$_->{matched}} @v);
}
is_deeply(\%bad,{},"strata and minima");
is(scalar keys %$f,0,"no spare frontiers");
my @roots=rows("results/root-effect.csv");
my @far=grep {$_->{group} ne 'near'} @roots;
is(scalar @far,145,"distant and disconnected");
my @fields=qw(anchors stack lines deep_bothcall_targets deep_receiver_targets hard_targets);
for my $pair ([\@roots,514,921,0,870,377,150,577,1787,3412,870,384,153],
              [\@far,295,459,0,529,170,35,327,735,1723,529,171,35]) {
    my ($rows,@want)=@$pair;
    my @observed=map {my $f=$_; sum(map {$_->{$f}} @$rows)} (map {"prior_$_"} @fields),@fields;
    is_deeply(\@observed,\@want,"paired root and target counts");
}
is_deeply([sort map {$_->{issue}} grep {$_->{group} eq 'unreached' && $_->{receiver}>0} values %$d],
    [qw(DRILL-2590 DRILL-3554 FALCON-2125)],"data without a mixed call path");
is_deeply([@{$s->{remote}}{qw(gold retrieved mapped target_expr retained hard lost_to_filter)}],
    [650,393,650,643,22,9,30],"filter failure before ranking");
done_testing();
