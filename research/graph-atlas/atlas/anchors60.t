use strict;
use warnings FATAL => 'all';
use Test::More;
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use List::Util qw(min);
use Choose63 qw(hit);
my $d=index_by('results/chooser63.csv','issue');
my ($n,$m,@g,@l);
for my $w (qw(ninth tenth eleventh twelfth thirteenth fourteenth fifteenth sixteenth twentieth twentyfirst)) {
    my $b="whole/results/anchors60/$w";
    my $p=index_by("$b-proofs.csv",'issue');
    my $prior=index_by("whole/results/prefix56/$w-proofs.csv",'issue');
    my $ed=index_by("whole/results/prefix56/$w-edits.csv",qw(issue id));
    my %labels;
    for my $e (rows("$b-edits.csv")) {
        my $a=delete $ed->{"$e->{issue}/$e->{id}"} or die $e->{issue};
        die 'edit' if grep {$e->{$_} ne $a->{$_}} qw(wave distant data);
        push @{$labels{$e->{issue}}},$e;
        $m++;
    }
    for my $q (rows("$b-reports.csv")) {
        my $k=$q->{issue};
        my $o=delete $d->{$k} or die $k;
        die "cohort $k" if grep {$q->{$_} ne $o->{$_}} qw(wave repo separate difficult labels distant);
        my $old=delete $prior->{$k};
        my $r=delete $p->{$k} or die $k;
        die "receipt $k" if grep {$r->{$_} ne $old->{$_}} qw(pool wave distant depths);
        die "shift $k" unless $q->{bridgeN}==$q->{shiftN};
        my @e=@{delete $labels{$k}//[]};
        die "count $k" unless @e==$q->{labels};
        for my $arm (qw(distant exact broad bridge repeat contrast shift)) {
            my $best=min(map {$_->{$arm}} @e)//0;
            die "$k $arm" unless $best==$q->{$arm} && $r->{$arm}=~/^[0-9a-f]{64}$/;
            die 'empty signal' if $arm ne 'distant' && !$q->{$arm.'N'} && $r->{$arm} ne $r->{distant};
        }
        push @g,$k if hit($q->{exact}) && !hit($q->{distant});
        push @l,$k if !hit($q->{exact}) && hit($q->{distant});
        $n+=$r->{pool};
    }
    ok !keys(%$p) && !keys(%$prior) && !keys(%$ed) && !keys(%labels),"$w matches";
}
is scalar(keys %$d),0;
is $m,1687;
is $n,5550772;
is_deeply \@g,['SENTRY-1265'];
is_deeply \@l,[];
done_testing;
