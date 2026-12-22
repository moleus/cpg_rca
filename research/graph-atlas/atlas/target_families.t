use strict;
use warnings FATAL => 'all';
use Test::More;
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows);
use List::Util qw(sum);
my @all=rows('results/target-families.csv');
my %k=map {$_->{issue}=>$_} @all;
is scalar(keys %k),228;
is scalar(@all),228;
is scalar(grep {$_->{hit}!=$_->{current_hit}} @all),0;
is scalar(grep {$_->{consistent}!=$_->{current_consistent}} @all),0;
is scalar(grep {$_->{gold}!=$_->{current_gold}} @all),4;
is $k{'PHOENIX-1005'}{current_rank},225;
is $k{'PHOENIX-4171'}{current_rank},'';
is $k{'JDO-246'}{current_rank},'';
is sum(map {$_->{current_gold}} @all),1021;
is sum(map {$_->{gold}} @all),1027;
for my $row ([all=>228,195,206,128,103,37,75,64,75,14],
             [disjoint=>157,140,141,77,59,26,53,34,57,13],
             [planning=>20,12,19,15,13,2,4,10],
             [conversion=>58,47,52,32,23,7,21,14]) {
    my ($name,@want)=@$row;
    my @g=grep {$name eq 'all' || $name eq $_->{family} || $name eq $_->{overlap}} @all;
    my @summary=(scalar @g);
    for my $field (qw(retrieved call path consistent hard_hit hit)) {
        push @summary,scalar grep {$_->{$field}} @g;
    }
    push @summary,scalar grep {$_->{consistent} && !$_->{hit}} @g;
    if (@want==10) {
        push @summary,scalar grep {$_->{call} && !$_->{consistent} && !$_->{hit}} @g;
        push @summary,scalar grep {!$_->{call} && !$_->{consistent} && !$_->{hit}} @g;
    }
    is_deeply \@summary,\@want,$name;
}
done_testing;
