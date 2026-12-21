use strict;
use warnings FATAL => 'all';
use Test::More;
use FindBin;
use lib $FindBin::Bin;
use DecisionSource qw(decisions deliveries);
use AtlasTables qw(rows);
chdir "$FindBin::Bin/.." or die $!;
my @hops=rows('whole/results/line-transfer/hops.csv');
my @p=grep {$_->{issue} eq 'SLIDER-905' && $_->{id}==5779 && $_->{step}<=8} @hops;
is(scalar @p,9);
my %tree=map {$_->{node}=>[@$_{qw(to edge op)}]} @p;
my $route=deliveries(\%tree,82998);
is_deeply($route,['carried',77843,0,1,'77831.77836.77835.77833.83525.83519.83521.82998']);
for my $a (@p) {
    my $copy={%tree,$a->{node}=>[@{$tree{$a->{node}}}]};
    $copy->{$a->{node}}[2]='op';
    ok(!defined deliveries($copy,82998),"reject wrong operation at $a->{node}");
}
my $d='b' x 64;
my $stream=join('', map {join("\t",'P',4,@$_{qw(node to edge)},
    "$_->{node}\@Y.java:$_->{line}/$_->{op}/producer")."\n"} reverse @p)
    ."R\t1\tY.java:230-253 producer\nS\tmethods\t1\nS\tvisited_log\t0\nS\tvisited_exact\t9\nD\t$d\n";
sub read_tree {
    my ($text,$match)=@_;
    open my $h,'<',\$text or die $!;
    my @res=decisions($h,undef,undef,$match);
    close $h or die $!;
    return \@res;
}
is_deeply(read_tree($stream,\&deliveries),[[$d,1,1,0,0,1],[4,1,82998,@$route]]);
is_deeply(read_tree($stream),[[$d,1,1,0,0,0]]);
is(read_tree($stream=~s{instance/}{static/}r,\&deliveries)->[1][3],'carried');
is(read_tree($stream=~s/230-253/229-253/r,\&deliveries)->[0][3],1);
for my $broken (qw(load store assign use argument return)) {
    is(read_tree($stream=~s/\t$broken\t/\tcontrol\t/r,\&deliveries)->[0][5],0,$broken);
}
for my $spec (['inline',0,1,2,3,4,7,8],['field',0,1,2,7,8],['parameter',3,4,5,6,7,8],
              ['parameter',3,4,7,8],['local',5,6,7,8]) {
    my ($type,@take)=@$spec;
    my (%t,$prev);
    for my $h (@p[@take]) {
        my $edge=$prev ? $h->{edge}:'seed';
        $edge='argument' if $h->{op} eq 'call' && $t{$prev}[2] eq 'parameter';
        $t{$h->{node}}=[$prev//0,$edge,$h->{op}];
        $prev=$h->{node};
    }
    is(deliveries(\%t,82998)->[0],$type);
}
open my $g,'-|','gzip','-dc','whole/results/SQOOP-1400.all.tsv.gz' or die $!;
my ($s,@links)=decisions($g,undef,undef,\&deliveries);
close $g or die $?;
is_deeply([@$s[1..5]],[4955,151,0,0,2]);
is_deeply(\@links,[[4,2675,3993,'field',4027,0,1,'3945.4002.3992.3993'],
    [4,1230,18946,'local',18957,0,1,'18952.18953.18946']]);
done_testing;
