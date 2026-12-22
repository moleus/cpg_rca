use strict;
use warnings FATAL => 'all';
use Test::More;
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use List::Util qw(sum);
my $f='results/signal-limits.csv';
my $index=index_by($f,qw(issue model));
is(scalar keys %$index,484,'two orders on 228 historical and 14 development reports');
for my $panel (qw(dev transfer)) {
    my $root="whole/results/pm-$panel";
    my $signal=index_by("$root/evaluation/signals.csv",qw(issue id));
    my $score=index_by("$root/scores.csv",qw(issue model arm));
    my %n;
    for my $e (rows("$root/evaluation/edits.csv")) {
        my $k=join '/',@$e{qw(issue model)};
        my $t=$score->{"$k/base"};
        my $a=$signal->{"$e->{issue}/$e->{id}"};
        my $cut=1/(10+$t->{ahead}+$t->{tied});
        my $r=1/(10+$e->{base});
        my $d=$a->{exact_q} || $a->{wide_q};
        my $c=$a->{call_q};
        my $ok=$a->{declared} && $a->{production} && !$a->{root_role};
        my $s=$n{$k}//=[0,0,0,0];
        $s->[0]++;
        $s->[1]++ if $ok && $c && $d && $r+0.5/11>=$cut-1e-14;
        $s->[2]++ if $ok && ($c || $d) && $r+0.5/11>=$cut-1e-14;
        $s->[3]++ if $ok && $c && $d && $r+1/11>=$cut-1e-14;
    }
    for my $k (keys %n) {
        my $v=$index->{$k};
        die "cohort $k" if ($v->{overlap} eq 'development') != ($panel eq 'dev');
        die "ceiling $k" unless join(',',@$v{qw(gold half either_half full)}) eq join(',',@{$n{$k}});
    }
    is(scalar keys %n,$panel eq 'dev'?28:456,"matched $panel");
}
sub check {
    my ($model,$group,$expect,$split)=@_;
    my @r=grep {$_->{model} eq $model && ($group eq 'all'?$_->{overlap} ne 'development':$_->{overlap} eq $group)} values %$index;
    my @steps=qw(call data either joint positive either_positive half either_half full);
    my @u=map {my $f=$_; sum map {0+($_->{base} || !!$_->{$f})} @r} @steps;
    my @hits=map {my $f=$_; sum map {$_->{$f}} @r} qw(base hit);
    my %counts;
    $counts{$_->{reason}}++ for @r;
    is_deeply([scalar @r,@hits,@u],$expect,"$model $group with perfect retention");
    is_deeply([map { $counts{$_}//0 } qw(retained lost gained ineligible neither call_only data_only separate zero weight ordering)],
              $split,"$model $group partition");
}
check('registered','all',[228,75,76,212,159,215,156,132,212,116,153,132],[72,3,4,0,13,56,3,0,24,16,37]);
check('registered','disjoint',[157,53,55,144,101,145,100,89,144,83,112,89],[52,1,3,0,12,44,1,0,11,6,27]);
check('initialized','all',[228,63,65,211,155,214,152,129,211,105,138,129],[63,0,2,0,14,59,3,0,23,24,40]);
check('initialized','disjoint',[157,47,48,144,99,145,98,88,144,76,101,88],[47,0,1,0,12,46,1,0,10,12,28]);
done_testing();
