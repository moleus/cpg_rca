use strict;
use warnings FATAL => 'all';
use Test::More;
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use List::Util qw(sum);

for my $pair ([qw(groups sites77)],[qw(cases visits77)]) {
    my ($mode,$name)=@$pair;
    my $actual=qx{$^X atlas/sites77.pl $mode};
    is($?,0,$mode);
    open my $h,'<',"results/$name.csv" or die $!;
    local $/;
    is($actual,scalar <$h>,$name);
}
my $groups=index_by('results/sites77.csv','group');
for my $item ([all=>1964,572,398530],[legacy=>886,440,395592],[updated=>1078,132,2938],
    [hard=>145,67,34097],[hardSeparate=>101,44,33583],[laterHard=>8,0,0],
    [review=>41,16,826],[reviewSeparate=>32,13,756],[rerun=>16,16,826]) {
    my ($name,@values)=@$item;
    is_deeply([@{$groups->{$name}}{qw(reports affected unvisitedSites)}],\@values,$name);
}
my @rows=rows('results/visits77.csv');
is(sum(map {$_->{edits}} @rows),248,'edits');
is(sum(map {$_->{called}} @rows),201,'calls within 24');
is(sum(map {$_->{methods}-$_->{boundMethods}} @rows),1926,'methods without symbol');
is(scalar(grep {$_->{unboundAccess} && $_->{siteUncertain}} @rows),41,'binding gaps');
is_deeply([map {$_->{issue}} grep {$_->{visitor} eq 'updated' && $_->{unvisitedSites}} @rows],
    [qw(DRILL-1948 DRILL-2758 DRILL-6746)],'three newer gaps');
done_testing();
