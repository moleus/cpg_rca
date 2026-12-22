use strict;
use warnings FATAL => 'all';
use Test::More;
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(index_by);
my $s=index_by('results/path-rescue.csv','group');
my $c=index_by('results/path-rescue-cases.csv','issue');
is(scalar keys %$c,145);
for my $grp (sort keys %$s) {
    my $g=$s->{$grp};
    my @rows=grep {
        $grp eq 'all' || $grp eq 'by_'.$_->{family} || $grp eq 'archive_'.$_->{overlap} ||
        $grp eq ($_->{gold}==1?'one':'many') || $grp eq ($_->{call}?'distant':'unreached')
    } values %$c;
    is(scalar @rows,$g->{reports},$grp);
    for my $field (qw(retrieved call receiver consistent hard promoted any10 joint10 joint100 blind100)) {
        is(scalar(grep {$_->{$field}} @rows),$g->{$field},"$grp $field");
    }
    my $n=$g->{minimum};
    ok(5*$n>=4*@rows && 5*($n-1)<4*@rows);
    my $cut=$g->{min_rank_with_routes};
    my $hit=grep {$_->{receiver} || $_->{best}<=$cut} @rows;
    my $below=grep {$_->{receiver} || $_->{best}<$cut} @rows;
    ok($hit>=$n && (!$cut || $below<$n));
}
for my $r (values %$c) {
    ok($r->{best}>0 && $r->{any10}>= $r->{promoted});
    is($r->{joint10},0+!!($r->{receiver} || $r->{best}<=10));
    is($r->{joint100},0+!!($r->{receiver} || $r->{best}<=100));
    isnt($r->{joint100},$r->{blind100});
}
my @cols=qw(minimum promoted any10 joint10 joint100 blind100 min_rank_with_routes);
is_deeply([@{$s->{all}}{@cols}],[116,44,52,92,111,34,163]);
is_deeply([@{$s->{archive_disjoint}}{@cols}],[81,32,39,58,76,25,200]);
is_deeply([@{$s->{one}}{@cols}],[51,16,19,34,44,19,322]);
my @missing=grep {$_->{blind100}} values %$c;
is(scalar(grep {$_->{call}} @missing),27);
is(scalar(grep {$_->{retrieved}} @missing),18);
done_testing();
