use strict;
use warnings;
use Test::More;
require './atlas/evidence_budget.pl';

sub compare_full {
    my ($prior,$signal,$targets)=@_;
    my @ids=0..$#$prior;
    my %gold=map {$_=>1} @$targets;
    my @p=map {my $i=$_; scalar grep {$prior->[$_] >= $prior->[$i]} @ids} @ids;
    my %by;
    push @{$by{$signal->[$_]}},$_ for grep {defined $signal->[$_]} @ids;
    my @blocks=map {$by{$_}} sort {$b<=>$a} keys %by;
    my (@sparse,$through);
    for my $block (@blocks) {
        $through+=@$block;
        last if $through>10;
        push @sparse,[map {{prior=>$p[$_],target=>$gold{$_}}} @$block];
    }
    my $best=(sort {$a<=>$b} @p[@$targets])[0]//0;
    for my $q (0..10) {
        my %selected;
        for my $block (@blocks) {
            my @add=grep {$p[$_]>10-$q} @$block;
            last if keys(%selected)+@add>$q;
            $selected{$_}=1 for @add;
        }
        my @rest=grep {!$selected{$_}} @ids;
        my $expected=0;
        for my $t (@$targets) {
            my $pos=keys(%selected)+grep {$prior->[$_] >= $prior->[$t]} @rest;
            $expected=1 if $selected{$t} || $pos<=10;
        }
        return $q if decide($best,\@sparse,$q)!=$expected;
    }
    return -1;
}

my @prior=reverse 1..16;
my @tie=(10,(8)x10,5,4,3,2,1);
my @partial=(undef,undef,1,1,1,1,1,undef,undef,undef,3,2,5,2,6,6);
for my $p (\@prior,\@tie) {
    for my $s (\@tie,\@partial,[],[reverse @prior]) {
        my @failed;
        for my $g ([],[5,12],[9,10],[13,15],map {[$_]} 0..15) {
            my $q=compare_full($p,$s,$g);
            push @failed,"@$g quota $q" unless $q<0;
        }
        is_deeply(\@failed,[],'sparse and full selection agree for all quotas and targets');
    }
}
done_testing;
